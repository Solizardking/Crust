#!/usr/bin/env python3
"""Deterministic synthetic verifier for PL-02 cumulative funding bounds.

Mirrors the exact integer arithmetic from aeyakovenko/percolator-lean@31340bc
(Percolator/Layout.lean, Core/Audit/Funding.lean, Core/Audit/Cranks.lean).
Zero external dependencies; strictly offline and synthetic.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES_PATH = HERE / "fixtures.json"
RESULTS_PATH = HERE / "results.json"

# Exact constants from Percolator/Layout.lean @ 31340bc
K_SCALE = 10_000
BPS_DEN = 10_000
SLOTS_PER_8H = 72_000
OUTAGE_CAP_SLOTS = SLOTS_PER_8H * 10  # 720,000 (80h at 400ms/slot)
PREM_FULL = 1_000_000_000_000
PER_UNIT = (PREM_FULL * SLOTS_PER_8H) // K_SCALE  # 7,200,000,000,000
MAX_PRICE = 1_000_000_000_000


def sign_int(x: int) -> int:
    if x > 0:
        return 1
    if x < 0:
        return -1
    return 0


def top_prem(max_move_bps: int, cap_bps: int) -> int:
    return min(max_move_bps, cap_bps) * (PREM_FULL // BPS_DEN)


def speed_prem(max_move_bps: int, cap_bps: int, fade_slots: int) -> int:
    if fade_slots == 0:
        return 0
    return top_prem(max_move_bps, cap_bps) // fade_slots


def size_at(abs_prem: int, speed: int, i: int) -> int:
    # Nat truncating subtraction in Lean
    v = abs_prem - speed * i
    return v if v > 0 else 0


def sum_sizes(abs_prem: int, speed: int, start_i: int, end_i: int) -> int:
    """Closed-form exact sum of max(0, abs_prem - speed * i) for i in [start_i, end_i)."""
    if end_i <= start_i or abs_prem <= 0:
        return 0
    if speed == 0:
        return abs_prem * (end_i - start_i)
    # Last index where abs_prem - speed * i > 0
    max_i = (abs_prem - 1) // speed
    hi = min(end_i - 1, max_i)
    if hi < start_i:
        return 0
    n = hi - start_i + 1
    first = abs_prem - speed * start_i
    last = abs_prem - speed * hi
    return n * (first + last) // 2


def run_step(
    *,
    last_oracle_slot: int,
    mark: int,
    new_mark: int,
    slot: int,
    owed: int,
    premium: int,
    premium_slot: int,
    max_move_bps: int,
    cap_bps: int,
    fade_slots: int,
    empty: bool,
    apply_outage_cap: bool = True,
) -> dict:
    assert slot > last_oracle_slot, f"slot {slot} must be > last_oracle_slot {last_oracle_slot}"
    dt = slot - last_oracle_slot
    top = top_prem(max_move_bps, cap_bps)
    spd = speed_prem(max_move_bps, cap_bps, fade_slots)
    assert abs(premium) <= top, f"|premium| {abs(premium)} > top {top}"

    counted = last_oracle_slot + (min(dt, OUTAGE_CAP_SLOTS) if apply_outage_cap else dt)
    from_i = max(last_oracle_slot, premium_slot) - premium_slot
    to_i = counted - premium_slot
    delta_mag = sum_sizes(abs(premium), spd, from_i, to_i)
    delta_owed = sign_int(premium) * delta_mag
    owed_now = owed + delta_owed

    step_bps = (max_move_bps // 2) if (dt == 1 and max_move_bps > 1) else max_move_bps
    budget = (mark * step_bps) // BPS_DEN
    diff = abs(new_mark - mark)
    if not empty:
        assert diff <= budget, f"diff {diff} exceeds budget {budget}"

    if empty:
        funding = 0
        charged = 0
        left = 0
    else:
        raw_fund = (abs(owed_now) * mark) // PER_UNIT
        funding = min(raw_fund, (budget - diff) * K_SCALE)
        if funding == 0:
            charged = 0
        else:
            charged = (funding * PER_UNIT + mark - 1) // mark
        assert charged <= abs(owed_now), f"charged {charged} > |owed_now| {abs(owed_now)}"
        left_mag = min(abs(owed_now) - charged, top * OUTAGE_CAP_SLOTS if apply_outage_cap else abs(owed_now))
        left = sign_int(owed_now) * left_mag

    gain = (new_mark - mark) * K_SCALE - sign_int(owed_now) * funding
    return {
        "slot": slot,
        "dt": dt,
        "mark": mark,
        "new_mark": new_mark,
        "budget": budget,
        "diff": diff,
        "delta_owed": delta_owed,
        "owed_now": owed_now,
        "funding": funding,
        "charged": charged,
        "left": left,
        "gain": gain,
        "top": top,
        "t1_step_lhs": diff * K_SCALE + funding,
        "t1_step_rhs": budget * K_SCALE,
        "t2_delta_ok": abs(delta_owed) <= top * OUTAGE_CAP_SLOTS,
        "t2_left_ok": abs(left) <= top * OUTAGE_CAP_SLOTS,
    }


def evaluate_scenario(sc: dict, apply_outage_cap: bool = True) -> dict:
    last_slot = sc["initial_slot"]
    mark = sc["initial_mark"]
    max_mark = sc["max_mark"]
    max_move_bps = sc["maxMoveBps"]
    cap_bps = sc["capBps"]
    fade_slots = sc["fadeSlots"]
    empty = sc["empty"]
    top = top_prem(max_move_bps, cap_bps)

    owed = 0
    premium = 0
    premium_slot = last_slot
    sum_abs_delta = 0
    sum_charged = 0
    sum_funding = 0
    step_results = []

    for st in sc["steps"]:
        tb = st.get("trade_before")
        if tb is not None:
            premium = tb["premium_bps"] * (PREM_FULL // BPS_DEN)
            premium_slot = tb["trade_slot"]
        assert mark <= max_mark, f"mark {mark} > max_mark {max_mark}"
        res = run_step(
            last_oracle_slot=last_slot,
            mark=mark,
            new_mark=st["new_mark"],
            slot=st["slot"],
            owed=owed,
            premium=premium,
            premium_slot=premium_slot,
            max_move_bps=max_move_bps,
            cap_bps=cap_bps,
            fade_slots=fade_slots,
            empty=empty,
            apply_outage_cap=apply_outage_cap,
        )
        step_results.append(res)
        sum_abs_delta += abs(res["delta_owed"])
        sum_charged += res["charged"]
        sum_funding += res["funding"]
        owed = res["left"]
        mark = st["new_mark"]
        last_slot = st["slot"]

    dt_total = last_slot - sc["initial_slot"]
    t1_ok = all(r["t1_step_lhs"] <= r["t1_step_rhs"] for r in step_results)
    t2_ok = all(r["t2_delta_ok"] and r["t2_left_ok"] for r in step_results)
    t3_delta_bound = top * dt_total
    t3_funding_bound = (min(cap_bps, max_move_bps) * max_mark * K_SCALE * dt_total) // (BPS_DEN * SLOTS_PER_8H)
    t3_ok = (
        sum_abs_delta <= t3_delta_bound
        and sum_charged + abs(owed) <= sum_abs_delta
        and sum_funding <= t3_funding_bound
    )
    return {
        "id": sc["id"],
        "dt_total": dt_total,
        "steps": len(step_results),
        "sum_abs_delta": sum_abs_delta,
        "sum_charged": sum_charged,
        "final_left": owed,
        "sum_funding": sum_funding,
        "t3_funding_bound": t3_funding_bound,
        "t3_funding_bound_issue474": t3_funding_bound + len(step_results),
        "t1_ok": t1_ok,
        "t2_ok": t2_ok,
        "t3_ok": t3_ok,
        "all_ok": t1_ok and t2_ok and t3_ok,
    }


def run_seeded_stress(seed: int = 20261225, histories: int = 200) -> dict:
    rng = random.Random(seed)
    total_steps = 0
    for _ in range(histories):
        max_move_bps = rng.randint(1, 1500)
        cap_bps = rng.randint(0, 1000)
        fade_slots = rng.choice([0, 1000, 10_000, 72_000, 65_535])
        n_steps = rng.randint(1, 12)
        initial_slot = rng.randint(0, 1_000_000)
        initial_mark = rng.randint(10_000, MAX_PRICE // 10)
        eff_bps = min(max_move_bps, cap_bps)
        slot = initial_slot
        mark = initial_mark
        max_mark = mark
        steps = []
        for _ in range(n_steps):
            dt = rng.choice([1, 2, 10, 500, 18_000, 72_000, 720_000, 1_200_000])
            step_bps = (max_move_bps // 2) if (dt == 1 and max_move_bps > 1) else max_move_bps
            budget = (mark * step_bps) // BPS_DEN
            move = rng.randint(-budget, budget) if budget > 0 else 0
            new_mark = max(1, min(MAX_PRICE, mark + move))
            if abs(new_mark - mark) > budget:
                new_mark = mark
            max_mark = max(max_mark, new_mark)
            tb = None
            if rng.random() < 0.7:
                prem_bps = rng.randint(-eff_bps, eff_bps) if eff_bps > 0 else 0
                trade_slot = rng.randint(slot, slot + dt)
                tb = {"premium_bps": prem_bps, "trade_slot": trade_slot}
            slot += dt
            steps.append({"slot": slot, "new_mark": new_mark, "trade_before": tb})
            mark = new_mark
        sc = {
            "id": "stress",
            "maxMoveBps": max_move_bps,
            "capBps": cap_bps,
            "fadeSlots": fade_slots,
            "empty": False,
            "initial_slot": initial_slot,
            "initial_mark": initial_mark,
            "max_mark": max_mark,
            "steps": steps,
        }
        out = evaluate_scenario(sc, apply_outage_cap=True)
        assert out["all_ok"], f"Stress failure: {out}"
        total_steps += n_steps
    return {"seed": seed, "histories": histories, "total_steps": total_steps, "all_ok": True}


def main() -> int:
    assert PER_UNIT == 7_200_000_000_000
    assert PREM_FULL % BPS_DEN == 0
    assert PREM_FULL % K_SCALE == 0

    data = json.loads(FIXTURES_PATH.read_text())
    results = [evaluate_scenario(sc, apply_outage_cap=True) for sc in data["scenarios"]]
    all_scenarios_ok = all(r["all_ok"] for r in results)

    # Mutation check: removing the 80h cap on S04_outage_100h_single_step MUST fail T2
    s04 = next(sc for sc in data["scenarios"] if sc["id"] == "S04_outage_100h_single_step")
    mutated = evaluate_scenario(s04, apply_outage_cap=False)
    mutation_caught = not mutated["t2_ok"]

    stress = run_seeded_stress()
    summary = {
        "schema": "percolator-pl02-results/v1",
        "source_commit": data["source_commit"],
        "constants": {
            "K_SCALE": K_SCALE,
            "BPS_DEN": BPS_DEN,
            "SLOTS_PER_8H": SLOTS_PER_8H,
            "OUTAGE_CAP_SLOTS": OUTAGE_CAP_SLOTS,
            "PREM_FULL": PREM_FULL,
            "PER_UNIT": PER_UNIT,
        },
        "scenarios_passed": sum(1 for r in results if r["all_ok"]),
        "scenarios_total": len(results),
        "all_scenarios_ok": all_scenarios_ok,
        "mutation_check_s04_no_80h_cap_caught": mutation_caught,
        "stress": stress,
        "scenarios": results,
    }
    if "--write-results" in sys.argv:
        RESULTS_PATH.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({
        "scenarios_passed": summary["scenarios_passed"],
        "scenarios_total": summary["scenarios_total"],
        "mutation_caught": mutation_caught,
        "stress_histories": stress["histories"],
        "stress_steps": stress["total_steps"],
        "all_ok": all_scenarios_ok and mutation_caught and stress["all_ok"],
    }, indent=2))
    return 0 if (all_scenarios_ok and mutation_caught and stress["all_ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
