#!/usr/bin/env python3
"""Read-only cross-chain BENJI snapshot. Run from any directory.
Source: https://digitalassets.franklintempleton.com/benji/benji-contracts/
No wallet, private keys or transaction submission.
"""
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from pathlib import Path

import requests

SOURCE = "https://digitalassets.franklintempleton.com/benji/benji-contracts/"
NETWORKS = {
    "ethereum": (1, "https://ethereum-rpc.publicnode.com", "0x3DDc84940Ab509C11B20B76B466933f40b750dc9"),
    "polygon": (137, "https://polygon-bor-rpc.publicnode.com", "0x408A634B8a8f0dE729B48574a3a7Ec3fE820B00A"),
    "avalanche": (43114, "https://api.avax.network/ext/bc/C/rpc", "0xE08b4c1005603427420e64252a8b120cacE4D122"),
    "base": (8453, "https://mainnet.base.org", "0x60CfC2b186a4CF647486e42c42B11cC6D571d1E4"),
    "arbitrum": (42161, "https://arb1.arbitrum.io/rpc", "0xB9e4765BCE2609bC1949592059B17Ea72fEe6C6A"),
}
SELECTORS = {"name":"0x06fdde03", "symbol":"0x95d89b41", "decimals":"0x313ce567",
             "totalSupply":"0x18160ddd", "paused":"0x5c975abb"}
SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"

def now():
    return datetime.now(timezone.utc).isoformat()

def raw_bytes(hex_value):
    if not isinstance(hex_value, str) or not hex_value.startswith("0x"):
        raise ValueError("Not hexadecimal RPC data")
    return bytes.fromhex(hex_value[2:])

def decode_text(value):
    b = raw_bytes(value)
    if len(b) == 32:
        return b.rstrip(b"\0").decode("utf-8")
    if len(b) < 64:
        raise ValueError("Invalid ABI string")
    offset = int.from_bytes(b[:32], "big")
    if offset + 32 > len(b):
        raise ValueError("Invalid ABI offset")
    size = int.from_bytes(b[offset:offset+32], "big")
    start = offset + 32
    if start + size > len(b):
        raise ValueError("Truncated ABI string")
    return b[start:start+size].decode("utf-8")

def decode_uint(value):
    b = raw_bytes(value)
    if len(b) != 32:
        raise ValueError("Expected 32-byte ABI word")
    return int.from_bytes(b, "big")

def code_info(value):
    b = raw_bytes(value)
    return {"code_bytes": len(b), "sha256_runtime_bytecode": hashlib.sha256(b).hexdigest() if b else None}

def format_units(n, decimals):
    if not 0 <= decimals <= 255:
        raise ValueError("Invalid decimals")
    with localcontext() as ctx:
        ctx.prec = 400
        return format(Decimal(n).scaleb(-decimals), "f")

