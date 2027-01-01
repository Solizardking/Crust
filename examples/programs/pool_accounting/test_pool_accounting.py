"""Evidence for pool_accounting.crust.

Proves the program, replays named cases in a local Solana VM (LiteSVM, no network,
no keys) against an independent integer model written from the specification, then
sweeps every sequence of five operations over a fixture alphabet.

    PYTHONPATH=sdk/python python3 test_pool_accounting.py            # named cases + sweep
    PYTHONPATH=sdk/python python3 test_pool_accounting.py --no-sweep # named cases only

Exit code 0 means every case, refusal and sweep step agreed with the model.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

from crust_sdk import LocalVm, prove

SOURCE = Path(__file__).resolve().parent / "pool_accounting.crust"
GENESIS = (1_000_000, 2_000_000, 30)     # x, y, fee_bps: fictional starting reserves


def muldiv(a: int, b: int, c: int) -> int:
    """a * b / c rounded down, the same rounding the program documents."""
    return (a * b) // c


class Model:
    """The specification in plain Python integers. Shares no code with the program."""

    def __init__(self, x: int, y: int, fee_bps: int):
        self.x, self.y, self.shares, self.fee_bps = x, y, x, fee_bps

    def state(self):
        return (self.x, self.y, self.shares)

    def fee_of(self, amount: int) -> int:
        return muldiv(amount, self.fee_bps, 10_000)

    def deposit(self, dx: int, dy: int):
        if dx <= 0 or dy != muldiv(dx, self.y, self.x):
            return None
        minted = muldiv(dx, self.shares, self.x)
        if minted <= 0:
            return None
        self.x += dx
        self.y += dy
        self.shares += minted
        return minted

    def withdraw(self, burn: int):
        if burn <= 0 or burn >= self.shares:
            return None
        out_x = muldiv(burn, self.x, self.shares)
        out_y = muldiv(burn, self.y, self.shares)
        if out_x <= 0 or out_y <= 0 or out_x >= self.x or out_y >= self.y:
            return None
        self.shares -= burn
        self.x -= out_x
        self.y -= out_y
        return out_x, out_y

    def swap_x_for_y(self, amount: int, minimum_out: int):
        if amount <= 0:
            return None
        net = amount - self.fee_of(amount)
        if net <= 0:
            return None
        out = muldiv(net, self.y, self.x + net)
        if out <= 0 or out < minimum_out or out >= self.y:
            return None
        self.x += amount
        self.y -= out
        return out

    def swap_y_for_x(self, amount: int, minimum_out: int):
        if amount <= 0:
            return None
        net = amount - self.fee_of(amount)
        if net <= 0:
            return None
        out = muldiv(net, self.x, self.y + net)
        if out <= 0 or out < minimum_out or out >= self.x:
            return None
        self.y += amount
        self.x -= out
        return out


# The fixture alphabet. Each entry builds its arguments from the current model, so
# a deposit stays ratio-correct as the pool moves, and the refusals stay refusals.
ALPHABET = [
    ("deposit", "deposit_ratio", lambda m: {"dx": 10_000, "dy": muldiv(10_000, m.y, m.x)}),
    ("deposit", "deposit_off_ratio", lambda m: {"dx": 10_000, "dy": muldiv(10_000, m.y, m.x) + 1}),
    ("swap_x_for_y", "swap_x_for_y", lambda m: {"amount": 5_000, "minimum_out": 0}),
    ("swap_y_for_x", "swap_y_for_x", lambda m: {"amount": 7_500, "minimum_out": 0}),
    ("swap_x_for_y", "swap_slippage", lambda m: {"amount": 5_000, "minimum_out": 10**9}),
    ("withdraw", "withdraw", lambda m: {"burn": max(1, m.shares // 100)}),
]


def open_pool(vm, app, owner, name):
    pool = vm.address(name)
    created = vm.send(app.create("Pool", pool, payer=owner),
                      app.instruction("open", {"pool": pool},
                                      {"x": GENESIS[0], "y": GENESIS[1], "fee_bps": GENESIS[2]}))
    if not created.ok:
        raise SystemExit(f"open failed for {name}: {created.error}")
    return pool


def step(vm, app, pool, model, ix, args):
    """Run one instruction, then compare the program's state with the model's."""
    expected = getattr(model, ix)(**args)
    res = vm.send(app.instruction(ix, {"pool": pool}, args))
    state = vm.read("Pool", pool)
    program_state = (state["x"], state["y"], state["shares"])
    if expected is None:
        agree = (not res.ok) and program_state == model.state()
    else:
        agree = res.ok and program_state == model.state()
    return agree, res, expected


def named_cases(vm, app, owner):
    pool = open_pool(vm, app, owner, "pool-named")
    model = Model(*GENESIS)
    cases = [
        ("deposit ratio held", "deposit", {"dx": 10_000, "dy": 20_000}, True),
        ("deposit ratio off by one", "deposit", {"dx": 10_000, "dy": 20_001}, False),
        ("deposit zero", "deposit", {"dx": 0, "dy": 0}, False),
        ("swap x->y", "swap_x_for_y", {"amount": 5_000, "minimum_out": 0}, True),
        ("swap x->y slippage", "swap_x_for_y", {"amount": 5_000, "minimum_out": 20_000}, False),
        ("swap y->x", "swap_y_for_x", {"amount": 7_500, "minimum_out": 0}, True),
        ("withdraw 10% of shares", "withdraw", {"burn": 101_000}, True),
        ("withdraw all shares", "withdraw", {"burn": 1_010_000}, False),
        ("withdraw zero", "withdraw", {"burn": 0}, False),
    ]
    rows, refusals = [], 0
    for name, ix, args, want_ok in cases:
        agree, res, expected = step(vm, app, pool, model, ix, args)
        if want_ok and expected is None:
            agree = False
        if not want_ok:
            refusals += 1
        state = vm.read("Pool", pool)
        rows.append((name, ix, want_ok, res.ok, res.code, agree,
                     (state["x"], state["y"], state["shares"])))
    return rows, refusals


def sweep(vm, app, owner, length=4):
    """Every sequence of `length` operations from ALPHABET, each on a fresh pool."""
    sequences = list(itertools.product(range(len(ALPHABET)), repeat=length))
    steps = refusals = 0
    mismatches = []
    for n, seq in enumerate(sequences):
        pool = open_pool(vm, app, owner, f"pool-sweep-{n}")
        model = Model(*GENESIS)
        for op in seq:
            ix, _label, make = ALPHABET[op]
            args = make(model)
            agree, res, expected = step(vm, app, pool, model, ix, args)
            steps += 1
            if expected is None:
                refusals += 1
            if not agree:
                mismatches.append((n, seq, ix, args))
                break
    return len(sequences), steps, refusals, mismatches


def run(sweep_length=5):
    build = prove(SOURCE)
    print(f"program: {build.name}, {len(build.receipt['rules'])} rules proved, {len(build.elf)} bytes ELF")
    vm = LocalVm(build)
    app, owner = vm.app, vm.wallet("lp owner")

    rows, named_refusals = named_cases(vm, app, owner)
    print(f"\nnamed cases: {len(rows)} ({named_refusals} refusals)")
    print(f"{'case':26} {'instruction':14} {'want':5} {'got':5} {'code':6} {'agree':5} state after")
    for name, ix, want_ok, ok, code, agree, st in rows:
        print(f"{name:26} {ix:14} {str(want_ok):5} {str(ok):5} {str(code):6} {str(agree):5} "
              f"x={st[0]} y={st[1]} shares={st[2]}")
    named_failed = [r[0] for r in rows if not r[5]]

    if sweep_length:
        seqs, steps, refusals, mismatches = sweep(vm, app, owner, sweep_length)
        print(f"\nsweep: {seqs} sequences of {sweep_length} operations, {steps} steps "
              f"({refusals} refusals), {len(mismatches)} mismatches")
        for n, seq, ix, args in mismatches[:5]:
            print(f"  mismatch in sequence {n} {seq} at {ix} {args}")

    ok = not named_failed and not (sweep_length and mismatches)
    print("\nall cases and sweep steps agree with the model" if ok else "\nMISMATCH FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    length = 0 if "--no-sweep" in sys.argv else 5
    raise SystemExit(run(length))
