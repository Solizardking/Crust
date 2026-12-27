#!/usr/bin/env python3
"""Independent reference model for BUILD-01 bounded inventory.

Written separately from bounded_inventory.crust, directly from the issue
plan. It mirrors the refusal rules in plain Python so the synthetic cases
in expected-results.txt can be cross-checked without the Crust compiler.
A refused operation leaves the state unchanged.
"""

class Inventory:
    def __init__(self, capacity):
        self.capacity = capacity
        self.on_hand = 0
        self.reserved = 0

    def state(self):
        return (self.capacity, self.on_hand, self.reserved)

    def restock(self, q):
        if q == 0 or q > self.capacity - self.on_hand:
            return False
        self.on_hand += q
        return True

    def reserve(self, q):
        if q == 0 or q > self.on_hand - self.reserved:
            return False
        self.reserved += q
        return True

    def release(self, q):
        if q == 0 or q > self.reserved:
            return False
        self.reserved -= q
        return True

    def ship(self, q):
        if q == 0 or q > self.reserved:
            return False
        self.on_hand -= q
        self.reserved -= q
        return True

# (capacity, [(op, qty, expected_ok, expected_state_after), ...])
CASES = [
    # Zero capacity refuses every restock.
    (0, [("restock", 1, False, (0, 0, 0)),
         ("reserve", 1, False, (0, 0, 0))]),
    # Restock exactly to capacity, then one over is refused.
    (5, [("restock", 5, True, (5, 5, 0)),
         ("restock", 1, False, (5, 5, 0)),
         # Reserve exactly all stock, then one over is refused.
         ("reserve", 5, True, (5, 5, 5)),
         ("reserve", 1, False, (5, 5, 5)),
         # Release more than reserved is refused; exact release works.
         ("release", 6, False, (5, 5, 5)),
         ("release", 2, True, (5, 5, 3)),
         # Ship reserved stock; shipping more than reserved is refused,
         # so unreserved stock cannot ship.
         ("ship", 4, False, (5, 5, 3)),
         ("ship", 3, True, (5, 2, 0)),
         # Zero-quantity operations are all refused.
         ("restock", 0, False, (5, 2, 0)),
         ("reserve", 0, False, (5, 2, 0)),
         ("release", 0, False, (5, 2, 0)),
         ("ship", 0, False, (5, 2, 0)),
         # Restock back up to capacity after shipping, one over refused.
         ("restock", 3, True, (5, 5, 0)),
         ("restock", 1, False, (5, 5, 0))]),
    # Partial flows keep reserved <= on_hand <= capacity throughout.
    (10, [("restock", 4, True, (10, 4, 0)),
          ("reserve", 3, True, (10, 4, 3)),
          ("restock", 6, True, (10, 10, 3)),
          ("reserve", 7, True, (10, 10, 10)),
          ("ship", 10, True, (10, 0, 0))]),
]

def main():
    failures = 0
    total = 0
    for capacity, steps in CASES:
        inv = Inventory(capacity)
        for op, qty, want_ok, want_state in steps:
            total += 1
            got_ok = getattr(inv, op)(qty)
            got_state = inv.state()
            ok = got_ok == want_ok and got_state == want_state
            print(f"capacity={capacity} {op}({qty}) -> "
                  f"{'ok' if got_ok else 'refused'} state={got_state} "
                  f"{'PASS' if ok else 'FAIL want ' + str((want_ok, want_state))}")
            if not ok:
                failures += 1
            assert inv.reserved <= inv.on_hand <= inv.capacity
    print(f"{total - failures}/{total} reference cases pass")
    return 1 if failures else 0

if __name__ == "__main__":
    raise SystemExit(main())
