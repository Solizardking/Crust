#!/usr/bin/env python3
"""Replay named cases and a bounded sweep against the independent integer reference.

Usage:
    python3 examples/subscription-ledger/replay.py --pin
    python3 examples/subscription-ledger/replay.py --check
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "reference"))

import ledger_ref  # noqa: E402


def run_case(case):
    ledger = ledger_ref.SubscriptionLedger(case["owner"], case["quota"])
    rows = []
    for index, step in enumerate(case["steps"]):
        before = ledger.snapshot()
        code = ledger_ref.apply_step(ledger, step)
        after = ledger.snapshot()
        if code is not None and before != after:
            raise SystemExit(f"refusal changed state in {case['name']} step {index}")
        if after[0] != before[0]:
            raise SystemExit(f"owner changed in {case['name']} step {index}")
        if after[1] < before[1]:
            raise SystemExit(f"epoch decreased in {case['name']} step {index}")
        inv = ledger.invariants()
        if not all(inv.values()):
            raise SystemExit(f"invariant broken in {case['name']} step {index}: {inv!r}")
        rows.append(
            {
                "step": index,
                "op": step["op"],
                "status": "refused" if code else "accepted",
                "refusal": code,
                "epoch": ledger.epoch,
                "quota": ledger.quota,
                "used": ledger.used,
                "active": ledger.active,
            }
        )
    return {"name": case["name"], "rows": rows}


def sweep():
    """Bounded exhaustive sweep: all 3-step sequences over a 6-op alphabet."""
    ops = [
        {"op": "record_usage", "signer": "alice", "units": 3},
        {"op": "record_usage", "signer": "mallory", "units": 1},
        {"op": "rollover_epoch", "signer": "alice", "new_quota": 4},
        {"op": "set_quota", "signer": "alice", "new_quota": 2},
        {"op": "set_active", "signer": "alice", "active": 0},
        {"op": "set_active", "signer": "alice", "active": 1},
    ]
    sequences = steps = accepted = refused = 0
    for a in ops:
        for b in ops:
            for c in ops:
                sequences += 1
                ledger = ledger_ref.SubscriptionLedger("alice", 5)
                for step in (a, b, c):
                    before = ledger.snapshot()
                    code = ledger_ref.apply_step(ledger, step)
                    after = ledger.snapshot()
                    steps += 1
                    if code is None:
                        accepted += 1
                    else:
                        refused += 1
                        if before != after:
                            raise SystemExit(f"refusal changed state: {step!r}")
                    if after[0] != before[0] or after[1] < before[1]:
                        raise SystemExit(f"monotonic/owner rule broken by {step!r}")
                    if not all(ledger.invariants().values()):
                        raise SystemExit(f"invariant broken by {step!r} after {(a, b, c)!r}")
    return {"sequences": sequences, "steps": steps, "accepted": accepted, "refused": refused}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--check"
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
    doc = {
        "schema": "subscription-ledger-expected/v1",
        "about": (
            "Expected results for the fictional subscription usage ledger, produced by "
            "the independent integer reference in reference/ledger_ref.py. No Crust import."
        ),
        "cases": [run_case(c) for c in cases],
        "sweep": sweep(),
    }
    target = HERE / "expected_results.json"
    if mode == "--pin":
        target.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("pinned", target)
        print("sweep:", doc["sweep"])
        return
    pinned = json.loads(target.read_text(encoding="utf-8"))
    if pinned != doc:
        print("MISMATCH against", target)
        raise SystemExit(1)
    print(
        f"all {len(doc['cases'])} cases and the {doc['sweep']['sequences']}-sequence sweep "
        "match the pinned results"
    )
    print("sweep:", doc["sweep"])


if __name__ == "__main__":
    main()
