#!/usr/bin/env python3
"""Read-only issuer-listed BENJI module inventory, with pinned block evidence."""
import argparse
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import requests
SOURCE = "https://digitalassets.franklintempleton.com/benji/benji-contracts/"
SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
NETWORKS = {
    "ethereum": (1, "https://ethereum-rpc.publicnode.com", "0x3DDc84940Ab509C11B20B76B466933f40b750dc9"),
    "polygon": (137, "https://polygon-bor-rpc.publicnode.com", "0x408A634B8a8f0dE729B48574a3a7Ec3fE820B00A"),
    "avalanche": (43114, "https://api.avax.network/ext/bc/C/rpc", "0xE08b4c1005603427420e64252a8b120cacE4D122"),
    "base": (8453, "https://mainnet.base.org", "0x60CfC2b186a4CF647486e42c42B11cC6D571d1E4"),
    "arbitrum": (42161, "https://arb1.arbitrum.io/rpc", "0xB9e4765BCE2609bC1949592059B17Ea72fEe6C6A"),
}

def raw_bytes(value):
    if not isinstance(value, str) or not value.startswith("0x"):
        raise ValueError("Expected hex result")
    return bytes.fromhex(value[2:])

def code_info(value):
    code = raw_bytes(value)
    return {"code_bytes": len(code), "sha256_runtime_bytecode": hashlib.sha256(code).hexdigest()}


# Same order as Franklin Templeton's official contract list.
ROLES = ("registry", "token_registry", "authorization", "transactional",
         "transfer_agent", "intent_validation", "multisig")
MODULES = {
 "ethereum": (
 "0xD7644d80575678C027CED844bbeEF5Ad12277d40",
 "0x14DD78f8Ca45231dCe301AdEae179dcbEE40427E",
 "0x55dd370DeDe1AD474d3543Be06452615d3B5b162",
 "0x648a6e41B4e445506b848cE49FfEF827651ab4f5",
 "0x8C8Bfc3151C2161a4baD77268e246A08e5D9c666",
 "0xBA5314385d4A849f8D8dBFb867b67547683F8a93",
 "0xA2Bd91Fb0c8258134706629edf7464C14bAB8b66"),
 "polygon": (
 "0xC8CFAC89e292A6486775fb86f789612Bcc692C7d",
 "0xb0bfE43Cdd483bF0062c216a4708B18Ab741Ba16",
 "0x026d556aCCe6e9599CA6D85cd034f663F0FFE2BD",
 "0x9119EaD895210d841cB4F556248A3cc054294fB0",
 "0x72254A323775123BA500b00CaCf3662367Ef52fa",
 "0xd89A872ED716533dB70f1dF33651645C78a185e6",
 "0xC7dceF14F78d2bFD324365FF38E803c1F5578F3e"),
 "avalanche": (
 "0x5Bb59a51E1C469537eEAB04af6B44C2e980fBa5c",
 "0x41766EF57bd228E214200A527283d7C53b73C729",
 "0xdf67bF51f121297FCAD7a65ccC98579b43aC6C56",
 "0x9AC1580474DA8C725735555036ebac9d486E47f3",
 "0xf208FF7C8aA13a3bF79b56146aAFe81e1Ca27044",
 "0x7A7EEE7f40A6dD8784F4b4F7f47d73F886aa2682",
 "0x72fa8846C8D6750e1EA5f28E2ec4a75C838117E3"),
 "base": (
 "0x59Ecee0Bb35a5355B0940280Ca195Cbc49E148BE",
 "0xd5436c2db02474d57e3327e4a4d844f8590c97d9",
 "0x0a18C08Dc0063E0d02a01675d782c119e8922FCF",
 "0x5Ba6b6701266b17427C120D87Dcb8cB82C07F8F1",
 "0x095D7B0210C8347C6e080b52b8c3444297f9b27b",
 "0x42CC64C2c8f7AD649C83761666Fb415B6e467226",
 "0x8D5fd7549609116C2435BE021CEF928041618F44"),
 "arbitrum": (
 "0xCB788286abCa7b681FeB056877B62c778f0A37df",
 "0x32338b38A0b370F221258753c48F07C5Cd89CA68",
 "0xB1eF38B2Ef8FFcfFa70E41afad175e7BaE15f517",
 "0x9C012931e13F2546d64B75401fDF7EEc6B651CBD",
 "0x3A1540808757b7D9813de9843A9fb4b580844745",
 "0x8564efe0555f1AEFbe492A27bbffE75E5A593A15",
 "0x9f7Ecd1186B092A4C0C71cE0200Fda3c7196854b"),
}
def now():
    return datetime.now(timezone.utc).isoformat()

