"""Changes the first swaps of a Fang window in thousands of ways and writes down what the Python engine of M1-CRUST.md makes of each.

    python3 benchmarks/fang-challenge/crust_changes.py CORPUS OUT.json
    FANG_CORPUS=CORPUS FANG_CHANGES=OUT.json cargo test --release -- --ignored      # in fast/

Signatures are left out on purpose: they would refuse every change before the programs run. The test in ``fast/src/bank.rs`` then sees
that the compiled engine never accepts what this one refuses, and comes to the same units and accounts when both accept.
"""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import random
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]), str(HERE.parents[1] / "sdk/python")]

import crust_corpus as corpus
import crust_engine as engine
import crust_replay
import crust_state as rules
from crust_sdk.app import address, address_bytes
from research.cv17 import message


def changes(raw, body, others, r):
    """The transaction as it is, and with one byte, one address or one amount changed."""
    head = raw[:len(raw) - len(body)]
    yield raw
    for at in range(len(body)):
        for bits in (1, 2, 128):
            yield head + flip(body, at, bits)
    count = body[3]
    for n in range(count):
        for new in others[body[4 + 32 * n:36 + 32 * n]]:
            yield head + body[:4 + 32 * n] + new + body[36 + 32 * n:]
    for _ in range(300):                                            # the amounts at the end of an instruction
        value = r.choice((0, 1, 2**63, 2**64 - 1, r.randrange(2**64), r.randrange(10**6), r.randrange(10**10)))
        for at in {len(body) - 8, body.index(b"\x09\x03") + 2 if b"\x09\x03" in body else len(body) - 8}:
            yield head + body[:at] + struct.pack("<Q", value) + body[at + 8:]


def flip(body, at, bits):
    return body[:at] + bytes([body[at] ^ bits]) + body[at + 1:]


STATE = BANK = None


def start(folder):
    global STATE, BANK
    STATE = crust_replay.load(folder)
    BANK = engine.ReplayBank(STATE, crust_replay.PROGRAMS)


def outcome(raw):
    """Units and the hash of what changed, or None if this is no swap that works."""
    state = STATE.copy()
    try:
        tx = message.parse(raw)
        if tx.version != "legacy" or tx.tables:
            return None
        found = engine.run(BANK, state, tx)
    except (engine.Unsupported, message.Unreadable, ValueError, KeyError):
        return None
    if found.status != "processed" or found.error:
        return None
    total = rules.Lattice()
    for key in tx.keys:
        total.change(key, STATE.get(key), state.get(key))
    return [found.units, hashlib.sha256(total.packed()).hexdigest()]


def main(folder, out):
    window, r = corpus.Window(folder), random.Random(1)
    state = crust_replay.load(folder)
    alike = {}
    for key, a in state.items():
        alike.setdefault((a.owner, len(a.data)), []).append(address_bytes(key))
    shapes, tried = {}, []
    for entry in window.block(window.rows[0]).entries:
        for raw, body in entry.transactions:
            shapes.setdefault(len(raw), (raw, body))
    class Others(dict):
        def __missing__(self, key):
            a = state[address(key)]
            return r.choices(alike[a.owner, len(a.data)], k=20) + r.choices(list(map(address_bytes, r.sample(list(state), 10))))
    for raw, body in shapes.values():
        tried += changes(raw, body, Others(), r)
    with concurrent.futures.ProcessPoolExecutor(4, initializer=start, initargs=(folder,)) as pool:
        found = list(pool.map(outcome, tried, chunksize=50))
    Path(out).write_text(json.dumps([[raw.hex(), want] for raw, want in zip(tried, found)]))
    print(f"{len(tried)} changed swaps of {len(shapes)} shapes, {sum(f is not None for f in found)} of them still work")


if __name__ == "__main__":
    main(*sys.argv[1:])
