"""Transactions on accounts below the rent minimum, where Agave 4.5.2 and M1 have different rules."""
from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import A, B, NEW, PAYER, PROGRAM, START, create, transfer

LOW, LOW_DATA = Account(50_000), Account(50_000, b"abcd", PROGRAM)
CASES = {
    "a low wallet receives": (LOW, [transfer(A, NEW, 1)]),
    "a low wallet receives nothing": (LOW, [transfer(A, NEW, 0)]),
    "a low wallet sends": (LOW, [transfer(NEW, B, 1)]),
    "a low wallet sends all": (LOW, [transfer(NEW, B, 50_000)]),
    "a low wallet sends and gets it back": (LOW, [transfer(NEW, B, 9), transfer(B, NEW, 9)]),
    "a low wallet reaches the minimum": (LOW, [transfer(A, NEW, 128 * 6960 - 50_000)]),
    "a low data account receives": (LOW_DATA, [transfer(A, NEW, 1)]),
    "a low wallet becomes a low data account": (LOW, [transfer(NEW, B, 50_000), create(A, NEW, 60_000, 4)]),
    "a low wallet becomes a low empty account": (LOW, [transfer(NEW, B, 50_000), create(A, NEW, 60_000, 0)]),
}
PAYERS = {      # the payer's balance, and what it receives after paying a fee of 10,000
    "a payer with exactly the fee receives a little": (10_000, 3_000),
    "a payer with exactly the fee receives more": (10_000, 12_000),
    "a low payer receives": (15_000, 7_000),
    "a payer left at the rent minimum receives": (10_000 + 128 * 6960, 1),
}


def rent_scenarios():
    for title, (account, instructions) in CASES.items():
        yield title, {**START, NEW: account}, Transaction(PAYER, tuple(instructions))
    for title, (balance, amount) in PAYERS.items():
        yield title, {**START, PAYER: Account(balance)}, Transaction(PAYER, (transfer(A, PAYER, amount),))
