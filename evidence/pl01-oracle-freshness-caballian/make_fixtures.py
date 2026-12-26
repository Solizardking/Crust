#!/usr/bin/env python3
"""Generate the deterministic synthetic fixture corpus for PL-01.

No live clocks, prices, market parameters or accounts are used. Every value is
a fictitious integer chosen to exercise the arithmetic boundaries of the
oracle freshness reference model in oracle_freshness.crust.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
U64_MAX = 2**64 - 1
PRICE_CAP = 1_000_000_000_000
BPS_DEN = 10_000
SLOTS_PER_DAY = 216_000          # 86_400 s / 0.4 s per slot
SLOTS_PER_8H = 72_000            # 28_800 s / 0.4 s per slot
MAX_STALENESS_1W = 7 * SLOTS_PER_DAY   # 1_512_000 slots = 7 days

cases = []


def add(name, group, expect, **args):
    cases.append({"id": name, "group": group, "expected": expect, "args": args})


def slot_case(name, group, expect, now, pub, moved, ms, mfa, price=1_000_000):
    add(name, group, expect, now_slot=now, pub_slot=pub, moved_at=moved,
        max_staleness=ms, max_feed_age=mfa, price_ticks=price)


# ---------------------------------------------------------------------------
# A. Non-hybrid slot feed: exact cutoffs and one-step violations
# ---------------------------------------------------------------------------
MS, MFA = 1_000, 100
# adapter freshness cutoff: now - moved_at = MS
slot_case("A01_nonhybrid_at_adapter_cutoff", "A_nonhybrid_slot", True,
          now=5_000, pub=5_000 - MS - MFA, moved=5_000 - MS, ms=MS, mfa=MFA)
slot_case("A02_nonhybrid_adapter_one_older", "A_nonhybrid_slot", False,
          now=5_000, pub=5_000 - MS - MFA - 1, moved=5_000 - MS - 1, ms=MS, mfa=MFA)
# feed age at crank cutoff: moved_at - pub = MFA
slot_case("A03_nonhybrid_at_feed_cutoff", "A_nonhybrid_slot", True,
          now=5_000, pub=5_000 - MS - MFA, moved=5_000 - MS, ms=MS, mfa=MFA)
slot_case("A04_nonhybrid_feed_one_older_at_crank", "A_nonhybrid_slot", False,
          now=5_000, pub=5_000 - MS - MFA - 1, moved=5_000 - MS, ms=MS, mfa=MFA)
# combined bound: now - pub = MS + MFA exactly, with adapter fresh
slot_case("A05_nonhybrid_at_combined_cutoff", "A_nonhybrid_slot", True,
          now=5_000, pub=5_000 - MS - MFA, moved=5_000 - MS, ms=MS, mfa=MFA)
slot_case("A06_nonhybrid_combined_one_older", "A_nonhybrid_slot", False,
          now=5_000, pub=5_000 - MS - MFA - 1, moved=5_000 - MS, ms=MS, mfa=MFA)
# zero age, equality of timestamps, zero staleness / zero feed age
slot_case("A07_nonhybrid_zero_age", "A_nonhybrid_slot", True,
          now=100, pub=100, moved=100, ms=0, mfa=0)
slot_case("A08_nonhybrid_zero_staleness_one_old", "A_nonhybrid_slot", False,
          now=100, pub=99, moved=100, ms=0, mfa=0)
slot_case("A09_nonhybrid_zero_feed_age_one_old", "A_nonhybrid_slot", False,
          now=100, pub=99, moved=100, ms=MS, mfa=0)
# reversed monotonicity / future publication
slot_case("A10_nonhybrid_future_pub", "A_nonhybrid_slot", False,
          now=5_000, pub=5_001, moved=5_001, ms=MS, mfa=MFA)
slot_case("A11_nonhybrid_future_crank", "A_nonhybrid_slot", False,
          now=5_000, pub=4_000, moved=5_001, ms=MS, mfa=MFA)
slot_case("A12_nonhybrid_pub_after_crank", "A_nonhybrid_slot", False,
          now=5_000, pub=4_999, moved=4_500, ms=MS, mfa=MFA)
# realistic synthetic scale: 8h staleness, 1h feed age (400 ms slots)
slot_case("A13_nonhybrid_8h_staleness_at_cutoff", "A_nonhybrid_slot", True,
          now=2 * SLOTS_PER_8H, pub=2 * SLOTS_PER_8H - SLOTS_PER_8H - SLOTS_PER_8H // 8,
          moved=SLOTS_PER_8H, ms=SLOTS_PER_8H, mfa=SLOTS_PER_8H // 8)
slot_case("A14_nonhybrid_8h_staleness_one_over", "A_nonhybrid_slot", False,
          now=2 * SLOTS_PER_8H, pub=2 * SLOTS_PER_8H - SLOTS_PER_8H - SLOTS_PER_8H // 8 - 1,
          moved=SLOTS_PER_8H, ms=SLOTS_PER_8H, mfa=SLOTS_PER_8H // 8)

# ---------------------------------------------------------------------------
# B. Non-hybrid Pyth feed: slots and unix seconds kept in separate units
# ---------------------------------------------------------------------------
def pyth_case(name, expect, now_slot, crank_slot, pub_ts, crank_ts, ms, mfa):
    add(name, "B_nonhybrid_pyth", expect, now_slot=now_slot, crank_slot=crank_slot,
        pub_unix_ts=pub_ts, crank_unix_ts=crank_ts, max_staleness=ms, max_feed_age=mfa)


pyth_case("B01_pyth_at_both_cutoffs", True, 50_000, 50_000 - 720,
          1_700_000_000 - 3_600, 1_700_000_000, 720, 3_600)
pyth_case("B02_pyth_slot_one_older", False, 50_000, 50_000 - 721,
          1_700_000_000 - 3_600, 1_700_000_000, 720, 3_600)
pyth_case("B03_pyth_unix_one_older", False, 50_000, 50_000 - 720,
          1_700_000_000 - 3_601, 1_700_000_000, 720, 3_600)
pyth_case("B04_pyth_future_pub", False, 50_000, 50_000 - 720,
          1_700_000_001, 1_700_000_000, 720, 3_600)
pyth_case("B05_pyth_future_crank_slot", False, 50_000, 50_001,
          1_700_000_000 - 3_600, 1_700_000_000, 720, 3_600)

# ---------------------------------------------------------------------------
# C. Hybrid after-hours, #464 unfixed: 2 * max_staleness ceiling
# ---------------------------------------------------------------------------
slot_case("C01_hybrid_unfixed_at_2x_cutoff", "C_hybrid_unfixed", True,
          now=10_000, pub=10_000 - 2 * MS - MFA, moved=10_000 - 2 * MS, ms=MS, mfa=MFA)
slot_case("C02_hybrid_unfixed_2x_plus_one", "C_hybrid_unfixed", False,
          now=10_000, pub=10_000 - 2 * MS - MFA - 1, moved=10_000 - 2 * MS - 1,
          ms=MS, mfa=MFA)
slot_case("C03_hybrid_unfixed_1x_but_feed_2x", "C_hybrid_unfixed", False,
          now=10_000, pub=10_000 - 2 * MS - MFA - 1, moved=10_000 - MS,
          ms=MS, mfa=MFA)
slot_case("C04_hybrid_unfixed_at_combined_bound", "C_hybrid_unfixed", True,
          now=10_000, pub=10_000 - 2 * MS - MFA, moved=10_000 - 2 * MS, ms=MS, mfa=MFA)
slot_case("C05_hybrid_unfixed_weekly_staleness_14d", "C_hybrid_unfixed", True,
          now=3 * MAX_STALENESS_1W, pub=3 * MAX_STALENESS_1W - 2 * MAX_STALENESS_1W,
          moved=3 * MAX_STALENESS_1W - 2 * MAX_STALENESS_1W,
          ms=MAX_STALENESS_1W, mfa=0)
slot_case("C06_hybrid_unfixed_weekly_staleness_14d_plus_one", "C_hybrid_unfixed", False,
          now=3 * MAX_STALENESS_1W + 2,
          pub=3 * MAX_STALENESS_1W + 2 - 2 * MAX_STALENESS_1W - 1,
          moved=3 * MAX_STALENESS_1W + 2 - 2 * MAX_STALENESS_1W - 1,
          ms=MAX_STALENESS_1W, mfa=0)

# ---------------------------------------------------------------------------
# D. Hybrid after-hours, #464 fixed: max_staleness + convergence_cranks
# ---------------------------------------------------------------------------
def fixed_case(name, expect, now, pub, moved, ms, mfa, cranks):
    add(name, "D_hybrid_fixed", expect, now_slot=now, pub_slot=pub, moved_at=moved,
        max_staleness=ms, max_feed_age=mfa, convergence_cranks=cranks)


fixed_case("D01_hybrid_fixed_at_cutoff", True, 10_000, 10_000 - MS - 12 - MFA,
           10_000 - MS - 12, MS, MFA, 12)
fixed_case("D02_hybrid_fixed_one_over", False, 10_000, 10_000 - MS - 13 - MFA,
           10_000 - MS - 13, MS, MFA, 12)
fixed_case("D03_hybrid_fixed_zero_convergence", True, 10_000, 10_000 - MS - MFA,
           10_000 - MS, MS, MFA, 0)
fixed_case("D04_hybrid_fixed_zero_convergence_one_over", False, 10_000,
           10_000 - MS - MFA - 1, 10_000 - MS - 1, MS, MFA, 0)
fixed_case("D05_hybrid_fixed_future_pub", False, 10_000, 10_001, 10_001, MS, MFA, 12)

# ---------------------------------------------------------------------------
# E. Price bounds (fictitious ticks)
# ---------------------------------------------------------------------------
slot_case("E01_price_zero", "E_price", False, 1_000, 1_000, 1_000, MS, MFA, price=0)
slot_case("E02_price_one_tick", "E_price", True, 1_000, 1_000, 1_000, MS, MFA, price=1)
slot_case("E03_price_at_cap", "E_price", True, 1_000, 1_000, 1_000, MS, MFA, price=PRICE_CAP)
slot_case("E04_price_above_cap", "E_price", False, 1_000, 1_000, 1_000, MS, MFA, price=PRICE_CAP + 1)
slot_case("E05_price_u64_max", "E_price", False, 1_000, 1_000, 1_000, MS, MFA, price=U64_MAX)

# ---------------------------------------------------------------------------
# F. Checked-arithmetic / overflow guards
# ---------------------------------------------------------------------------
slot_case("F01_window_max_u64", "F_overflow", False,
          U64_MAX, U64_MAX, U64_MAX, U64_MAX, 1)
slot_case("F02_window_max_half", "F_overflow", False,
          U64_MAX, U64_MAX, U64_MAX, U64_MAX // 2 + 1, U64_MAX)
Q = U64_MAX // 4
slot_case("F03_window_safe_large", "F_overflow", True,
          3 * Q, 2 * Q, 2 * Q, Q, Q)
slot_case("F04_hybrid_safe_large", "F_overflow", False,
          U64_MAX, U64_MAX - 2 * Q - 1, U64_MAX - 2 * Q - 1, Q, Q)
fixed_case("F05_fixed_window_overflow", False, U64_MAX, U64_MAX, U64_MAX,
           U64_MAX - 1, 1, 2)
fixed_case("F06_fixed_window_safe", True, U64_MAX, 2 * Q + 3, 2 * Q + 3,
           Q, Q, Q)

# ---------------------------------------------------------------------------
# G. Derived-bound / Young vs wind-down consistency cases
# ---------------------------------------------------------------------------
for k, expected_young in [(0, True), (MS, True), (MS + 1, False), (2 * MS, False)]:
    add(f"G_{k:02d}_young_age_{k}", "G_young_winddown",
        expected_young, age=k, max_staleness=MS)

payload = {
    "schema": "pl01-synthetic-fixtures/v1",
    "units": {
        "slots": "fictitious integer slots (reference cadence 400 ms/slot; 72_000 slots = 8 h)",
        "unix_ts": "fictitious integer unix seconds (Pyth variant only; never added to slots)",
        "price_ticks": "fictitious integer ticks (1_000_000 ticks = 1.0 unit; cap 1_000_000_000_000 ticks)",
    },
    "constants": {
        "U64_MAX": U64_MAX,
        "PRICE_CAP": PRICE_CAP,
        "BPS_DEN": BPS_DEN,
        "SLOTS_PER_8H": SLOTS_PER_8H,
        "SLOTS_PER_DAY": SLOTS_PER_DAY,
    },
    "case_count": len(cases),
    "cases": cases,
}
text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
(HERE / "fixtures.json").write_text(text)
print("wrote", len(cases), "cases; sha256", hashlib.sha256(text.encode()).hexdigest())
