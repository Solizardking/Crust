"""Persistent synthetic AMM ledger. Local LiteSVM only, no transaction signing."""
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys

from solders.account import Account
from solders.instruction import AccountMeta, Instruction

from native.agave_suite import ROOT, build, pack
from native.cv06 import digest, execute, key, machine, require
from native.cv07 import lean, encode, ref

BLOCKS, WIDTH, POOLS = 1000, 100, 16
PIN = "c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c"
KEYS = [key(f"cv08/pool/{j}") for j in range(POOLS)]
ZERO = bytes(32)


def initial():
    return [pack(ref.POOL_HEADER, 50000000 + j*10000, 75000000 - j*10000)
            for j in range(POOLS)]


def root(states):
    require(len(states) == POOLS, "account count")
    return digest(b"cv08-v1" + bytes.fromhex(PIN) +
                  b"".join(bytes(k)+s for k, s in zip(KEYS, states, strict=True)))


def schedule(i):
    return (i*7 + i//WIDTH) % POOLS


def transition(i, old):
    _, x, y = state = struct.unpack("<3Q", old)
    side = (i//POOLS + i//WIDTH) % 2
    tag = ref.SWAP_X_FOR_Y if side == 0 else ref.SWAP_Y_FOR_X
    amount = (1 + (i*7919 + i//WIDTH) % 100)*1000
    minimum = ref.quote_only(state, tag, amount) + int((i + i//WIDTH) % 5 == 0)
    try:
        after = pack(*ref.process(state, (tag, amount, minimum)))
        code = 0
    except ref.Reject as err:
        require(err.code == 6000, (i, err.code))
        after, code = old, err.code
    row = (i, x, y, side, amount, minimum)
    return row, pack(tag, amount, minimum), code, after


def record(row, code, after):
    return encode(row) + pack(schedule(row[0]), code) + after


def chain(prev, height, events, states, errors):
    return bytes.fromhex(digest(prev + pack(height, errors) + bytes.fromhex(digest(events)) +
                                bytes.fromhex(root(states))))


def open_db(path):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA cache_size=8")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts(k INTEGER PRIMARY KEY, data BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS blocks(h INTEGER PRIMARY KEY, events BLOB NOT NULL,
            state TEXT NOT NULL, commitment BLOB NOT NULL, errors INTEGER NOT NULL);
    """)
    if not db.execute("SELECT count(*) FROM accounts").fetchone()[0]:
        require(not db.execute("SELECT count(*) FROM blocks").fetchone()[0], "lost accounts")
        with db:
            db.executemany("INSERT INTO accounts VALUES (?,?)", enumerate(initial()))
    return db


def restore(db):
    pairs = db.execute("SELECT k,data FROM accounts ORDER BY k").fetchall()
    require([k for k,_ in pairs] == list(range(POOLS)), "account keys")
    states = [s for _,s in pairs]
    prior, height, errors = ZERO, 0, 0
    state = root(initial())
    for h, events, state, saved, count in db.execute("SELECT * FROM blocks ORDER BY h"):
        require(h == height+1, "block order")
        prior = bytes.fromhex(digest(prior + pack(h, count) + bytes.fromhex(digest(events)) +
                                     bytes.fromhex(state)))
        require(prior == saved, "block commitment mismatch")
        height, errors = h, errors+count
    require(root(states) == state, "checkpoint state mismatch")
    return height, prior, states, errors


def worker(path, blocks, crash_at=None):
    pid, image = build()[0]["amm"]
    require(digest(image) == PIN, "ELF drift")
    db = open_db(path)
    height, prior, states, errors = restore(db)
    start = height
    require(start <= blocks, "unexpected checkpoint")
    vm = machine()
    vm.add_program(pid, image)
    for k, data in zip(KEYS, states, strict=True):
        vm.set_account(k, Account(10000000, data, pid))
    for h in range(start+1, blocks+1):
        events = bytearray()
        rejected = 0
        with db:
            for i in range((h-1)*WIDTH, h*WIDTH):
                j = schedule(i)
                row, args, code, after = transition(i, states[j])
                ix = Instruction(pid, args, [AccountMeta(KEYS[j], False, True)])
                execute(vm, ix, code or None, {KEYS[j]: Account(10000000, after, pid)})
                states[j] = vm.get_account(KEYS[j]).data
                db.execute("UPDATE accounts SET data=? WHERE k=?", (states[j], j))
                rejected += int(bool(code))
                events.extend(record(row, code, states[j]))
                if i+1 == crash_at:
                    os._exit(73)  # deliberately leave an uncommitted SQLite transaction
            prior = chain(prior, h, events, states, rejected)
            db.execute("INSERT INTO blocks VALUES (?,?,?,?,?)",
                       (h, events, root(states), prior, rejected))
            errors += rejected
    require(restore(db) == (blocks, prior, states, errors), "readback drift")
    db.close()
    return dict(start=start, blocks=blocks, rejected=errors, state=root(states), chain=prior.hex())


def lean_check(path):
    states = initial()
    rows = []
    for i in range(BLOCKS*WIDTH):
        j = schedule(i)
        row, _, _, states[j] = transition(i, states[j])
        rows.append(row)
    outputs = lean(rows)
    states, prior, events = initial(), ZERO, bytearray()
    db = sqlite3.connect(path)
    rejected = 0
    for row, (idx, quote, code, x, y) in zip(rows, outputs, strict=True):
        i = row[0]
        j = schedule(i)
        require(idx == i and pack(ref.POOL_HEADER, *row[1:3]) == states[j], "Lean prestate")
        require(code == (6000 if quote < row[-1] else 0), "Lean status")
        rejected += int(bool(code))
        states[j] = pack(ref.POOL_HEADER, x, y)
        events.extend(record(row, code, states[j]))
        if (i+1) % WIDTH == 0:
            h = (i+1)//WIDTH
            prior = chain(prior, h, events, states, rejected)
            saved = db.execute("SELECT events,commitment FROM blocks WHERE h=?", (h,)).fetchone()
            require(saved == (bytes(events), prior), f"Lean divergence at block {h}")
            events.clear()
            rejected = 0
    db.close()
    return prior.hex()


def replay(folder):
    def launch(path, crash=False):
        args = [sys.executable, "-m", "native.cv08", "--worker", str(path)]
        if crash:
            args.append("crash")
        proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        require(proc.returncode == (73 if crash else 0), proc.stderr or "worker status")
        return None if crash else json.loads(proc.stdout)

    full, recovered = folder/"full.db", folder/"recovered.db"
    require(not full.exists() and not recovered.exists(), "use fresh evidence directory")
    original = launch(full)
    launch(recovered, True)
    restart = launch(recovered)
    require(original.pop("start") == 0 and restart.pop("start") == 500, "restart height")
    require(original == restart, "restart mismatch")
    checked = lean_check(full)
    require(checked == original["chain"], "Lean commitment")
    return dict(schema="crust/cv08-ledger/v1", elf_sha256=PIN, pools=POOLS,
                rows_per_block=WIDTH, transactions=BLOCKS*WIDTH, crash_after=50050,
                recovered_height=500, lean_blocks_matched=BLOCKS, **original)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        print(json.dumps(worker(sys.argv[2], BLOCKS, 50050 if len(sys.argv) > 3 else None)))
    else:
        folder = Path(sys.argv[1]).resolve()
        folder.mkdir(exist_ok=True)
        print(json.dumps(replay(folder), indent=2, sort_keys=True))
