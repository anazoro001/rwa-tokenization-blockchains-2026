#!/usr/bin/env python3
"""Verify captured explorer mint/burn events against Rayls JSON-RPC receipts."""
import argparse,csv,json,hashlib
from datetime import datetime,timezone
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parent.parent
RPC="https://mainnet-rpc.rayls.com/"
TRANSFER="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TOKENS={"TKONE01":"0x8fff24202c1360324571df9ca8aff5137a963492",
        "TKONE02":"0x870c2c4cfaf895f55163385813164e5808ae7029"}

def now(): return datetime.now(timezone.utc).isoformat()
def num(v): return int(v,16) if isinstance(v,str) and v.startswith("0x") else int(v)
def topic_address(a): return "0x"+"0"*24+a.lower()[2:]
def check(event,receipt):
    if receipt is None: return "receipt_unavailable",{}
    matches=[l for l in receipt.get("logs",[]) if num(l["logIndex"])==int(event["log_index"])]
    tests={"receipt_success":num(receipt.get("status","0x0"))==1,
           "receipt_tx":receipt.get("transactionHash","").lower()==event["transaction_hash"].lower(),
           "receipt_block":num(receipt["blockNumber"])==int(event["block"]),
           "receipt_block_hash":not event.get("block_hash") or receipt.get("blockHash","").lower()==event["block_hash"].lower(),
           "unique_log_index":len(matches)==1}
    if len(matches)==1:
        l=matches[0];topics=[s.lower() for s in l["topics"]]
        tests.update({"token":l["address"].lower()==TOKENS[event["token"]],
                      "transfer_signature_and_addresses":topics==[TRANSFER,topic_address(event["from"]),topic_address(event["to"])],
                      "amount":len(l["data"])==66 and int(l["data"],16)==int(event["amount_raw"]),
                      "not_removed":not l.get("removed",False)})
    return ("matched" if all(tests.values()) else "mismatch"),tests

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--events",required=True,type=Path)
    p.add_argument("--out",type=Path,default=ROOT/"data")
    a=p.parse_args()
    with a.events.open(encoding="utf-8-sig",newline="") as f: events=list(csv.DictReader(f))
    if not events or any(e["token"] not in TOKENS or e["kind"] not in ("mint","burn") for e in events):
        raise ValueError("Expected nonempty TokenOne mint/burn CSV")
    a.out.mkdir(parents=True,exist_ok=True)
    out=a.out/("rayls_rwa_receipts_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    result={"retrieved_at_utc":now(),"source":RPC,"events_file":a.events.name,
            "events_file_sha256":hashlib.sha256(a.events.read_bytes()).hexdigest(),
            "rpc_responses":[],"events":[]}
    cache={}
    with requests.Session() as s:
        def rpc(method,params):
            req={"jsonrpc":"2.0","id":len(result["rpc_responses"])+1,"method":method,"params":params}
            record={"request":req,"utc":now()}
            result["rpc_responses"].append(record)
            try:
                r=s.post(RPC,json=req,timeout=25)
                record["http_status"]=r.status_code
                record["response"]=r.json()
                r.raise_for_status()
                j=record["response"]
                if j.get("id")!=req["id"] or "error" in j or "result" not in j:
                    raise RuntimeError(str(j))
                return j["result"]
            except Exception as exc:
                record["error"]=str(exc)
                raise
        try:
            result["chain_id"]=num(rpc("eth_chainId",[]))
            if result["chain_id"]!=72957: raise ValueError("Wrong chain ID")
            for e in events:
                h=e["transaction_hash"]
                row={"token":e["token"],"tx":h,"block":e["block"],"log_index":e["log_index"],"amount":e["amount"]}
                try:
                    if h not in cache: cache[h]=rpc("eth_getTransactionReceipt",[h])
                    row["status"],row["checks"]=check(e,cache[h])
                except Exception as exc:
                    row.update(status="rpc_or_decode_error",error=str(exc))
                result["events"].append(row)
                print(f"{e['token']} | {h} | log {e['log_index']} | {row['status']}",flush=True)
        except Exception as exc:
            result["fatal_error"]=str(exc)
    result["summary"]={"expected_events":len(events)}
    for status in ("matched","mismatch","receipt_unavailable","rpc_or_decode_error"):
        result["summary"][status]=sum(r["status"]==status for r in result["events"])
    print(json.dumps(result["summary"],indent=2))
    with out.open("x",encoding="utf-8") as f: json.dump(result,f,indent=2)
    print("Saved:",out)
    if result.get("fatal_error"): raise SystemExit(1)
if __name__=="__main__": main()
