"""One fixed ledger: all cases of M1 to M3, their two mixed series, and cases for blockhashes and repeats."""
import hashlib
import random

from research.cv14.m1.bank import Account, Transaction
from research.cv14.m1.replay import SOL, name, sequence as transfers, scenarios as basic, touched, transfer
from research.cv14.m2.agave import apart
from research.cv14.m2.cases import rent_scenarios
from research.cv14.m3.cases import random_programs, random_runs, scenarios as programs, sequence as moves, stock

BLOCKS = 340
LEADER, VOTE, STAKE, MINT = (name(f"m4 {n}") for n in ("leader", "vote", "stake", "mint"))
LEADER_LAMPORTS = 2 * SOL


def blockhash(n):
    """The hash of block ``n``. Ours are made up; a real one comes from proof of history."""
    return hashlib.sha256(f"crust cv14 m4 block {n}".encode()).digest()


def build():
    """Genesis accounts, programs, and for each block a list of (title, transaction, blockhash)."""
    rng = random.Random("crust cv14 m4")
    app, elf = stock()
    genesis, blocks = {LEADER: Account(LEADER_LAMPORTS)}, [[] for _ in range(BLOCKS + 1)]     # block 0 is the genesis

    def put(n, title, tx, of=None):
        blocks[n].append((title, tx, blockhash(n - 1 if of is None else of)))
    for i, (title, accounts, tx) in enumerate((*basic(), *rent_scenarios(), *programs(app), *random_runs())):
        _, own, moved = apart(title, accounts, tx)
        genesis.update(own)
        put(1 + i % 100, title, moved)
    # The two series run at the same time and share the leader only. Most transactions use an old blockhash.
    for label, (accounts, steps) in (("m1 step", transfers()), ("m3 step", moves(app))):
        genesis.update(accounts)
        for i, tx in enumerate(steps):
            n = 1 + i * (BLOCKS - 20) // len(steps)
            put(n, f"{label} {i + 1}", tx, max(0, n - 1 - rng.choice((0, 0, 1, 7, 60, 149, 150))))

    x, y, z = (name(f"m4 {n}") for n in "xyz")
    genesis.update({x: Account(9 * SOL), y: Account(SOL), z: Account(SOL)})

    def pay(lamports, payer=x, source=x, target=y):
        return Transaction(payer, (transfer(source, target, lamports),))
    new = name("m4 new")
    put(5, "first time", pay(1))
    put(5, "again in the same block", pay(1))
    put(6, "again in the next block", pay(1), 4)
    put(6, "the same transfer with a new blockhash", pay(1))
    put(154, "again after 149 blocks", pay(1), 4)
    put(155, "again at the oldest blockhash", pay(1), 4)
    put(156, "again after the blockhash expired", pay(1), 4)
    put(155, "the oldest blockhash", pay(2), 4)
    put(156, "one block too old", pay(3), 4)
    put(10, "an unknown blockhash", pay(4), BLOCKS + 1)
    put(10, "the blockhash of this block", pay(5), 10)
    put(11, "the same transaction one block later", pay(5), 10)
    put(20, "a transfer that fails", pay(5 * SOL, source=y, payer=x, target=z))
    put(20, "a failed transaction again", pay(5 * SOL, source=y, payer=x, target=z))
    put(21, "the payer does not exist", pay(1, payer=new, source=x))
    put(21, "the payer gets lamports", pay(SOL, target=new))
    put(21, "an unpayable transaction again", pay(1, payer=new, source=x))
    put(22, "with a new blockhash and a payer that can pay", pay(1, payer=new, source=x))
    put(30, "to the leader", pay(7, target=LEADER))
    put(31, "the leader pays", pay(SOL, payer=LEADER, source=LEADER))
    put(32, "the leader sends too much", pay(5 * SOL, payer=LEADER, source=LEADER))
    # Blocks from BLOCKS - 20 on are empty except for these.
    put(BLOCKS, "in the last block", pay(6))
    return genesis, {app.program_id: elf, **random_programs()}, blocks


def accounts_of(blocks):
    return sorted({LEADER}.union(*(touched(tx) for block in blocks for _, tx, _ in block)))