def inspect_module(role, address, tag, rpc):
    row={"module":role,"address":address,"errors":{}}
    def read(key,method,params,convert=lambda x:x):
        try:
            value=convert(rpc(method,params))
            row[key]=value
            return value
        except Exception as e:
            row["errors"][key]=str(e)
            return None
    info=read("runtime_code","eth_getCode",[address,tag],code_info)
    if info is not None and info["code_bytes"]>0:
        slot=read("eip1967_slot","eth_getStorageAt",[address,SLOT,tag])
        if slot is not None:
            try:
                word=raw_bytes(slot)
                if len(word)!=32 or any(word[:12]):
                    raise ValueError("Invalid EIP-1967 address word")
                impl="0x"+word[-20:].hex() if any(word[-20:]) else None
                row["implementation_address"]=impl
                if impl:
                    read("implementation_code","eth_getCode",[impl,tag],code_info)
            except Exception as e:
                row["errors"]["implementation_address"]=str(e)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network",choices=NETWORKS,action="append")
    p.add_argument("--out",type=Path,default=Path(__file__).resolve().parent.parent/"data")
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix=args.out/("benji_modules_"+stamp)
    result={"official_source":SOURCE,"started_at_utc":now(),
            "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "networks":[]}
    rows=[]
    with Path(str(prefix)+".rpc.jsonl").open("x",encoding="utf-8") as raw:
        for network in dict.fromkeys(args.network or NETWORKS):
            expected,url,token=NETWORKS[network]
            net={"network":network,"rpc":url,"expected_chain_id":expected,"token":token,"modules":[]}
            result["networks"].append(net)
            print(f"\n[{network}] starting",flush=True)
            with requests.Session() as session:
                counter=0
                def rpc(method,params):
                    nonlocal counter
                    for attempt in range(1,4):
                        counter+=1
                        request={"jsonrpc":"2.0","id":counter,"method":method,"params":params}
                        rec={"network":network,"rpc":url,"time_utc":now(),"request":request,"attempt":attempt}
                        retry=False
                        try:
                            r=session.post(url,json=request,timeout=20)
                            rec["http_status"]=r.status_code
                            try: rec["response"]=r.json()
                            except ValueError: rec["response_text"]=r.text
                            retry=r.status_code in (429,500,502,503,504)
                            r.raise_for_status()
                            j=rec.get("response")
                            if not isinstance(j,dict) or j.get("id")!=counter:
                                raise RuntimeError("Invalid JSON-RPC reply or mismatched ID")
                            if "error" in j:
                                msg=str(j["error"])
                                retry=("rate limit" in msg.lower() or "too many requests" in msg.lower())
                                raise RuntimeError(msg)
                            if j.get("result") is None:
                                raise RuntimeError("Missing/null RPC result")
                            return j["result"]
                        except Exception as e:
                            rec["exception"]=str(e)
                            retry=retry or isinstance(e,(requests.Timeout,requests.ConnectionError))
                            if not retry or attempt==3: raise
                            print(f"  {method}: retry {attempt}/3",flush=True)
                        finally:
                            raw.write(json.dumps(rec)+"\n")
                            raw.flush()
                        time.sleep(attempt*2)
                    raise RuntimeError("Retry limit reached")
                try:
                    net["chain_id"]=int(rpc("eth_chainId",[]),16)
                    if net["chain_id"]!=expected:
                        raise ValueError("Wrong chain ID")
                    block=rpc("eth_getBlockByNumber",["latest",False])
                    tag=block["number"]
                    net.update(block_number=int(tag,16),block_hash=block["hash"],
                        block_timestamp_utc=datetime.fromtimestamp(int(block["timestamp"],16),timezone.utc).isoformat())
                    for role,address in zip(ROLES,MODULES[network]):
                        print(f"  {role}: {address}",flush=True)
                        net["modules"].append(inspect_module(role,address,tag,rpc))
                    final=rpc("eth_getBlockByNumber",[tag,False])
                    net["block_hash_unchanged"]=final["hash"]==block["hash"]
                except Exception as e:
                    net["fatal_error"]=str(e)
                    print(f"  ERROR: {e}",flush=True)
                for m in net["modules"]:
                    info=m.get("runtime_code",{})
                    impl=m.get("implementation_code",{})
                    rows.append({"network":network,"block_number":net.get("block_number"),
                        "block_hash_unchanged":net.get("block_hash_unchanged"),"module":m["module"],
                        "address":m["address"],"code_bytes":info.get("code_bytes"),
                        "runtime_sha256":info.get("sha256_runtime_bytecode"),
                        "implementation_address":m.get("implementation_address"),
                        "implementation_code_bytes":impl.get("code_bytes"),
                        "implementation_sha256":impl.get("sha256_runtime_bytecode"),
                        "errors":json.dumps(m["errors"])})
                print(f"  completed {len(net['modules'])}/7 modules; block hash unchanged: {net.get('block_hash_unchanged')}",flush=True)
    result["finished_at_utc"]=now()
    # Only count positively observed bytecode when the snapshot's pinned hash is stable.
    result["module_rows"]=len(rows)
    result["modules_with_code_at_stable_block"]=sum(
        r["block_hash_unchanged"] is True and (r["code_bytes"] or 0)>0 for r in rows)
    with Path(str(prefix)+".json").open("x",encoding="utf-8") as f: json.dump(result,f,indent=2)
    if rows:
        with Path(str(prefix)+".csv").open("x",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("\nModule rows:",result["module_rows"],
          "| with code at stable block:",result["modules_with_code_at_stable_block"],flush=True)
    print("Saved:",str(prefix)+".json / .rpc.jsonl",flush=True)
    if rows: print("Saved:",str(prefix)+".csv",flush=True)

if __name__=="__main__":
    main()
