#!/usr/bin/env python3
"""Cross-check explorer-indexed TokenOne events against Rayls mainnet RPC."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parent.parent
RPC = "https://mainnet-rpc.rayls.com/"
CHAIN_ID = 72957

TRANSFER = (
    "0xddf252ad1be2c89b69c2b068fc378daa"
    "952ba7f163c4a11628f55a4df523b3ef"
)

TOKENS = {
    "TKONE01": "0x8fff24202c1360324571df9ca8aff5137a963492",
    "TKONE02": "0x870c2c4cfaf895f55163385813164e5808ae7029",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def timestamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def num(value):
    if isinstance(value, str) and value.startswith("0x"):
        return int(value, 16)
    return int(value)


def topic_address(address):
    return "0x" + "0" * 24 + address.lower()[2:]


class RPCClient:
    def __init__(self, endpoint, capture):
        self.endpoint = endpoint
        self.capture = capture
        self.session = requests.Session()
        self.counter = 0

    def call(self, method, params):
        self.counter += 1

        request = {
            "jsonrpc": "2.0",
            "id": self.counter,
            "method": method,
            "params": params,
        }

        record = {
            "utc": now(),
            "request": request,
        }

        outcome = {}

        try:
            response = self.session.post(
                self.endpoint,
                json=request,
                timeout=30,
            )

            record["http_status"] = response.status_code
            record["response"] = response.json()

            response.raise_for_status()
            body = record["response"]

            if body.get("id") != request["id"]:
                raise ValueError("JSON-RPC response ID mismatch")

            if "error" in body:
                error = body["error"]
                message = str(error.get("message", ""))

                outcome = {
                    "status": (
                        "state_pruned"
                        if "pruned" in message.lower()
                        else "rpc_error"
                    ),
                    "error": error,
                }

            elif "result" not in body:
                raise ValueError("Missing JSON-RPC result")

            elif body["result"] is None:
                outcome = {"status": "null_result"}

            elif body["result"] == []:
                outcome = {
                    "status": "empty_result",
                    "result": [],
                }

            else:
                outcome = {
                    "status": "available",
                    "result": body["result"],
                }

        except Exception as exc:
            record["error"] = str(exc)
            outcome = {
                "status": "request_or_decode_error",
                "error": str(exc),
            }

        record["outcome"] = outcome["status"]

        self.capture.write(json.dumps(record) + "\n")
        self.capture.flush()

        return outcome


def verify_transaction(event, response):
    if response["status"] != "available":
        return {"status": response["status"]}

    tx = response["result"]

    checks = {
        "transaction_hash": (
            tx.get("hash", "").lower()
            == event["transaction_hash"].lower()
        ),
        "block_number": (
            num(tx["blockNumber"]) == int(event["block"])
        ),
    }

    if event.get("block_hash"):
        checks["block_hash"] = (
            tx.get("blockHash", "").lower()
            == event["block_hash"].lower()
        )

    if tx.get("chainId") is not None:
        checks["chain_id"] = num(tx["chainId"]) == CHAIN_ID

    return {
        "status": "matched" if all(checks.values()) else "mismatch",
        "checks": checks,
        "block_hash": tx.get("blockHash"),
        "transaction_index": tx.get("transactionIndex"),
    }


def verify_log(event, log):
    expected_topics = [
        TRANSFER,
        topic_address(event["from"]),
        topic_address(event["to"]),
    ]

    checks = {
        "transaction_hash": (
            log.get("transactionHash", "").lower()
            == event["transaction_hash"].lower()
        ),
        "block_number": (
            num(log["blockNumber"]) == int(event["block"])
        ),
        "log_index": (
            num(log["logIndex"]) == int(event["log_index"])
        ),
        "token_address": (
            log.get("address", "").lower()
            == TOKENS[event["token"]]
        ),
        "topics": (
            [t.lower() for t in log.get("topics", [])]
            == expected_topics
        ),
        "amount": (
            len(log.get("data", "")) == 66
            and num(log["data"]) == int(event["amount_raw"])
        ),
        "not_removed": not log.get("removed", False),
    }

    if event.get("block_hash"):
        checks["block_hash"] = (
            log.get("blockHash", "").lower()
            == event["block_hash"].lower()
        )

    return checks


def verify_logs(event, response):
    if response["status"] != "available":
        return {"status": response["status"]}

    candidates = [
        log for log in response["result"]
        if log.get("transactionHash", "").lower()
        == event["transaction_hash"].lower()
        and num(log["logIndex"]) == int(event["log_index"])
    ]

    if len(candidates) != 1:
        return {
            "status": "mismatch",
            "candidate_count": len(candidates),
        }

    checks = verify_log(event, candidates[0])

    return {
        "status": "matched" if all(checks.values()) else "mismatch",
        "checks": checks,
    }


def verify_receipt(event, response):
    if response["status"] != "available":
        return {"status": response["status"]}

    receipt = response["result"]

    checks = {
        "execution_success": num(receipt.get("status", "0x0")) == 1,
        "transaction_hash": (
            receipt.get("transactionHash", "").lower()
            == event["transaction_hash"].lower()
        ),
        "block_number": (
            num(receipt["blockNumber"]) == int(event["block"])
        ),
    }

    if event.get("block_hash"):
        checks["block_hash"] = (
            receipt.get("blockHash", "").lower()
            == event["block_hash"].lower()
        )

    log_result = verify_logs(
        event,
        {
            "status": "available",
            "result": receipt.get("logs", []),
        },
    )

    checks["event_matched"] = log_result["status"] == "matched"

    return {
        "status": "matched" if all(checks.values()) else "mismatch",
        "checks": checks,
        "event_verification": log_result,
    }


def verify_block_receipts(event, response):
    if response["status"] != "available":
        return {"status": response["status"]}

    candidates = [
        receipt for receipt in response["result"]
        if receipt.get("transactionHash", "").lower()
        == event["transaction_hash"].lower()
    ]

    if len(candidates) != 1:
        return {
            "status": "mismatch",
            "candidate_count": len(candidates),
        }

    return verify_receipt(
        event,
        {
            "status": "available",
            "result": candidates[0],
        },
    )


def verify_historical_state(event, before, after):
    result = {
        "before_status": before["status"],
        "after_status": after["status"],
    }

    if before["status"] != "available" or after["status"] != "available":
        result["status"] = "unavailable"

        if "state_pruned" in (
            before["status"],
            after["status"],
        ):
            result["status"] = "state_pruned"

        return result

    for response in (before, after):
        value = response["result"]

        if not isinstance(value, str) or len(value) != 66:
            result["status"] = "invalid_supply_response"
            return result

    supply_before = num(before["result"])
    supply_after = num(after["result"])
    delta = supply_after - supply_before

    expected = int(event["amount_raw"])

    if event["kind"] == "burn":
        expected = -expected

    result.update({
        "status": "matched" if delta == expected else "mismatch",
        "supply_before_raw": str(supply_before),
        "supply_after_raw": str(supply_after),
        "block_delta_raw": str(delta),
        "expected_event_delta_raw": str(expected),
        "residual_raw": str(delta - expected),
        "scope": "block-level state change, not transaction attribution",
    })

    return result


def safe_check(function, *args):
    try:
        return function(*args)
    except Exception as exc:
        return {
            "status": "verification_error",
            "error": str(exc),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    parser.add_argument("--rpc", default=RPC)

    args = parser.parse_args()

    with args.events.open(encoding="utf-8-sig", newline="") as file:
        events = list(csv.DictReader(file))

    required_fields = {
        "token", "kind", "transaction_hash", "block",
        "log_index", "from", "to", "amount_raw",
    }

    if not events:
        raise ValueError("Event CSV is empty")

    for event in events:
        if not required_fields.issubset(event):
            raise ValueError("Missing required event CSV columns")

        if event["token"] not in TOKENS:
            raise ValueError("Unexpected token")

        if event["kind"] not in ("mint", "burn"):
            raise ValueError("Unexpected event type")

        if int(event["block"]) < 1:
            raise ValueError("Invalid block number")

        if int(event["amount_raw"]) < 0:
            raise ValueError("Invalid event amount")

        zero = "0x" + "0" * 40

        if event["kind"] == "mint" and event["from"].lower() != zero:
            raise ValueError("Mint event has nonzero sender")

        if event["kind"] == "burn" and event["to"].lower() != zero:
            raise ValueError("Burn event has nonzero recipient")

    keys = [
        (e["transaction_hash"].lower(), int(e["log_index"]))
        for e in events
    ]

    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate transaction/log index")

    args.out.mkdir(parents=True, exist_ok=True)

    stem = "rayls_rwa_verification_" + timestamp()

    summary_path = args.out / (stem + ".json")
    capture_path = args.out / (stem + ".rpc.jsonl")

    report = {
        "started_at_utc": now(),
        "rpc_endpoint": args.rpc,
        "expected_chain_id": CHAIN_ID,
        "events_file": args.events.name,
        "events_file_sha256": hashlib.sha256(
            args.events.read_bytes()
        ).hexdigest(),
        "raw_rpc_capture": capture_path.name,
        "expected_events": len(events),
        "events": [],
    }

    with capture_path.open("x", encoding="utf-8") as capture:
        rpc = RPCClient(args.rpc, capture)

        try:
            chain = rpc.call("eth_chainId", [])

            if chain["status"] != "available":
                raise RuntimeError("Unable to establish chain ID")

            report["chain_id"] = num(chain["result"])

            if report["chain_id"] != CHAIN_ID:
                raise RuntimeError("Wrong chain ID")

            report["latest_block"] = rpc.call("eth_blockNumber", [])

            for event in events:
                tx_hash = event["transaction_hash"]
                block = int(event["block"])
                token = TOKENS[event["token"]]

                row = {
                    "token": event["token"],
                    "kind": event["kind"],
                    "transaction_hash": tx_hash,
                    "block": block,
                    "log_index": int(event["log_index"]),
                    "amount_raw": event["amount_raw"],
                }

                print(
                    f"\n{event['token']} | block {block} | {tx_hash}",
                    flush=True,
                )

                transaction = rpc.call(
                    "eth_getTransactionByHash", [tx_hash]
                )

                receipt = rpc.call(
                    "eth_getTransactionReceipt", [tx_hash]
                )

                logs = rpc.call(
                    "eth_getLogs",
                    [{
                        "fromBlock": hex(block),
                        "toBlock": hex(block),
                        "address": token,
                        "topics": [TRANSFER],
                    }],
                )

                block_receipts = rpc.call(
                    "eth_getBlockReceipts", [hex(block)]
                )

                call = {
                    "to": token,
                    "data": "0x18160ddd",
                }

                before = rpc.call(
                    "eth_call", [call, hex(block - 1)]
                )

                after = rpc.call(
                    "eth_call", [call, hex(block)]
                )

                row["transaction"] = safe_check(
                    verify_transaction, event, transaction
                )

                row["receipt"] = safe_check(
                    verify_receipt, event, receipt
                )

                row["direct_logs"] = safe_check(
                    verify_logs, event, logs
                )

                row["block_receipts"] = safe_check(
                    verify_block_receipts, event, block_receipts
                )

                row["historical_state"] = safe_check(
                    verify_historical_state, event, before, after
                )

                report["events"].append(row)

                for method in (
                    "transaction",
                    "receipt",
                    "direct_logs",
                    "block_receipts",
                    "historical_state",
                ):
                    print(
                        f"  {method}: {row[method]['status']}",
                        flush=True,
                    )

        except Exception as exc:
            report["fatal_error"] = str(exc)

        finally:
            rpc.session.close()

    methods = (
        "transaction",
        "receipt",
        "direct_logs",
        "block_receipts",
        "historical_state",
    )

    report["summary"] = {
        method: dict(Counter(
            row[method]["status"]
            for row in report["events"]
        ))
        for method in methods
    }

    report["historical_state_calls"] = dict(Counter(
        row["historical_state"].get(key, "unknown")
        for row in report["events"]
        for key in ("before_status", "after_status")
    ))

    report["processed_events"] = len(report["events"])
    report["rpc_request_count"] = rpc.counter
    report["finished_at_utc"] = now()

    report["raw_rpc_capture_sha256"] = hashlib.sha256(
        capture_path.read_bytes()
    ).hexdigest()

    report["limitations"] = [
        "Transaction retrieval does not establish execution success.",
        "Empty or null RPC results do not prove event absence.",
        "State pruning does not establish why receipts are unavailable.",
        "Block-level supply changes do not establish transaction attribution.",
        "Explorer-indexed events remain distinct from RPC-confirmed logs.",
    ]

    with summary_path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)

    print("\nSUMMARY")
    print(json.dumps(report["summary"], indent=2))

    print("\nHistorical state calls:")
    print(json.dumps(report["historical_state_calls"], indent=2))

    print("\nSaved:", summary_path)
    print("Saved:", capture_path)

    if report.get("fatal_error"):
        print("Fatal error:", report["fatal_error"])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
