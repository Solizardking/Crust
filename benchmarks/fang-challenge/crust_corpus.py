"""Reads the recorded state and the blocks of a Fang window, and checks what the blocks say about themselves.

The layout follows ``research/one-hour/data/FORMAT.md`` of the pinned upstream commit; no code is copied from it. The
blocks are untrusted here: every signature, the chain of entry hashes, and the order of the parts are checked, and
anything unknown stops the replay.
"""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct

from solders.pubkey import Pubkey
from solders.signature import Signature
import zstandard

from research.cv17 import message

ROW, ACCOUNT = 384, 104
SKIPPED = 1


class Refused(Exception):
    """This block is not valid, or not one that this replay can judge."""


@dataclass(frozen=True)
class Row:
    """What ``slots.idx`` says about a slot. Only the place of the block and the leader are used; the rest is compared."""
    slot: int
    parent: int
    flags: int
    place: int
    length: int
    transactions: int
    entries: int
    signatures: int
    units: int
    identity: bytes
    vote: bytes
    bank_hash: bytes
    blockhash: bytes
    unpacked: int


@dataclass(frozen=True)
class Entry:
    hash: bytes
    signatures: tuple
    transactions: tuple                 #: (bytes, message bytes) of each


@dataclass(frozen=True)
class Block:
    row: Row
    header: bytes
    entries: tuple
    footer: bytes
    tick: bytes


def sha(*parts):
    return hashlib.sha256(b"".join(parts)).digest()


def rows(folder):
    raw = (Path(folder) / "slots.idx").read_bytes()
    found = []
    for at in range(0, len(raw), ROW):
        r = raw[at:at + ROW]
        slot, parent, flags, _, place, length = struct.unpack_from("<QQIIQQ", r)
        transactions, entries, _, signatures, units = struct.unpack_from("<IIIIQ", r, 48)
        found.append(Row(slot, parent, flags, place, length, transactions, entries, signatures, units,
                         r[96:128], r[128:160], r[224:256], r[256:288], struct.unpack_from("<Q", r, 296)[0]))
    return found[0], [r for r in found[1:] if not r.flags & SKIPPED]


def accounts(folder):
    """(address, owner, lamports, data, executable) of every account that exists before the first block."""
    folder = Path(folder)
    index, data = (folder / "accounts.idx").read_bytes(), (folder / "accounts.bin").read_bytes()
    for at in range(0, len(index), ACCOUNT):
        r = index[at:at + ACCOUNT]
        lamports, _, place, size = struct.unpack_from("<QQQI", r, 64)
        if r[93]:
            yield r[:32], r[32:64], lamports, data[place:place + size], bool(r[92])


def parts(block):
    count = struct.unpack_from("<I", block)[0]
    if not 3 <= count <= 1 << 16:
        raise Refused("a block with another number of parts")
    lengths, at, found = struct.unpack_from(f"<{count}I", block, 4), 4 + 4 * count + 7 & ~7, []
    for length in lengths:
        found.append(block[at:at + length])
        at += length
    if at != len(block):
        raise Refused("bytes after the last part")
    return found


def _short(raw, at):
    value = 0
    for shift in (0, 7, 14):
        b = raw[at]
        at += 1
        value |= (b & 127) << shift
        if not b & 128:
            return value, at
    raise Refused("a wrong length")


def transaction_end(raw, at):
    """Where a legacy transaction ends. ``message.parse`` then reads and checks exactly these bytes."""
    count, at = _short(raw, at)
    start = at = at + 64 * count
    if raw[at] & 128:
        raise Refused("a transaction that is not a legacy one")
    keys, at = _short(raw, at + 3)
    count, at = _short(raw, at + 32 * keys + 32)
    for _ in range(count):
        for skip in (1, 0):
            size, at = _short(raw, at + skip)
            at += size
    return start, at


def batch(raw):
    """The entries of one part."""
    count, at, found = struct.unpack_from("<Q", raw)[0], 8, []
    for _ in range(count):
        hashes, value, size = struct.unpack_from("<Q32sQ", raw, at)
        if hashes != 1:
            raise Refused("an entry with another number of hashes")
        at += 48
        signatures, transactions = [], []
        for _ in range(size):
            start, end = transaction_end(raw, at)
            signatures += [raw[n:n + 64] for n in range(start - 64 * _short(raw, at)[0], start, 64)]
            transactions.append((raw[at:end], raw[start:end]))
            at = end
        found.append(Entry(value, tuple(signatures), tuple(transactions)))
    if at != len(raw):
        raise Refused("bytes after the last entry")
    return found


class Window:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.parent, self.rows = rows(folder)
        words = self.folder / "blocks.dict"
        self._dictionary = zstandard.ZstdCompressionDict(words.read_bytes()) if words.exists() else None

    def raw(self, row):
        """The unpacked bytes of a block."""
        with (self.folder / "blocks.bin").open("rb") as f:
            f.seek(row.place)
            packed = f.read(row.length)
        unpacked = zstandard.ZstdDecompressor(dict_data=self._dictionary).decompress(packed, max_output_size=row.unpacked)
        if len(unpacked) != row.unpacked:
            raise Refused("a block of another length")
        return unpacked

    def block(self, row):
        return read(row, self.raw(row))


def read(row, raw):
    try:
        header, *middle, footer, tick = parts(raw)
        if header[:8] != bytes(8) or footer[:8] != bytes(8):
            raise Refused("a block without a header or a footer")
        entries = tuple(e for part in middle for e in batch(part))
        last = batch(tick)
    except (IndexError, struct.error):
        raise Refused("a block that ends too early") from None
    if len(last) != 1 or last[0].transactions or not all(e.transactions for e in entries):
        raise Refused("ticks at another place")
    return Block(row, header, entries, footer, last[0].hash)


def tree(signatures):
    """The hash over the signatures of an entry. The last one of a row without a partner stands twice."""
    level = [sha(b"\0", s) for s in signatures]
    while len(level) > 1:
        level = [sha(b"\1", level[n], level[min(n + 1, len(level) - 1)]) for n in range(0, len(level), 2)]
    return level[0]


def check_chain(block, before):
    """Every entry hangs on the one before it. Returns the hash of the tick, the blockhash of this block."""
    for n, entry in enumerate(block.entries):
        before = sha(before, tree(entry.signatures))
        if before != entry.hash:
            raise Refused(f"the hash of entry {n}")
    if sha(before) != block.tick:
        raise Refused("the hash of the tick")
    return block.tick


def check_signatures(raw, body):
    """The transaction as Crust reads it, once every signature in it is good. Returns how many there were."""
    try:
        tx = message.parse(raw)
    except message.Unreadable as error:
        raise Refused(f"a transaction that cannot be read: {error}") from None
    if tx.version != "legacy" or tx.tables:
        raise Refused("a transaction that is not a legacy one")
    for n in range(tx.signers):
        at = 1 + 64 * n                                     # parse has compared the number of signatures with the message
        if not Signature.from_bytes(raw[at:at + 64]).verify(Pubkey.from_string(tx.keys[n]), body):
            raise Refused("a wrong signature")
    return tx
