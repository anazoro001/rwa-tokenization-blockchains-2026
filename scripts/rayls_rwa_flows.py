#!/usr/bin/env python3
"""Compare explorer-indexed mint/burn Transfer events with two saved supply snapshots.
Read-only; requires requests. Run from the repository root.
"""
import argparse
import csv
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parent.parent
BASE="https://explorer.rayls.com/api/v2"
ZERO="0x"+"0"*40
ADDRESS=re.compile(r"0x[0-9a-fA-F]{40}")
HASH=re.compile(r"0x[0-9a-fA-F]{64}")

def now():
    return datetime.now(timezone.utc).isoformat()

def display(raw, decimals):
    with localcontext() as c:
        c.prec=350
        return format(Decimal(raw).scaleb(-decimals),"f")

def address(value):
    if not isinstance(value,str) or not ADDRESS.fullmatch(value):
        raise ValueError("Invalid explorer address")
    return value.lower()

def parse_item(i, token, decimals):
    tok=i["token"]
    if address(tok["address_hash"])!=token.lower():
        raise ValueError("Unexpected token address")
    if str(tok.get("type") or i.get("token_type")).upper()!="ERC-20":
        raise ValueError("Unexpected token type")
    total=i["total"]
    if int(total["decimals"])!=decimals:
        raise ValueError("Token decimal mismatch")
    amount=int(total["value"])
    if amount<0:
        raise ValueError("Negative transfer amount")
    tx=i["transaction_hash"]
    if not isinstance(tx,str) or not HASH.fullmatch(tx):
        raise ValueError("Invalid transaction hash")
    block=int(i["block_number"])
    index=int(i["log_index"])
    bh=i.get("block_hash")
    if bh is not None and not HASH.fullmatch(bh):
        raise ValueError("Invalid block hash")
    src,dst=address(i["from"]["hash"]),address(i["to"]["hash"])
    kind="mint" if src==ZERO and dst!=ZERO else "burn" if dst==ZERO and src!=ZERO else "ordinary" if src!=ZERO and dst!=ZERO else "zero_to_zero"
    return {"block":block,"block_hash":bh,"log_index":index,"transaction_hash":tx.lower(),
            "timestamp":i.get("timestamp"),"from":src,"to":dst,"amount_raw":amount,
            "amount":display(amount,decimals),"kind":kind}

