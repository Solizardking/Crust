#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""PERPS-01 evidence: schema/provenance tightening checks (offline, fictional).

Probes tapes that previously were accepted or crashed the replay, and
checks they now fail with structured receipts. Also re-checks the shipped
positive/negative fixtures and receipt provenance labels.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent.parent))
sys.path.insert(0, str(ROOT))

import replay  # noqa: E402

CHECKS = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append({"name": name, "passed": bool(ok), "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}")


def main() -> int:
    base = replay.load_json_bounded(ROOT / "fixtures" / "synthetic_tape.json")
    engine = replay.Engine()

    rec = replay.replay_tape(copy.deepcopy(base), engine)
    check("positive-tape-ok", rec["ok"] and rec["events_applied"] == 3, str(rec["final"]))
    check("receipt-schema-id", rec["schema"] == "crust-perps-receipt/v1")
    check("source-hashes-hex64", all(len(v) == 64 for v in rec["source"].values()))
    check("model-label", rec["model"]["kind"] == "offline-fictional-accounting")
    check("artifact-hash-hex64", len(rec["artifact"]["tape_sha256"]) == 64)
    check("disclaimer-flags-false", all(
        rec[k] is False
        for k in ("live_router", "quote_validity", "custody", "returns", "deployed_code_proof")
    ))

    def probe(name, mutate, code="parse_rejected"):
        tape = copy.deepcopy(base)
        mutate(tape)
        try:
            got = replay.replay_tape(tape, engine)
        except Exception as exc:  # a crash is a failed check, not a pass
            check(name, False, f"crashed: {type(exc).__name__}: {exc}")
            return
        check(name, not got["ok"] and got["failures"][0]["code"] == code,
              got["failures"][0]["detail"] if got["failures"] else "accepted")

    probe("market-id-lowercase", lambda t: t.update(market_id="FICT:lower"))
    probe("market-id-empty-suffix", lambda t: t.update(market_id="FICT:"))
    probe("market-id-too-long", lambda t: t.update(market_id="FICT:" + "A" * 33))
    probe("market-id-non-fict", lambda t: t.update(market_id="REAL:ABC"))
    probe("initial-negative", lambda t: t["initial"].update(long_cash=-5))
    probe("initial-above-u64", lambda t: t["initial"].update(long_cash=1 << 64))
    probe("lots-negative", lambda t: t["events"][0].update(lots=-1))
    probe("seq-negative", lambda t: t["events"][0].update(seq=-1))
    probe("ts-negative", lambda t: t["events"][0].update(ts_ms=-1))
    probe("funding-dir-negative", lambda t: t["events"][0].update(funding_dir=-1))
    probe("unknown-tape-field", lambda t: t.update(extra=1))
    probe("unknown-event-field", lambda t: t["events"][0].update(extra=1))
    probe("bool-is-not-int", lambda t: t["events"][0].update(lots=True))
    probe("float-is-not-int", lambda t: t["events"][0].update(lots=1.0))
    # In-domain values keep their pre-existing engine codes.
    probe("seq-zero-engine-code", lambda t: t["events"][0].update(seq=0), "seq_zero")
    probe("ts-above-bound-engine-code",
          lambda t: t["events"][0].update(ts_ms=1_000_000_001), "timestamp_bound")

    with tempfile.TemporaryDirectory() as tmp:
        dup = Path(tmp) / "dup.json"
        dup.write_text('{"schema": "a", "schema": "b"}', encoding="utf-8")
        try:
            replay.load_json_bounded(dup)
            check("duplicate-json-key", False, "accepted")
        except ValueError as exc:
            check("duplicate-json-key", "duplicate" in str(exc), str(exc))
        nan = Path(tmp) / "nan.json"
        nan.write_text('{"x": Infinity}', encoding="utf-8")
        try:
            replay.load_json_bounded(nan)
            check("non-finite-constant", False, "accepted")
        except ValueError as exc:
            check("non-finite-constant", "non-finite" in str(exc), str(exc))

    bundle = replay.load_json_bounded(ROOT / "fixtures" / "negative_tapes.json")
    neg_ok = True
    for case in bundle["cases"]:
        got = replay.replay_tape(replay.expand_bound_case(case), engine)
        neg_ok = neg_ok and not got["ok"] and got["failures"][0]["code"] == case["expect_code"]
    check("shipped-negative-bundle", neg_ok, f"{len(bundle['cases'])} cases")

    passed = sum(c["passed"] for c in CHECKS)
    summary = {
        "schema": "perps-01-verification/v1",
        "label": "synthetic-offline",
        "passed": passed == len(CHECKS),
        "checks_passed": passed,
        "checks_total": len(CHECKS),
        "python_version": sys.version.split()[0],
        "positive_receipt_sha256": hashlib.sha256(replay.canonical(rec)).hexdigest(),
        "checks": CHECKS,
        "limits": [
            "Offline fictional replay only; no network, signing, trading, or deployment.",
            "In-u64 but out-of-schema values keep existing engine failure codes.",
            "Oversize input files are still rejected pre-parse on stderr, not as a receipt.",
        ],
    }
    out = Path(__file__).resolve().parent / "results.json"
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{passed}/{len(CHECKS)} checks passed; wrote {out.name}")
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
