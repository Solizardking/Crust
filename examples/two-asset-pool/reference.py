#!/usr/bin/env python3
"""BUILD-08 independent reference for the two-asset pool accounting model.

Exact integer / Fraction arithmetic, Python 3 standard library only,
deterministic. Mirrors pool.crust formulas independently and verifies the
accounting invariants. Fictional offline amounts only: no funds, wallet,
signing, deployment, or live API.

Run:  python3 reference.py
Exit: 0 when every check passes, 1 otherwise (fails loudly).
"""
from fractions import Fraction

U64_MAX = 2**64 - 1
checks = 0


def ok(cond, msg):
    global checks
    checks += 1
    if not cond:
        raise SystemExit(f"FAIL: {msg}")


def mul_fits(a, b):
    return a == 0 or b <= U64_MAX // a


def deposit_shares(reserve_a, total, dep_a):
    return dep_a if total == 0 else dep_a * total // reserve_a


def deposit_b_required(reserve_a, reserve_b, total, dep_a):
    return dep_a if total == 0 else dep_a * reserve_b // reserve_a


def withdraw(reserve, total, shares):
    return shares * reserve // total


def swap_out(reserve_in, reserve_out, amount_in, fee_bps):
    net = amount_in * (10000 - fee_bps) // 10000
    return reserve_out * net // (reserve_in + net)


# --- Valid cases -----------------------------------------------------------
# Genesis deposit 1000 A / 1000 B mints 1000 shares (1:1 fictional ratio).
ok(deposit_shares(0, 0, 1000) == 1000, "genesis shares")
ok(deposit_b_required(0, 0, 0, 1000) == 1000, "genesis B side")

# Proportional later deposit: reserves 1000/4000, shares 1000, deposit 250 A
# requires 1000 B and mints 250 shares; ratio and price per share unchanged.
ok(deposit_b_required(1000, 4000, 1000, 250) == 1000, "proportional B")
ok(deposit_shares(1000, 1000, 250) == 250, "proportional shares")

# Floor rounding favours the pool: reserves 3/3, shares 10, deposit 1 A
# mints floor(10/3)=3 shares; existing price per share does not fall.
minted = deposit_shares(3, 10, 1)
ok(minted == 3, "floor mint")
ok(Fraction(3 + 1, 10 + minted) >= Fraction(3, 10), "deposit non-dilution")

# Withdrawal floor + exact full exit.
ok(withdraw(1000, 1000, 250) == 250, "partial withdraw A")
ok(withdraw(4000, 1000, 250) == 1000, "partial withdraw B")
ok(withdraw(1000, 1000, 1000) == 1000, "full exit exact A")
ok(withdraw(4000, 1000, 1000) == 4000, "full exit exact B")

# Swap with 30 bps fee: reserves 1000/1000, pay 100 A.
# net = floor(100*9970/10000) = 99; out = floor(1000*99/1099) = 90.
out = swap_out(1000, 1000, 100, 30)
ok(out == 90, f"swap out {out}")
ok((1000 + 100) * (1000 - out) >= 1000 * 1000, "k non-decreasing after swap")
ok(out < 1000, "swap cannot drain reserve")

# Zero-fee swap: k still never decreases (floor remainder stays in pool).
out0 = swap_out(1000, 4000, 100, 0)
ok((1000 + 100) * (4000 - out0) >= 1000 * 4000, "zero-fee k non-decreasing")

# --- Invalid cases (must be rejected by the *_valid predicates) -----------
ok(deposit_shares(10**6, 10, 1) == 0, "dust deposit mints zero -> reject")
ok(not mul_fits(U64_MAX, 2), "overflow product -> reject")
ok(mul_fits(U64_MAX, 1) and mul_fits(0, U64_MAX), "mul_fits boundaries")
# Zero deposit / zero shares / over-total withdrawal / fee over 100% are
# rejected by deposit_valid / withdraw_valid / swap_valid preconditions in
# pool.crust (amount > 0, 0 < shares <= total, fee_bps <= 10000).
ok(swap_out(1000, 1000, 1, 10000) == 0, "100% fee -> zero out -> reject")

# --- Exhaustive small-state invariants -------------------------------------
for reserve_a in range(1, 120):
    for total in range(1, 120):
        for dep in range(1, 60):
            minted = deposit_shares(reserve_a, total, dep)
            if minted == 0:
                continue  # dust: rejected, never taken
            # Non-dilution of existing holders.
            ok(Fraction(reserve_a + dep, total + minted) >= Fraction(reserve_a, total),
               f"dilution ra={reserve_a} s={total} dep={dep}")
            # Round trip: withdraw the minted shares immediately, never
            # receive more A than deposited.
            back = withdraw(reserve_a + dep, total + minted, minted)
            ok(back <= dep, f"round trip ra={reserve_a} s={total} dep={dep} back={back}")
        for shares in range(1, total):
            paid = withdraw(reserve_a, total, shares)
            if paid == 0:
                continue  # zero-payout burn: rejected
            ok(Fraction(reserve_a - paid, total - shares) >= Fraction(reserve_a, total),
               f"withdraw dilution ra={reserve_a} s={total} w={shares}")

for reserve_in in (1, 7, 100, 999, 10**6, 10**12):
    for reserve_out in (1, 13, 100, 4000, 10**6, 10**12):
        for amount_in in (1, 3, 100, 10**5, 10**9):
            for fee_bps in (0, 30, 100, 500):
                out = swap_out(reserve_in, reserve_out, amount_in, fee_bps)
                ok(out < reserve_out, "swap out below reserve")
                ok((reserve_in + amount_in) * (reserve_out - out) >= reserve_in * reserve_out,
                   f"k fell ri={reserve_in} ro={reserve_out} in={amount_in} fee={fee_bps}")

# --- Multi-step conservation sequence --------------------------------------
# Deterministic sequence of deposits, swaps and withdrawals; share
# accounting always sums to total_shares and reserves never go negative.
reserve_a, reserve_b, total = 0, 0, 0
holders = {}
dep = 5000
minted = deposit_shares(reserve_a, total, dep)
reserve_a += dep
reserve_b += deposit_b_required(0, 0, 0, dep)
total += minted
holders["alice"] = minted
for i in range(200):
    if i % 3 == 0:  # bob deposits
        dep = 10 + i
        minted = deposit_shares(reserve_a, total, dep)
        if minted:
            reserve_b += deposit_b_required(reserve_a, reserve_b, total, dep)
            reserve_a += dep
            total += minted
            holders["bob"] = holders.get("bob", 0) + minted
    elif i % 3 == 1:  # swap A -> B, 30 bps
        amount_in = 5 + i % 50
        out = swap_out(reserve_a, reserve_b, amount_in, 30)
        if out:
            k_before = reserve_a * reserve_b
            reserve_a += amount_in
            reserve_b -= out
            ok(reserve_a * reserve_b >= k_before, f"k fell at step {i}")
    else:  # alice withdraws a little
        shares = min(holders.get("alice", 0), 3)
        if shares and shares < total:
            paid_a = withdraw(reserve_a, total, shares)
            paid_b = withdraw(reserve_b, total, shares)
            if paid_a and paid_b:
                reserve_a -= paid_a
                reserve_b -= paid_b
                total -= shares
                holders["alice"] -= shares
    ok(sum(holders.values()) == total, f"share sum mismatch step {i}")
    ok(reserve_a > 0 and reserve_b > 0 and total > 0, f"state broke step {i}")

print(f"PASS: {checks} checks; final reserves A={reserve_a} B={reserve_b} shares={total}")