def scan(label,token,decimals,old_block,new_block,get,max_pages):
    path=f"/tokens/{token}/transfers"
    params={}
    seen_cursors=set()
    seen={}
    transfers=[]
    pages=0
    last_block=None
    completed=False
    errors=[]
    stop_reason=None
    for page in range(1,max_pages+1):
        try:
            response=get(path,params)
            pages+=1
            items=response.get("items")
            if not isinstance(items,list):
                raise ValueError("Missing items list")
            crossed=False
            for item in items:
                block=int(item["block_number"])
                if last_block is not None and block>last_block:
                    raise ValueError("Transfer pagination is not descending by block")
                last_block=block
                if block<=old_block:
                    crossed=True
                    continue
                if block>new_block:
                    continue
                event=parse_item(item,token,decimals)
                key=(event["transaction_hash"],event["log_index"])
                if key in seen:
                    if event!=seen[key]:
                        raise ValueError("Conflicting duplicate event")
                    continue
                seen[key]=event
                transfers.append(event)
            print(f"  page {page}: {len(items)} returned, {len(transfers)} in window",flush=True)
            if "next_page_params" not in response:
                raise ValueError("Missing pagination field")
            nxt=response["next_page_params"]
            if crossed:
                completed=True
                stop_reason="reached_old_snapshot_block"
                break
            if nxt is None:
                completed=True
                stop_reason="explorer_history_exhausted"
                break
            if not isinstance(nxt,dict) or not nxt or not items:
                raise ValueError("Invalid pagination cursor")
            key=json.dumps(nxt,sort_keys=True)
            if key in seen_cursors:
                raise ValueError("Repeated pagination cursor")
            seen_cursors.add(key)
            params=nxt
        except Exception as exc:
            errors.append(str(exc))
            stop_reason="error"
            break
    if not completed and stop_reason is None:
        stop_reason="page_cap_reached"
    mint=sum(e["amount_raw"] for e in transfers if e["kind"]=="mint")
    burn=sum(e["amount_raw"] for e in transfers if e["kind"]=="burn")
    unusual=sum(e["kind"]=="zero_to_zero" for e in transfers)
    return {"token":label,"address":token,"decimals":decimals,"pages":pages,
            "pagination_completed":completed,"stop_reason":stop_reason,
            "errors":errors,"transfer_count":len(transfers),
            "mint_count":sum(e["kind"]=="mint" for e in transfers),
            "burn_count":sum(e["kind"]=="burn" for e in transfers),
            "ordinary_count":sum(e["kind"]=="ordinary" for e in transfers),
            "zero_to_zero_count":unusual,
            "mint_raw":str(mint),"burn_raw":str(burn),"net_raw":str(mint-burn),
            "mint":display(mint,decimals),"burn":display(burn,decimals),
            "net":display(mint-burn,decimals)}, transfers

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,default=ROOT/"data/historical/snapshot_2026-11-19.json")
    p.add_argument("--current",type=Path,required=True)
    p.add_argument("--out",type=Path,default=ROOT/"data")
    p.add_argument("--max-pages",type=int,default=100)
    args=p.parse_args()
    if args.max_pages<1:
        p.error("--max-pages must be positive")
    old_bytes,new_bytes=args.historical.read_bytes(),args.current.read_bytes()
    old,new=json.loads(old_bytes),json.loads(new_bytes)
    if (old["chain_id"]!=72957 or new["chain_id"]!=72957 or not old.get("block_hash_unchanged_at_end")
        or not new.get("block_hash_unchanged_at_end") or old["block"]>=new["block"]):
        raise ValueError("Invalid chain, snapshot order or block stability")
    start,end=old["block"],new["block"]
    jobs=[]
    for label in ("TKONE01","TKONE02"):
        a,b=old["tokens"][label],new["tokens"][label]
        if (address(a["address"])!=address(b["address"]) or a["decimals"]!=b["decimals"]
            or a["symbol"]!=b["symbol"] or not a.get("has_code") or not b.get("has_code")):
            raise ValueError(f"Snapshot identity mismatch for {label}")
        jobs.append((label,a["address"],a["decimals"],int(b["total_supply_raw"])-int(a["total_supply_raw"])))
    args.out.mkdir(parents=True,exist_ok=True)
    prefix=args.out/("rayls_rwa_flows_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    result={"source":BASE,"retrieved_at_utc":now(),
            "historical_file":args.historical.name,"historical_sha256":hashlib.sha256(old_bytes).hexdigest(),
            "current_file":args.current.name,"current_sha256":hashlib.sha256(new_bytes).hexdigest(),
            "from_block_inclusive":start+1,"to_block_inclusive":end,
            "historical_block_hash":old["block_hash"],"current_block_hash":new["block_hash"],
            "tokens":[]}
    rows=[]
    with Path(str(prefix)+".explorer.jsonl").open("x",encoding="utf-8") as raw, requests.Session() as session:
        def get(path,params):
            for attempt in range(1,4):
                record={"utc":now(),"url":BASE+path,"params":params,"attempt":attempt}
                retry=False
                try:
                    r=session.get(BASE+path,params=params,timeout=30)
                    record["http_status"]=r.status_code
                    retry=r.status_code in (429,500,502,503,504)
                    try: record["response"]=r.json()
                    except ValueError: record["response_text"]=r.text
                    r.raise_for_status()
                    if not isinstance(record.get("response"),dict):
                        raise ValueError("Expected explorer JSON object")
                    return record["response"]
                except Exception as exc:
                    record["error"]=str(exc)
                    retry=retry or isinstance(exc,(requests.Timeout,requests.ConnectionError))
                    if not retry or attempt==3:
                        raise
                finally:
                    raw.write(json.dumps(record)+"\n")
                    raw.flush()
                time.sleep(attempt*2)
        for label,token,d,delta in jobs:
            print(f"\n{label}: scanning blocks {start+1} to {end}",flush=True)
            summary,events=scan(label,token,d,start,end,get,args.max_pages)
            summary["snapshot_delta_raw"]=str(delta)
            summary["snapshot_delta"]=display(delta,d)
            summary["arithmetic_equal"]=int(summary["net_raw"])==delta
            summary["residual_raw"]=str(delta-int(summary["net_raw"]))
            summary["residual"]=display(delta-int(summary["net_raw"]),d)
            summary["reconciliation_status"]=(
                "incomplete_pagination" if not summary["pagination_completed"] else
                "ambiguous_zero_to_zero_events" if summary["zero_to_zero_count"] else
                "matches_explorer_indexed_events" if summary["arithmetic_equal"] else "unreconciled")
            result["tokens"].append(summary)
            rows.extend({"token":label,**e} for e in events if e["kind"]!="ordinary")
            print(json.dumps(summary,indent=2),flush=True)
    result["finished_at_utc"]=now()
    with Path(str(prefix)+".json").open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    fields=["token","block","block_hash","log_index","transaction_hash","timestamp","from","to","amount_raw","amount","kind"]
    with Path(str(prefix)+".csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print(f"\nSaved: {prefix}.json / .explorer.jsonl / .csv")
    print("Scope: explorer-indexed ERC-20 Transfer events; no independent RPC receipt verification.")

if __name__=="__main__":
    main()
