#!/usr/bin/env python3
"""Read-only, block-pinned comparison against the user's November RWA snapshot.

Run from the repository root: python -u scripts/rayls_rwa_snapshot.py
Dependency: requests. No wallet, signing, paid API or historical state needed.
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

ROOT = Path(__file__).resolve().parent.parent
RPC = "https://mainnet-rpc.rayls.com/"
CHAIN = 72957
SLOTS = {
    "eip1967_implementation": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
    "eip1967_admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
}
SELECTORS = {"name":"0x06fdde03", "symbol":"0x95d89b41", "decimals":"0x313ce567",
             "total_supply_raw":"0x18160ddd", "owner":"0x8da5cb5b"}
ZERO = "0x" + "0"*40

def now():
    return datetime.now(timezone.utc).isoformat()

def raw(value):
    if not isinstance(value, str) or not value.startswith("0x"):
        raise ValueError("Not a hex RPC value")
    return bytes.fromhex(value[2:])

def uint(value):
    b = raw(value)
    if len(b) != 32:
        raise ValueError("Expected one ABI uint256 word")
    return int.from_bytes(b, "big")

def addr(value):
    b = raw(value)
    if len(b) != 32 or any(b[:12]):
        raise ValueError("Expected one ABI address word")
    return "0x" + b[-20:].hex()

def string(value):
    b = raw(value)
    if len(b) == 32:   # non-standard bytes32 token metadata
        s = b.rstrip(b"\x00")
        if not s:
            raise ValueError("Empty bytes32 metadata")
        return s.decode("utf-8")
    if len(b) < 64 or int.from_bytes(b[:32], "big") != 32:
        raise ValueError("Invalid ABI string")
    n = int.from_bytes(b[32:64], "big")
    if n > len(b)-64:
        raise ValueError("Truncated ABI string")
    return b[64:64+n].decode("utf-8")

def display(n, d):
    if not isinstance(d, int) or not 0 <= d <= 255:
        raise ValueError("Invalid decimals")
    with localcontext() as c:
        c.prec = 350
        return format(Decimal(n).scaleb(-d), "f")

def fingerprint(value):
    b = raw(value)
    return {"has_code": bool(b), "code_bytes": len(b),
            "sha256_runtime_bytecode": hashlib.sha256(b).hexdigest()}

def inspect(address, tag, rpc):
    row = {"address": address, "errors": {}, "read_status": {}}
    def read(key, method, params, decode):
        try:
            value = decode(rpc(method, params))
            row["read_status"][key] = "ok"
            return value
        except Exception as exc:
            row["errors"][key] = str(exc)
            row["read_status"][key] = "unavailable"
            return None

    code = read("runtime_code", "eth_getCode", [address, tag], fingerprint)
    if code is not None:
        row.update(code)
    if not row.get("has_code"):
        return row
    for key, selector in SELECTORS.items():
        decoder = string if key in ("name", "symbol") else addr if key=="owner" else uint
        result = read(key, "eth_call", [{"to":address, "data":selector},tag], decoder)
        # Owner zero is known zero; do not conflate with an unavailable call.
        row[key] = result
    if row.get("decimals") is not None and not 0 <= row["decimals"] <= 255:
        row["errors"]["decimals"] = "Value outside uint8 range"
        row["read_status"]["decimals"] = "unavailable"
        row["decimals"] = None
    if row.get("total_supply_raw") is not None and row.get("decimals") is not None:
        row["total_supply"] = display(row["total_supply_raw"], row["decimals"])

    for key, slot in SLOTS.items():
        value = read(key, "eth_getStorageAt", [address, slot, tag], addr)
        row[key] = None if value == ZERO else value
        if value == ZERO:
            row["read_status"][key] = "zero_slot"
    if row.get("eip1967_implementation"):
        row["implementation_code"] = read("implementation_code","eth_getCode",
                      [row["eip1967_implementation"],tag],fingerprint)
    return row

def compare(label, old, new, stable):
    row = {"token":label,"address":old["address"],
           "old_symbol":old.get("symbol"),"new_symbol":new.get("symbol"),
           "old_decimals":old.get("decimals"),"new_decimals":new.get("decimals"),
           "old_supply_raw":old.get("total_supply_raw"),"new_supply_raw":new.get("total_supply_raw"),
           "old_supply":old.get("total_supply"),"new_supply":new.get("total_supply"),
           "old_code_bytes":old.get("code_bytes"),"new_code_bytes":new.get("code_bytes"),
           "old_implementation":old.get("eip1967_implementation"),
           "new_implementation":new.get("eip1967_implementation"),
           "new_implementation_read_status":new.get("read_status",{}).get("eip1967_implementation"),
           "new_block_hash_unchanged":stable,
           "errors":json.dumps(new.get("errors",{}),ensure_ascii=False)}
    row["supply_delta_raw"] = None
    row["supply_delta"] = None
    row["supply_comparison"] = "unavailable"
    if (stable and new.get("has_code") and old.get("has_code")
        and old.get("symbol") is not None and old.get("symbol")==new.get("symbol")
        and old.get("decimals") is not None and old.get("decimals")==new.get("decimals")
        and old.get("total_supply_raw") is not None and new.get("total_supply_raw") is not None):
        delta = int(new["total_supply_raw"])-int(old["total_supply_raw"])
        row["supply_delta_raw"] = delta
        row["supply_delta"] = display(delta, new["decimals"])
        row["supply_comparison"] = "unchanged" if delta==0 else "increased" if delta>0 else "decreased"
    row["implementation_comparison"] = "unavailable"
    if stable and old.get("eip1967_implementation") and new.get("eip1967_implementation"):
        row["implementation_comparison"] = (
            "same_address" if old["eip1967_implementation"].lower()==new["eip1967_implementation"].lower()
            else "different_address")
    elif stable and new.get("read_status",{}).get("eip1967_implementation")=="zero_slot":
        # Historical null does not establish that old storage was zero.
        row["implementation_comparison"] = "current_slot_zero_old_indeterminate" if not old.get("eip1967_implementation") else "current_slot_zero_old_nonzero"
    return row

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,default=ROOT/"data"/"historical"/"snapshot_2026-11-19.json")
    p.add_argument("--out",type=Path,default=ROOT/"data")
    args = p.parse_args()
    historical_bytes = args.historical.read_bytes()
    old = json.loads(historical_bytes)
    if old.get("chain_id")!=CHAIN or not old.get("tokens"):
        raise ValueError("Historical snapshot chain or token set is invalid")
    for label,t in old["tokens"].items():
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}",t["address"]):
            raise ValueError(f"Invalid address for {label}")
    args.out.mkdir(parents=True,exist_ok=True)
    prefix = args.out/("rayls_rwa_snapshot_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    result = {"captured_utc":now(),"rpc_host":RPC,"expected_chain_id":CHAIN,
              "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "historical_filename":args.historical.name,
              "historical_file_sha256":hashlib.sha256(historical_bytes).hexdigest(),
              "historical_block":old["block"],"historical_block_hash":old["block_hash"],
              "historical_block_time_utc":old.get("block_time_utc"),"tokens":{},"controls":{},
              "block_hash_unchanged_at_end":False}
    with Path(str(prefix)+".rpc.jsonl").open("x",encoding="utf-8") as log, requests.Session() as session:
        counter=0
        def rpc(method,params):
            nonlocal counter
            for attempt in range(1,4):
                counter+=1
                req={"jsonrpc":"2.0","id":counter,"method":method,"params":params}
                evidence={"utc":now(),"request":req,"attempt":attempt}
                retry=False
                try:
                    response=session.post(RPC,json=req,timeout=25)
                    evidence["http_status"]=response.status_code
                    retry=response.status_code in (429,500,502,503,504)
                    try: evidence["response"]=response.json()
                    except ValueError: evidence["response_text"]=response.text
                    response.raise_for_status()
                    obj=evidence.get("response")
                    if not isinstance(obj,dict) or obj.get("id")!=counter:
                        raise RuntimeError("Malformed or mismatched JSON-RPC response")
                    if "error" in obj:
                        msg=str(obj["error"])
                        retry="rate limit" in msg.lower() or "too many requests" in msg.lower()
                        raise RuntimeError(msg)
                    if obj.get("result") is None:
                        raise RuntimeError("Null or missing RPC result")
                    return obj["result"]
                except Exception as exc:
                    evidence["exception"]=str(exc)
                    retry=retry or isinstance(exc,(requests.Timeout,requests.ConnectionError))
                    if not retry or attempt==3:
                        raise
                finally:
                    log.write(json.dumps(evidence)+"\n")
                    log.flush()
                time.sleep(attempt*2)
        try:
            result["chain_id"]=int(rpc("eth_chainId",[]),16)
            if result["chain_id"]!=CHAIN:
                raise ValueError("Wrong RPC chain ID")
            block=rpc("eth_getBlockByNumber",["latest",False])
            tag=block["number"]
            result.update(block=int(tag,16),block_hash=block["hash"],
                          block_time_utc=datetime.fromtimestamp(int(block["timestamp"],16),timezone.utc).isoformat())
            print(f"Chain {CHAIN} | pinned block {result['block']}",flush=True)
            for label, token in old["tokens"].items():
                r=inspect(token["address"],tag,rpc)
                result["tokens"][label]=r
                print(f"{label}: symbol={r.get('symbol')} supply={r.get('total_supply')} code={r.get('code_bytes')} bytes | errors={list(r['errors'])}",flush=True)
            # Negative control: zero address is expected to have no contract code.
            try:
                c=inspect(ZERO,tag,rpc)
                result["controls"]["no_code_address"]={"observed":c,"pass":c.get("has_code") is False and c.get("total_supply_raw") is None}
            except Exception as exc:
                result["controls"]["no_code_address"]={"pass":False,"error":str(exc)}
            end=rpc("eth_getBlockByNumber",[tag,False])
            result["block_hash_unchanged_at_end"]=end["hash"]==block["hash"]
            result["controls"]["block_hash_stable"]={"pass":result["block_hash_unchanged_at_end"]}
        except Exception as exc:
            result["fatal_error"]=str(exc)
            print(f"STOP: {exc}",flush=True)
    stable=result["block_hash_unchanged_at_end"]
    rows=[compare(k,v,result["tokens"].get(k,{}),stable) for k,v in old["tokens"].items()]
    result["comparison"]=rows
    print("\n=== HISTORICAL COMPARISON ===")
    for r in rows:
        print(f"{r['token']}: {r['old_supply']} -> {r['new_supply']} | delta={r['supply_delta']} | {r['supply_comparison']} | implementation={r['implementation_comparison']}")
    result["finished_utc"]=now()
    result["summary"]={"tokens_expected":len(old["tokens"]),"tokens_with_code_at_stable_block":sum(stable and bool(x.get("has_code")) for x in result["tokens"].values()),
       "supply_unchanged":sum(r["supply_comparison"]=="unchanged" for r in rows),
       "supply_increased":sum(r["supply_comparison"]=="increased" for r in rows),
       "supply_decreased":sum(r["supply_comparison"]=="decreased" for r in rows),
       "supply_unavailable":sum(r["supply_comparison"]=="unavailable" for r in rows),
       "block_hash_unchanged_at_end":stable,
       "no_code_control_pass":result["controls"].get("no_code_address",{}).get("pass")}
    print(json.dumps(result["summary"],indent=2))
    with Path(str(prefix)+".json").open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
    with Path(str(prefix)+".csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"Saved: {prefix}.json / .rpc.jsonl / .csv")
    if "fatal_error" in result or not stable:
        raise SystemExit(1)

if __name__=="__main__":
    main()
