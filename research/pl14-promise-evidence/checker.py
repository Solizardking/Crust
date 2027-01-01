#!/usr/bin/env python3
"""PL-14 (#933) promise/evidence checker.

Independent ordinary reference for bounded_ledger.crust (fictional example).
Two routes must agree exactly:
  Route A: direct transcription of the .crust functions.
  Route B: headroom formulation (remaining-first), computed independently.
Supported promises are checked exhaustively over a small domain plus
boundary cases at cap=1000. Overstated claims are negative controls: the
taxonomy gate must label them unsupported, never pass them silently.
Deterministic: writes results.json, prints one PASS line.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent

# --- Route A: direct transcription of bounded_ledger.crust ---
def within_cap_a(total, delta, cap):
    return cap > 0 and total <= cap and delta <= cap - total

def add_bounded_a(total, delta):
    return total + delta

def remaining_a(cap, total):
    return cap - total

# --- Route B: independent headroom formulation ---
def within_cap_b(total, delta, cap):
    if cap == 0 or total > cap:
        return False
    headroom = cap - total
    return delta <= headroom

def add_bounded_b(total, delta):
    # repeated unit increments, no shared code path with route A
    result = total
    for _ in range(delta):
        result += 1
    return result

def remaining_b(cap, total):
    # count up from total to cap
    count = 0
    cursor = total
    while cursor < cap:
        cursor += 1
        count += 1
    return count

# --- Taxonomy gate ---
# Evidence levels: 0 assertion, 1 implementation pinned, 2 property checked
# over stated domain, 3 machine-checked proof over stated model,
# 4 deployed-artifact equivalence. A claim is supported only when its
# claimed level does not exceed the evidence level actually produced here.
PROMISES = [
    {"id": "PL14-P1", "claim": "add_bounded(total, delta) <= cap whenever within_cap(total, delta, cap)",
     "scope": "fictional example, exhaustive cap 0..16, total/delta 0..20, plus cap=1000 boundaries",
     "claimed_level": 2, "evidence_level": 2},
    {"id": "PL14-P2", "claim": "remaining(cap, total) + total == cap whenever total <= cap",
     "scope": "fictional example, same exhaustive domain plus cap=1000 boundaries",
     "claimed_level": 2, "evidence_level": 2},
    {"id": "PL14-P3", "claim": "within_cap is false when delta exceeds the headroom cap - total",
     "scope": "fictional example, same exhaustive domain (negative direction)",
     "claimed_level": 2, "evidence_level": 2},
    {"id": "PL14-P4", "claim": "safe for all u64 inputs, including trap/overflow semantics",
     "scope": "all u64", "claimed_level": 3, "evidence_level": 2},
    {"id": "PL14-P5", "claim": "equivalent to a deployed protocol or deployed code",
     "scope": "deployed systems", "claimed_level": 4, "evidence_level": 0},
    {"id": "PL14-P6", "claim": "overflow impossible in compiled bytes",
     "scope": "compiled artifact", "claimed_level": 3, "evidence_level": 1},
]

def taxonomy_gate(promise):
    return promise["claimed_level"] <= promise["evidence_level"]

def main():
    cases = 0
    p1 = p2 = p3 = 0
    for cap in range(0, 17):
        for total in range(0, 21):
            for delta in range(0, 21):
                cases += 1
                assert within_cap_a(total, delta, cap) == within_cap_b(total, delta, cap)
                if within_cap_a(total, delta, cap):
                    assert add_bounded_a(total, delta) == add_bounded_b(total, delta)
                    assert add_bounded_a(total, delta) <= cap  # P1
                    p1 += 1
                if total <= cap:
                    assert remaining_a(cap, total) == remaining_b(cap, total)
                    assert remaining_a(cap, total) + total == cap  # P2
                    p2 += 1
                if cap > 0 and total <= cap and delta > cap - total:
                    assert within_cap_a(total, delta, cap) is False  # P3
                    p3 += 1
    # Boundary cases at the fictional production-like cap.
    boundaries = []
    for total, delta in [(0, 0), (0, 1000), (999, 1), (1000, 0), (1000, 1), (500, 501)]:
        ok = within_cap_a(total, delta, 1000)
        assert ok == within_cap_b(total, delta, 1000)
        if ok:
            assert add_bounded_a(total, delta) <= 1000
        boundaries.append({"cap": 1000, "total": total, "delta": delta, "within_cap": ok})
    # Negative controls: overstated claims must be refused by the gate.
    verdicts = []
    for promise in PROMISES:
        supported = taxonomy_gate(promise)
        verdicts.append({**promise, "supported": supported})
    assert [v["supported"] for v in verdicts] == [True, True, True, False, False, False]
    # Negative control: an out-of-bound input is caught, not passed silently.
    assert within_cap_a(1000, 1, 1000) is False
    assert within_cap_a(0, 1, 0) is False
    results = {
        "slot": "PL-14",
        "issue": 933,
        "exhaustive_cases": cases,
        "promise_checks": {"PL14-P1": p1, "PL14-P2": p2, "PL14-P3": p3},
        "boundaries_cap_1000": boundaries,
        "promises": verdicts,
        "negative_controls": [
            "out-of-bound delta at full cap refused",
            "zero cap refused",
            "PL14-P4/P5/P6 overstated claims labeled unsupported by taxonomy gate",
        ],
        "routes_agree": True,
    }
    (HERE / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(f"PASS PL-14 exhaustive_cases={cases} P1={p1} P2={p2} P3={p3} "
          f"supported=3 unsupported=3 routes_agree=true")

if __name__ == "__main__":
    main()
