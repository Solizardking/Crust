"""Changes one thing in the first block of a Fang window, or in the state before it, and sees that the Crust replay does not accept it.

    python3 benchmarks/fang-challenge/crust_mistakes.py CORPUS SCRATCH

Each mistake is a new corpus in SCRATCH, next to links to the files that stay the same. The replay itself knows nothing of this.
"""
import argparse
import concurrent.futures
import json
from pathlib import Path
import shutil
import struct
import sys

import blake3
import crust_replay
import crust_corpus as corpus
import crust_state as rules
import zstandard


def _pack(parts):
    head = struct.pack(f"<{len(parts) + 1}I", len(parts), *map(len, parts))
    return head + bytes(-len(head) % 8) + b"".join(parts)


def _amount(part):
    """The least that the first swap wants is one less, which its signature does not cover."""
    start, end = corpus.transaction_end(part, 56)
    part = bytearray(part)
    part[end - 8] ^= 1
    return bytes(part)


def _chained(parts, before):
    """Every hash of the block, worked out again. Only the signatures can tell now."""
    found = [parts[0]]
    for part in parts[1:-2]:
        raw, at = bytearray(part), 8
        for entry in corpus.batch(part):
            before = corpus.sha(before, corpus.tree(entry.signatures))
            raw[at + 8:at + 40] = before
            at += 48 + sum(len(tx) for tx, _ in entry.transactions)
        found.append(bytes(raw))
    tick = bytearray(parts[-1])
    tick[16:48] = corpus.sha(before)
    return [*found, parts[-2], bytes(tick)]


def _swapped(part):
    """The first two transactions of the first entry, the other way round."""
    _, one = corpus.transaction_end(part, 56)
    _, two = corpus.transaction_end(part, one)
    return part[:56] + part[one:two] + part[56:one] + part[two:]


def _flip(part, at):
    return part[:at] + bytes([part[at] ^ 1]) + part[at + 1:]


def _bitmap(part):
    """One voter less in the certificate of finalization: its signature is then not that of the voters named."""
    bits = rules.footer(part).final[2][1]
    at = part.index(bits) + 3
    lowest = part[at] & -part[at]
    return part[:at] + bytes([part[at] ^ lowest]) + part[at + 1:]


BLOCK = {
    "a signature with one other bit": lambda p, before: [p[0], _flip(p[1], 60), *p[2:]],
    "a signature with one other bit, and all hashes made to fit": lambda p, before: _chained([p[0], _flip(p[1], 60), *p[2:]], before),
    "another amount, and all hashes made to fit": lambda p, before: _chained([p[0], _amount(p[1]), *p[2:]], before),
    "two swaps in another order": lambda p, before: [p[0], _swapped(p[1]), *p[2:]],
    "the hash of an entry with one other bit": lambda p, before: [p[0], _flip(p[1], 20), *p[2:]],
    "a certificate with one voter less": lambda p, before: [*p[:-2], _bitmap(p[-2]), p[-1]],
    "a time of the block a tenth of a second later": lambda p, before: [*p[:-2], p[-2][:46] + struct.pack(
        "<Q", struct.unpack_from("<Q", p[-2], 46)[0] + 10**8) + p[-2][54:], p[-1]],
    "another bank hash in the footer": lambda p, before: [*p[:-2], _flip(p[-2], 14), p[-1]],
    "the same swaps twice, and all hashes made to fit": lambda p, before: _chained([p[0], p[1], *p[1:]], before),
    "a second footer": lambda p, before: [*p[:-1], *p[-2:]],
    "a block without its last entries": lambda p, before: [*p[:-3], *p[-2:]],
}


def _copy(folder, scratch, without):
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)
    for file in Path(folder).iterdir():
        if file.name not in without:
            (scratch / file.name).symlink_to(file.resolve())


def _refusal(folder):
    """Why one process does not accept the first block, or nothing."""
    try:
        found = crust_replay.replay(folder, 1, 1)["blocks"][0]
    except corpus.Refused as error:
        return str(error)
    finally:
        shutil.rmtree(folder)
    return None if found["bank_hash"] == found["footer_bank_hash"] else "another bank hash"


