"""Deterministic reference-model tests for pantry_counter.crust.

Mirrors the .crust semantics exactly: open sets capacity with stock 0,
add refuses when stock + amount would exceed capacity, remove refuses
when amount exceeds stock. The invariant stock <= capacity must hold
after every accepted step. Refusals leave state unchanged.
"""
import itertools

class Refused(Exception):
    pass

class Pantry:
    def __init__(self, capacity):
        self.capacity = capacity
        self.stock = 0
    def add(self, amount):
        if not (self.stock + amount <= self.capacity):
            raise Refused("add past capacity")
        self.stock += amount
    def remove(self, amount):
        if not (amount <= self.stock):
            raise Refused("remove past zero")
        self.stock -= amount

def check(p):
    assert 0 <= p.stock <= p.capacity, (p.stock, p.capacity)

def main():
    cases = 0
    # Passing paths, including both boundaries exactly.
    p = Pantry(10); check(p); cases += 1
    p.add(10); assert p.stock == 10; check(p); cases += 1   # fill exactly
    p.remove(10); assert p.stock == 0; check(p); cases += 1 # empty exactly
    p.add(0); p.remove(0); assert p.stock == 0; cases += 1  # zero amounts
    # Refusals (negative controls): state must be unchanged.
    for setup, op, amount in [(0, "add", 11), (10, "add", 1),
                              (0, "remove", 1), (3, "remove", 4)]:
        p = Pantry(10)
        if setup: p.add(setup)
        before = p.stock
        try:
            getattr(p, op)(amount)
            raise AssertionError(f"{op}({amount}) at stock {setup} must refuse")
        except Refused:
            assert p.stock == before
        check(p); cases += 1
    # Exhaustive small-state sweep: every capacity 0..6, every stock,
    # every amount 0..8, both ops — accept iff the guard allows it.
    for capacity in range(7):
        for stock in range(capacity + 1):
            for amount in range(9):
                for op in ("add", "remove"):
                    p = Pantry(capacity); p.stock = stock
                    allowed = (stock + amount <= capacity) if op == "add" else (amount <= stock)
                    try:
                        getattr(p, op)(amount)
                        assert allowed, (capacity, stock, op, amount)
                    except Refused:
                        assert not allowed, (capacity, stock, op, amount)
                        assert p.stock == stock
                    check(p); cases += 1
    print(f"pantry_counter reference tests: {cases} cases, all passed")

if __name__ == "__main__":
    main()
