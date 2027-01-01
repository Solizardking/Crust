#!/usr/bin/env python3
"""Turns the raw blocks of a stopped local Agave 4.5.2 node into evidence files.

    agave-ledger-tool blockstore -l LEDGER shred-meta --starting-slot 0 | python3 capture.py OUT_FOLDER

It reads the printed shreds and nothing else: no key file, no network, no running node. Every hash is made here
again from the shred bytes. What the block itself says about its parent and about final blocks is copied from its
header and footer, and is checked later by `receipt2.py`.

    blocks.jsonl        per block: the roots of its pieces (FEC sets), and its parent
    certificates.jsonl  the finalization certificates, in the form that ../afterglow/receipt.py reads
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Iterator

LEAF, NODE = b"\0SOLANA_MERKLE_SHREDS_LEAF", b"\1SOLANA_MERKLE_SHREDS_NODE"
SIZE, HEADERS, LEVELS = 1203, 88, 6            # a data shred, its headers, and the levels above 32 + 32 shreds


def sha(*parts: bytes) -> bytes:
    return hashlib.sha256(b"".join(parts)).digest()


def join(a: bytes, b: bytes) -> bytes:
    return sha(NODE, a[:20], b[:20])


def unescape(text: str) -> bytes:
    """Rust's way to print bytes. Python reads a zero before a digit as an octal number, so it is done here."""
    plain = {"0": "\0", "n": "\n", "r": "\r", "t": "\t"}
    return re.sub(r"\\(x..|.)", lambda m: chr(int(m[1][1:], 16)) if m[1][0] == "x" else plain.get(m[1], m[1]), text).encode("latin-1")


def shreds(text: Iterator[str]) -> Iterator[tuple[int, int, int, bool, bool, bytes]]:
    """Slot, index, FEC set, last flags and payload of every printed data shred."""
    resigned = False
    for line in text:
        line = line.strip()
        if line.startswith("resigned:"):
            resigned = line == "resigned: true,"
        elif line.startswith('bytes: b"'):
            raw = unescape(line.removeprefix('bytes: b"').removesuffix(",").removesuffix('"'))
            if len(raw) != SIZE:
                raise SystemExit(f"a shred of {len(raw)} bytes")
            yield (int.from_bytes(raw[65:73], "little"), int.from_bytes(raw[73:77], "little"), int.from_bytes(raw[79:83], "little"),
                   bool(raw[85] & 0x40), resigned, raw)


def piece_root(raw: bytes, place: int, resigned: bool) -> bytes:
    """The root that this one shred proves for its FEC set."""
    end = SIZE - 64 * resigned
    at = end - 20 * LEVELS
    node = sha(LEAF, raw[64:at])
    for i in range(LEVELS):
        other = raw[at + 20 * i:at + 20 * i + 20]
        node = join(node, other) if place % 2 == 0 else join(other, node)
        place //= 2
    if place:
        raise SystemExit("a shred outside its FEC set")
    return node


def markers(raw: bytes) -> Iterator[tuple[int, bytes]]:
    """The marker at the start of a data set, if it is one (`entry/src/block_component.rs`)."""
    if raw[:10] == bytes(8) + b"\1\0":
        size = int.from_bytes(raw[11:13], "little")
        yield raw[10], raw[13:13 + size]


def aggregate(raw: bytes) -> tuple[dict[str, str], bytes]:
    size = int.from_bytes(raw[96:98], "little")
    return {"bitmap": raw[98:98 + size].hex(), "signature": raw[:96].hex()}, raw[98 + size:]


def final(footer: bytes) -> dict | None:
    """The finalization certificate of a footer, if it has one."""
    at = 1 + 32 + 8                                     # version, bank hash, time
    at += 1 + footer[at]                                # user agent
    if footer[0] != 1 or footer[at] != 1:
        return None
    raw = footer[at + 1:]
    first, rest = aggregate(raw[40:])
    second = aggregate(rest[1:])[0] if rest[0] else None
    return {"block_id": raw[8:40].hex(), "final": first, "notar": second, "slot": int.from_bytes(raw[:8], "little")}


def block(slot: int, found: dict[int, tuple[int, bool, bool, bytes]]) -> tuple[dict, list[dict]] | None:
    last = max(found)
    if not found[last][1] or sorted(found) != list(range(last + 1)) or (last + 1) % 32:
        return None                                     # the node stopped inside this block
    roots: list[bytes] = []
    for at in range(0, last + 1, 32):
        seen = {piece_root(found[i][3], i - at, found[i][2]) for i in range(at, at + 32)}
        if len(seen) != 1 or any(found[i][0] != at for i in range(at, at + 32)):
            raise SystemExit(f"slot {slot}: the shreds of a FEC set disagree")
        roots += seen
    parent, certificates, start = None, [], True
    data = b""
    for i in range(last + 1):
        raw = found[i][3]
        data += raw[HEADERS:int.from_bytes(raw[86:88], "little")]
        if raw[85] & 0x40:                              # a data set is complete
            for kind, body in markers(data):
                if kind == 1 and start:
                    parent = int.from_bytes(body[1:9], "little"), body[9:41]
                elif kind == 2:
                    parent = int.from_bytes(body[1:9], "little"), body[9:41]
                elif kind == 0 and (c := final(body)):
                    certificates.append(c)
            data, start = b"", False
    if parent is None:
        return None
    return {"slot": slot, "parent_slot": parent[0], "parent_block_id": parent[1].hex(), "pieces": [r.hex() for r in roots]}, certificates


def main() -> None:
    out = Path(sys.argv[1])
    blocks: dict[int, dict[int, tuple[int, bool, bool, bytes]]] = {}
    for slot, index, fec, complete, resigned, raw in shreds(sys.stdin):
        blocks.setdefault(slot, {})[index] = fec, raw[85] & 0xC0 == 0xC0, resigned, raw
    made, certificates, left = [], {}, []
    for slot in sorted(blocks):
        if (got := block(slot, blocks[slot])) is None:
            left.append(slot)
            continue
        made.append(got[0])
        for c in got[1]:
            if certificates.setdefault(c["slot"], c) != c:
                raise SystemExit(f"two certificates for slot {c['slot']}")
    line = lambda v: json.dumps(v, sort_keys=True, separators=(",", ":")) + "\n"  # noqa: E731
    (out / "blocks.jsonl").write_text("".join(map(line, made)))
    (out / "certificates.jsonl").write_text("".join(line(certificates[s]) for s in sorted(certificates)))
    print(f"{len(made)} blocks, {len(certificates)} certificates, left out: {left}")


if __name__ == "__main__":
    main()