def pinned_snapshot(network, expected_id, url, address, rpc):
    out = {"network": network, "rpc": url, "expected_chain_id": expected_id,
           "contract": address, "official_source": SOURCE, "retrieved_at_utc": now(),
           "errors": {}, "reads": {}}
    chain = int(rpc("eth_chainId", []), 16)
    out["chain_id"] = chain
    if chain != expected_id:
        raise ValueError(f"Wrong chain ID: {chain}, expected {expected_id}")
    block = rpc("eth_getBlockByNumber", ["latest", False])
    if not block or not block.get("hash"):
        raise ValueError("Latest block missing")
    tag = block["number"]
    out.update(block_number=int(tag,16), block_hash=block["hash"],
               block_timestamp_utc=datetime.fromtimestamp(int(block["timestamp"],16),timezone.utc).isoformat())
    def attempt(key, method, params, decode=lambda x:x):
        try:
            value = decode(rpc(method, params))
            out["reads"][key] = value
            return value
        except Exception as exc:
            out["errors"][key] = str(exc)
            return None
    info = attempt("runtime_code", "eth_getCode", [address,tag], code_info)
    if info is not None and info["code_bytes"] > 0:
        for key, selector in SELECTORS.items():
            def decoder(value, key=key):
                if key in ("name","symbol"):
                    return decode_text(value)
                n = decode_uint(value)
                if key == "paused":
                    if n not in (0,1):
                        raise ValueError("Invalid ABI boolean")
                    return bool(n)
                if key == "totalSupply":
                    return str(n)
                return n
            attempt(key, "eth_call", [{"to":address,"data":selector}, tag], decoder)
        supply = out["reads"].get("totalSupply")
        decimals = out["reads"].get("decimals")
        if supply is not None and decimals is not None:
            try:
                out["total_supply_display"] = format_units(int(supply), decimals)
            except Exception as exc:
                out["errors"]["format_units"] = str(exc)
        slot = attempt("eip1967_implementation_slot", "eth_getStorageAt", [address,SLOT,tag])
        if slot is not None:
            try:
                b = raw_bytes(slot)
                if len(b) != 32 or any(b[:12]):
                    raise ValueError("Invalid EIP-1967 storage word")
                impl = "0x" + b[-20:].hex() if any(b[-20:]) else None
                out["implementation_address"] = impl
                if impl:
                    attempt("implementation_code", "eth_getCode", [impl,tag], code_info)
            except Exception as exc:
                out["errors"]["implementation_address"] = str(exc)
    else:
        out["errors"]["token_reads"] = "Runtime code absent or unavailable; calls skipped"
    final = attempt("block_recheck", "eth_getBlockByNumber", [tag,False],
                    lambda b: b["hash"] if b else None)
    out["block_hash_unchanged"] = None if final is None else final == block["hash"]
    out["symbol_is_benji"] = None if "symbol" not in out["reads"] else out["reads"]["symbol"].upper()=="BENJI"
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", choices=NETWORKS, action="append",
                        help="Repeat to select networks; default all five.")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent/"data")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    args.out.mkdir(parents=True, exist_ok=True)
    prefix = args.out / ("benji_snapshot_" + stamp)
    result = {"source": SOURCE, "started_at_utc": now(),
              "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "networks":[]}
    with Path(str(prefix)+".rpc.jsonl").open("x",encoding="utf-8") as evidence:
        for network in dict.fromkeys(args.network or NETWORKS):
            expected,url,address = NETWORKS[network]
            session = requests.Session()
            counter = 0
            def rpc(method, params):
                nonlocal counter
                for attempt in range(1,4):
                    counter += 1
                    payload = {"jsonrpc":"2.0","id":counter,"method":method,"params":params}
                    rec = {"time_utc":now(),"network":network,"rpc":url,"request":payload,"attempt":attempt}
                    retry = False
                    try:
                        response = session.post(url,json=payload,timeout=25)
                        rec["http_status"] = response.status_code
                        try:
                            rec["response"] = response.json()
                        except ValueError:
                            rec["response_text"] = response.text
                        if response.status_code in (429,500,502,503,504):
                            retry = True
                            raise RuntimeError(f"HTTP {response.status_code}")
                        response.raise_for_status()
                        j = rec.get("response")
                        if not isinstance(j,dict) or j.get("id") != counter:
                            raise RuntimeError("Invalid JSON-RPC response or mismatched ID")
                        if "error" in j:
                            err = j["error"]
                            msg = str(err)
                            retry = "rate limit" in msg.lower() or "too many requests" in msg.lower()
                            raise RuntimeError(msg)
                        if "result" not in j or j["result"] is None:
                            raise RuntimeError("Missing or null result")
                        return j["result"]
                    except requests.RequestException as exc:
                        rec["exception"] = str(exc)
                        retry = isinstance(exc,(requests.Timeout, requests.ConnectionError)) or retry
                        if not retry or attempt == 3:
                            raise
                    except Exception as exc:
                        rec["exception"] = str(exc)
                        if not retry or attempt == 3:
                            raise
                    finally:
                        evidence.write(json.dumps(rec,ensure_ascii=False)+"\n")
                        evidence.flush()
                    time.sleep(attempt*2)
                raise RuntimeError("Retry limit reached")
            try:
                row = pinned_snapshot(network,expected,url,address,rpc)
            except Exception as exc:
                row = {"network":network,"rpc":url,"contract":address,"fatal_error":str(exc)}
            finally:
                session.close()
            result["networks"].append(row)
            print(json.dumps(row,indent=2))
    result["finished_at_utc"] = now()
    with Path(str(prefix)+".json").open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    print("Saved:", str(prefix)+".json")
    print("Raw RPC evidence:",str(prefix)+".rpc.jsonl")

if __name__ == "__main__":
    main()