def _block(folder, scratch, name):
    """A corpus whose first block has the mistake ``name``."""
    window = corpus.Window(folder)
    row = window.rows[0]
    raw = window.raw(row)
    new = _pack(CHANGES[name](corpus.parts(raw), window.parent.blockhash))
    if (new == raw) != (name == NOTHING):
        raise AssertionError(f"{name}: the block is not as it should be")
    _copy(folder, scratch, ("blocks.bin", "slots.idx"))
    packed = zstandard.ZstdCompressor(level=1).compress(new)
    (scratch / "blocks.bin").write_bytes(packed)
    index = bytearray((window.folder / "slots.idx").read_bytes())
    struct.pack_into("<QQ", index, corpus.ROW + 24, 0, len(packed))
    struct.pack_into("<Q", index, corpus.ROW + 296, len(new))
    (scratch / "slots.idx").write_bytes(index)


def _account(folder, scratch, name):
    """A corpus in which the first trader, or the first leader, starts with one lamport more."""
    window = corpus.Window(folder)
    row = window.rows[0]
    key = row.identity if "leader" in name else window.block(row).entries[0].transactions[0][1][4:36]
    data = (window.folder / "accounts.idx").read_bytes()
    at = next(n for n in range(0, len(data), corpus.ACCOUNT) if data[n:n + 32] == key) + 64
    _copy(folder, scratch, ("accounts.idx",))
    (scratch / "accounts.idx").write_bytes(data[:at] + struct.pack("<Q", struct.unpack_from("<Q", data, at)[0] + 1) + data[at + 8:])


def _earlier(folder, scratch):
    """A corpus in which the first swap was already in the last block before the window."""
    window = corpus.Window(folder)
    message = window.block(window.rows[0]).entries[0].transactions[0][1]
    at = 4 + 32 * message[3]                                                            # fewer than 128 accounts
    raw, last = (window.folder / "parent/status_cache").read_bytes(), window.parent.slot
    if len(raw) != 8 + 300 * 17:
        raise AssertionError("the list of earlier transactions is not empty")
    place = raw.index(struct.pack("<Q?Q", last, True, 0)) + 9
    held = struct.pack("<Q32sQQ20sI", 1, message[at:at + 32], 0, 1, blake3.blake3(b"solana-tx-message-v1" + message).digest()[:20], 0)
    _copy(folder, scratch, ("parent",))
    _copy(window.folder / "parent", scratch / "parent", ("status_cache",))
    (scratch / "parent/status_cache").write_bytes(raw[:place] + held + raw[place + 8:])


def _smaller(folder, scratch):
    """A corpus without the feature that raises the limits of a block, so that the first block costs too much."""
    key = rules.address_bytes("P1BCUMpAC7V2GRBRiJCNUgpMyWZhoqt3LKo712ePqsz")
    data = (Path(folder) / "accounts.idx").read_bytes()
    row = next(n for n in range(0, len(data), corpus.ACCOUNT) if data[n:n + 32] == key)
    held = bytearray((Path(folder) / "accounts.bin").read_bytes())
    place = struct.unpack_from("<Q", data, row + 80)[0]
    if held[place] != 1:
        raise AssertionError("the feature is not active")
    held[place] = 0
    _copy(folder, scratch, ("accounts.bin",))
    (scratch / "accounts.bin").write_bytes(held)


NOTHING = "nothing changed"
CHANGES = {NOTHING: lambda p, before: p, **BLOCK}
# Only the compiled replay knows the rules that these two break
LATER = {"a swap that was in a block before the window": _earlier, "a block that costs more than a block may": _smaller}
ACCOUNTS = ("a trader with one lamport more", "a leader with one lamport more")


def one(folder, scratch, name):
    if name in LATER:
        LATER[name](folder, scratch)
    else:
        (_block if name in CHANGES else _account)(folder, scratch, name)
    return _refusal(scratch)


def run(folder, scratch, jobs=4, more=()):
    names = [*CHANGES, *ACCOUNTS, *more]
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:                       # each replay has a process of its own
        found = pool.map(lambda n: one(folder, scratch / f"mistake-{n}", names[n]), range(len(names)))
        return dict(zip(names, found))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("corpus", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    found = run(args.corpus, args.scratch)
    for name, why in found.items():
        print(f"{name}: {why or 'accepted'}")
    if args.out:
        args.out.write_text(json.dumps(found, indent=1) + "\n")
    sys.exit(any((why is None) != (name == NOTHING) for name, why in found.items()))
