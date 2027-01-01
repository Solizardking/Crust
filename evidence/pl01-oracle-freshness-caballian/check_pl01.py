#!/usr/bin/env python3
"""Independent verifier for PL-01 (Crust oracle freshness reference model).

Three independent evidence layers are compared:
  1. declared expectations in fixtures.json (hand-computed boundaries),
  2. an independent exact-integer Python oracle written from the mathematical
     specification in REPORT.md (arbitrary precision, no Crust code imported),
  3. the native Crust model compiled through `python3 -m crustcli compile
     --target python` to executable Python.

Also runs exhaustive small-domain lemma checks and three deliberate negative
controls (one-line mutations that must flip a verdict).

Offline, synthetic fixtures only. No network, wallets, live prices or markets.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
U64_MAX = 2**64 - 1
PRICE_CAP = 1_000_000_000_000


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Independent exact-integer oracle (mathematical spec, Python arbitrary ints)
# ---------------------------------------------------------------------------
def diff(a: int, b: int) -> int:
    """Saturating difference: max(0, a - b), used for monotone time stamps."""
    return a - b if a >= b else 0


def within_window(ms: int, mfa: int, multiplier: int = 1) -> bool:
    """multiplier * ms + mfa fits in u64 without wraparound."""
    return 0 <= ms and 0 <= mfa and multiplier * ms + mfa <= U64_MAX


def o_non_hybrid_slot(a: dict) -> bool:
    now, pub, moved = a["now_slot"], a["pub_slot"], a["moved_at"]
    ms, mfa, price = a["max_staleness"], a["max_feed_age"], a["price_ticks"]
    return (0 < price <= PRICE_CAP
            and within_window(ms, mfa, 1)
            and pub <= moved <= now
            and diff(moved, pub) <= mfa
            and diff(now, moved) <= ms
            and diff(now, pub) <= ms + mfa)


def o_non_hybrid_pyth(a: dict) -> bool:
    ns, cs = a["now_slot"], a["crank_slot"]
    pt, ct = a["pub_unix_ts"], a["crank_unix_ts"]
    ms, mfa = a["max_staleness"], a["max_feed_age"]
    return (cs <= ns and pt <= ct
            and diff(ns, cs) <= ms
            and diff(ct, pt) <= mfa)


def o_hybrid_unfixed(a: dict) -> bool:
    now, pub, moved = a["now_slot"], a["pub_slot"], a["moved_at"]
    ms, mfa, price = a["max_staleness"], a["max_feed_age"], a["price_ticks"]
    return (0 < price <= PRICE_CAP
            and within_window(ms, mfa, 2)
            and pub <= moved <= now
            and diff(moved, pub) <= mfa
            and diff(now, moved) <= 2 * ms
            and diff(now, pub) <= 2 * ms + mfa)


def o_hybrid_fixed(a: dict) -> bool:
    now, pub, moved = a["now_slot"], a["pub_slot"], a["moved_at"]
    ms, mfa, cranks = a["max_staleness"], a["max_feed_age"], a["convergence_cranks"]
    return (within_window(ms + cranks, mfa, 1)
            and pub <= moved <= now
            and diff(moved, pub) <= mfa
            and diff(now, moved) <= ms + cranks
            and diff(now, pub) <= ms + cranks + mfa)


def o_young(a: dict) -> bool:
    return diff(a["age"], 0) <= a["max_staleness"]


def oracle(group: str, a: dict) -> bool:
    if group in ("A_nonhybrid_slot", "E_price", "F_overflow") and "convergence_cranks" not in a:
        return o_non_hybrid_slot(a)
    if group == "B_nonhybrid_pyth":
        return o_non_hybrid_pyth(a)
    if group == "C_hybrid_unfixed":
        return o_hybrid_unfixed(a)
    if group in ("D_hybrid_fixed", "F_overflow") and "convergence_cranks" in a:
        return o_hybrid_fixed(a)
    if group == "G_young_winddown":
        return o_young(a)
    raise ValueError("unhandled group " + group)


# ---------------------------------------------------------------------------
# Compiled Crust bridge
# ---------------------------------------------------------------------------
def load_crust_module(path: Path):
    spec = importlib.util.spec_from_file_location("crust_pl01_model", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["crust_pl01_model"] = mod
    spec.loader.exec_module(mod)
    return mod


def crust_accept(group: str, a: dict, mod) -> bool:
    if group in ("A_nonhybrid_slot", "E_price", "F_overflow") and "convergence_cranks" not in a:
        return bool(mod.accept_non_hybrid_slot(
            a["now_slot"], a["pub_slot"], a["moved_at"],
            a["max_staleness"], a["max_feed_age"], a["price_ticks"]))
    if group == "B_nonhybrid_pyth":
        return bool(mod.non_hybrid_pyth_young_ok(
            a["now_slot"], a["crank_slot"], a["pub_unix_ts"], a["crank_unix_ts"],
            a["max_staleness"], a["max_feed_age"]))
    if group == "C_hybrid_unfixed":
        return bool(mod.accept_hybrid_unfixed(
            a["now_slot"], a["pub_slot"], a["moved_at"],
            a["max_staleness"], a["max_feed_age"], a["price_ticks"]))
    if group in ("D_hybrid_fixed", "F_overflow") and "convergence_cranks" in a:
        return bool(mod.hybrid_fixed_young_ok(
            a["now_slot"], a["pub_slot"], a["moved_at"],
            a["max_staleness"], a["max_feed_age"], a["convergence_cranks"]))
    if group == "G_young_winddown":
        return bool(mod.young(a["age"], a["max_staleness"]))
    raise ValueError("unhandled group " + group)


# ---------------------------------------------------------------------------
# Exhaustive small-domain lemma checks (Python exact integers)
# ---------------------------------------------------------------------------
def lemma_checks():
    checked = {"transitivity_non_hybrid": 0, "doubling_hybrid": 0,
               "convergence_fixed": 0, "winddown_duality": 0, "failures": []}
    for ms in range(0, 7):
        for mfa in range(0, 7):
            for cranks in range(0, 5):
                for now in range(0, 22):
                    for moved in range(0, now + 1):
                        for pub in range(0, moved + 1):
                            local_ok = diff(moved, pub) <= mfa
                            adapter_ok = diff(now, moved) <= ms
                            if local_ok and adapter_ok:
                                if not (diff(now, pub) <= ms + mfa):
                                    checked["failures"].append("transitivity_non_hybrid")
                                checked["transitivity_non_hybrid"] += 1
                            if local_ok and diff(now, moved) <= 2 * ms:
                                if not (diff(now, pub) <= 2 * ms + mfa):
                                    checked["failures"].append("doubling_hybrid")
                                checked["doubling_hybrid"] += 1
                            if local_ok and diff(now, moved) <= ms + cranks:
                                if not (diff(now, pub) <= ms + cranks + mfa):
                                    checked["failures"].append("convergence_fixed")
                                checked["convergence_fixed"] += 1
            for age in range(0, 25):
                if (age <= ms) == (not (ms < age)):
                    checked["winddown_duality"] += 1
                else:
                    checked["failures"].append("winddown_duality")
    checked["failures"] = sorted(set(checked["failures"]))
    return checked


# ---------------------------------------------------------------------------
# Negative controls: one-line mutations that must flip a verdict
# ---------------------------------------------------------------------------
def negative_controls(mod):
    controls = []
    # B1: strict `<` instead of `<=` on the staleness cutoff (exact-cutoff case)
    a = {"now_slot": 1100, "moved_at": 100, "max_staleness": 1000}
    good = bool(mod.young(a["now_slot"] - a["moved_at"], a["max_staleness"]))
    broken = bool(mod.broken_strict_staleness(
        a["now_slot"], a["moved_at"], a["max_staleness"]))
    controls.append({"id": "B1_strict_staleness", "input": a,
                     "correct": good, "broken": broken,
                     "detected": good and not broken})

    # B2: hybrid unfixed drops the 2*max_staleness ceiling
    now, ms, mfa = 10_000, 1_000, 100
    moved, pub = now - 2 * ms, now - 2 * ms - mfa
    a = {"now_slot": now, "pub_slot": pub, "moved_at": moved,
         "max_staleness": ms, "max_feed_age": mfa, "price_ticks": 1_000_000}
    good = bool(mod.accept_hybrid_unfixed(now, pub, moved, ms, mfa, a["price_ticks"]))
    broken = bool(mod.broken_hybrid_ignores_doubling(now, pub, moved, ms, mfa))
    controls.append({"id": "B2_hybrid_doubling_dropped", "input": a,
                     "correct": good, "broken": broken,
                     "detected": good and not broken})

    # B3: allows a future publication
    now, ms, mfa = 5_000, 1_000, 100
    moved, pub = 4_000, 5_001
    a = {"now_slot": now, "pub_slot": pub, "moved_at": moved,
         "max_staleness": ms, "max_feed_age": mfa, "price_ticks": 1_000_000}
    good = bool(mod.accept_non_hybrid_slot(now, pub, moved, ms, mfa, a["price_ticks"]))
    broken = bool(mod.broken_allows_future_pub(now, pub, moved, ms, mfa, a["price_ticks"]))
    controls.append({"id": "B3_future_pub_allowed", "input": a,
                     "correct": good, "broken": broken,
                     "detected": not good and broken})
    return controls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--crust-module", type=Path, required=True,
                    help="Python module emitted by crustcli compile --target python")
    ap.add_argument("--out", type=Path, default=HERE / "results.json")
    args = ap.parse_args()

    fixtures = json.loads((HERE / "fixtures.json").read_text())
    mod = load_crust_module(args.crust_module)

    rows = []
    for c in fixtures["cases"]:
        declared = bool(c["expected"])
        indep = oracle(c["group"], c["args"])
        compiled = crust_accept(c["group"], c["args"], mod)
        rows.append({"id": c["id"], "group": c["group"], "declared": declared,
                     "independent_oracle": indep, "crust_compiled": compiled,
                     "pass": declared == indep == compiled})

    lemmas = lemma_checks()
    controls = negative_controls(mod)
    artifacts = ["oracle_freshness.crust", "make_fixtures.py", "fixtures.json",
                 "check_pl01.py"]
    hashes = {p: sha256(HERE / p) for p in artifacts if (HERE / p).exists()}
    hashes[args.crust_module.name] = sha256(args.crust_module)
    for extra in ("oracle_freshness.ir.json", "oracle_freshness.compact.crust"):
        if (HERE / extra).exists():
            hashes[extra] = sha256(HERE / extra)

    result = {
        "slot": "PL-01",
        "verifier": "check_pl01.py",
        "case_count": len(rows),
        "passed": sum(1 for r in rows if r["pass"]),
        "failed_cases": [r["id"] for r in rows if not r["pass"]],
        "lemma_checks": lemmas,
        "negative_controls": controls,
        "negative_controls_detected": sum(1 for c in controls if c["detected"]),
        "artifact_sha256": hashes,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "cases": rows,
    }
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"cases {result['passed']}/{result['case_count']} passed; "
          f"lemmas failures {len(lemmas['failures'])}; "
          f"negative controls detected {result['negative_controls_detected']}/{len(controls)}")
    if result["failed_cases"] or lemmas["failures"] or result["negative_controls_detected"] != len(controls):
        print("FAILURES:", result["failed_cases"], lemmas["failures"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
