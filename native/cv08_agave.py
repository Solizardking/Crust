"""Unsigned Agave samples seeded from verified CV-08 SQLite block records."""
import base64
import json
import sqlite3

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.transaction import Transaction

from native.cv08 import ROOT, PIN, digest, key, pack, ref, require, restore, schedule, transition


def samples(path):
    pin = json.loads((ROOT/"research/cv08/reference.json").read_text())
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        height, commitment, _, _ = restore(db)
        require(height == 1000 and commitment.hex() == pin["chain"], "wrong CV-08 database")
        selected = []
        for n in range(100):
            h = 10*n + 1
            data, = db.execute("SELECT events FROM blocks WHERE h=?", (h,)).fetchone()
            # Select n-th row. Binary account data may contain LF bytes.
            for _ in range(n+1):
                line, rest = data.split(b"\n", 1)
                event, data = rest[:40], rest[40:]
            i, x, y, *_ = map(int, line.split())
            old = pack(ref.POOL_HEADER, x, y)
            row, args, code, after = transition(i, old)
            require(i == (h-1)*100+n and tuple(map(int, line.split())) == row
                    and event == pack(schedule(i), code)+after, "sample drift")
            selected.append((i, key(f"cv08-sample/{i}"), old, args, code, after))
        return selected
    finally:
        db.close()


def compare(port, payer, suite, slot, log, selected):
    from native.agave_replay import ready_blockhash, simulate
    pid, image = suite[0]["amm"]
    require(digest(image) == PIN, "wrong AMM ELF")
    results = []
    for i, addr, _, args, code, after in selected:
        bank, bh = ready_blockhash(port, slot)
        ix = Instruction(pid, args, [AccountMeta(addr, False, True)])
        msg = Message.new_with_blockhash([ix], payer, Hash.from_string(bh))
        tx = base64.b64encode(bytes(Transaction.new_unsigned(msg))).decode()
        err = {"InstructionError": [0, {"Custom": code}]} if code else None
        result = simulate(port, tx, bank, i, err, log, None if code else [str(addr)])
        if not code:
            acc, = result["accounts"]
            require(acc["owner"] == str(pid) and acc["lamports"] == 10000000 and
                    base64.b64decode(acc["data"][0], validate=True) == after, i)
        results.append((i, code, result["unitsConsumed"]))
    return dict(samples=len(results), errors_only=sum(bool(r[1]) for r in results),
                peak_cu=max(r[2] for r in results), rows=results)
