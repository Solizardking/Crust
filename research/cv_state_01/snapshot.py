"""Reads one full Agave 4.5.2 snapshot archive (version 1.2.0), and refuses it unless everything in it fits together.

The rules come from the published Agave 4.5.2 source, and this file copies no code from it. Nothing here runs Agave.

What the checks show: this file is complete, and belongs to the bank hash that it names. They do NOT show that a cluster agreed on that
bank hash. That needs votes from known stake, and this pilot does not have or check them. See ``Snapshot.checks``.
"""
from dataclasses import dataclass
import hashlib
import io
import re
import struct
import tarfile

from blake3 import blake3
import zstandard

from crust_sdk.app import address, address_bytes

VERSION = "1.2.0"
LARGEST, PIECES = 64 << 20, 1000            # bytes after unpacking, and files. Local fixtures are about 2 MB.
WORDS = struct.Struct("<1024H")
NOTHING = bytes(32)


class Refused(ValueError):
    """Not a snapshot that this reader accepts. Nothing of it is used."""


@dataclass(frozen=True)
class Row:
    lamports: int
    data: bytes
    owner: str
    executable: bool
    rent_epoch: int


@dataclass(frozen=True)
class Snapshot:
    slot: int
    accounts: dict[str, Row]            #: every account with lamports
    context: dict                       #: what the bank itself remembers, apart from its accounts
    hashes: tuple[tuple[int, str, int], ...]        #: (place, blockhash, lamports for each signature), oldest first
    bank_hash: str
    accounts_hash: str                  #: the hash of all accounts. It is also in the file name
    checks: tuple[str, ...]


def lattice(accounts):
    """The sum that Agave keeps over all accounts: one BLAKE3 output of 2,048 bytes for each, added as 1,024 words."""
    total = [0] * 1024
    for key, row in accounts:
        if row.lamports:
            raw = struct.pack("<Q", row.lamports) + row.data + bytes([row.executable]) + address_bytes(row.owner) + key
            total = [a + b & 65535 for a, b in zip(total, WORDS.unpack(blake3(raw).digest(2048)), strict=True)]
    return WORDS.pack(*total)


class _Reader:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def __call__(self, form):
        form = "<" + form
        if self.at + struct.calcsize(form) > len(self.raw):
            raise Refused("the bank file ends too early")
        out = struct.unpack_from(form, self.raw, self.at)
        self.at += struct.calcsize(form)
        return out if len(out) > 1 else out[0]

    def flag(self):
        value = self("B")
        if value > 1:
            raise Refused("a flag that is not 0 or 1")
        return value

    def many(self, form):
        count = self("Q")
        if count > len(self.raw):
            raise Refused("a list that is too long")
        return [self(form) for _ in range(count)]


def _files(raw):
    """The files of the archive, in memory. Nothing is written to disk, so names in the archive cannot reach it."""
    out, total = {}, 0
    try:
        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw), read_across_frames=True) as plain, tarfile.open(fileobj=plain, mode="r|") as tar:
            for part in tar:
                if part.isdir():
                    continue
                total += part.size
                if not part.isreg() or part.name in out or len(out) >= PIECES or total > LARGEST:
                    raise Refused(f"an unexpected part of the archive: {part.name[:80]!r}")
                out[part.name] = tar.extractfile(part).read()
    except (zstandard.ZstdError, tarfile.TarError, EOFError) as why:
        raise Refused(f"not a complete archive: {why}") from why
    return out


def _bank(raw):
    """The first fields of the bank, and the three at its end. What lies between them is not read."""
    r, bank = _Reader(raw), {}
    last_place = r("Q")
    last = r("32s") if r.flag() else NOTHING
    queue = sorted((place, h, fee) for h, fee, place, _ in r.many("32sQQQ"))
    bank["blockhash_max_age"] = r("Q")
    r.many("QQ")                                                                    # old parents, not used any more
    bank["bank_hash"], bank["parent_bank_hash"], bank["parent_slot"] = r("32s"), r("32s"), r("Q")
    bank["hard_forks"] = r.many("QQ")
    for name in ("transaction_count", "tick_height", "signature_count", "capitalization", "max_tick_height"):
        bank[name] = r("Q")
    bank["hashes_per_tick"] = r("Q") if r.flag() else None
    bank["ticks_per_slot"] = r("Q")
    low, high = r("QQ")
    bank["ns_per_slot"] = low | high << 64
    bank["genesis_creation_time"], bank["slots_per_year"] = r("q"), r("d")
    for name in ("accounts_data_len", "slot", "epoch", "block_height"):
        bank[name] = r("Q")
    bank["leader"] = r("32s")
    if not queue or queue[-1][:2] != (last_place, last):
        raise Refused("the newest blockhash is not in the queue")
    # From the end: the block id (a flag and 32 bytes, or only the flag 0), then a flag and the lattice.
    for tail in (33, 1):
        at = len(raw) - tail - 2048
        if at > r.at and raw[-tail] == (tail == 33) and raw[at - 1] == 1:
            yield bank, queue, raw[at:at + 2048]


def _accounts(files, slot):
    """Every stored account. The newest slot wins, and within one file the last entry."""
    stores = {}
    for name in files:
        if name.startswith("accounts/"):
            found = re.fullmatch(r"accounts/(\d{1,20})\.(\d{1,10})", name)
            if not found or int(found[1]) > slot or int(found[1]) in stores:
                raise Refused(f"an unexpected account file: {name[:80]!r}")
            stores[int(found[1])] = files[name]
    out = {}
    for _, raw in sorted(stores.items()):
        at = 0
        while at < len(raw):
            if at + 136 > len(raw):
                raise Refused("an account file ends too early")
            size, key, lamports, rent_epoch, owner, executable = struct.unpack_from("<8xQ32sQQ32sB", raw, at)
            if at + 136 + size > len(raw) or executable > 1:
                raise Refused("an account that does not fit in its file")
            out[key] = Row(lamports, raw[at + 136:at + 136 + size], address(owner), bool(executable), rent_epoch)
            at = at + 136 + size + 7 & ~7
    return out


def read(raw, name):
    """The snapshot in these bytes. ``name`` is its file name, which says the slot and the hash of all accounts."""
    named = re.fullmatch(r"snapshot-(\d{1,20})-([1-9A-HJ-NP-Za-km-z]{32,44})\.tar\.zst", name)
    if not named:
        raise Refused("not the name of a full snapshot")
    slot, files = int(named[1]), _files(raw)
    if files.pop("version", None) != VERSION.encode():
        raise Refused(f"not snapshot version {VERSION}")
    body = files.pop(f"snapshots/{slot}/{slot}", None)
    status = files.pop("snapshots/status_cache", None)
    if body is None or status is None or any(not n.startswith("accounts/") for n in files):
        raise Refused("other files than a full snapshot has")
    stored = _accounts(files, slot)
    total = lattice(stored.items())
    for bank, queue, saved in _bank(body):
        if saved == total:
            break
    else:
        raise Refused("the accounts are not the ones that the bank was hashed with")
    accounts_hash = address(blake3(total).digest())
    if accounts_hash != named[2]:
        raise Refused("the file name has another accounts hash")
    if bank["slot"] != slot:
        raise Refused("the bank is for another slot")
    if bank["hard_forks"]:
        raise Refused("a hard fork, which changes the bank hash in a way that this reader does not know")
    outer = hashlib.sha256(bank["parent_bank_hash"] + struct.pack("<Q", bank["signature_count"]) + queue[-1][1]).digest()
    if hashlib.sha256(outer + total).digest() != bank["bank_hash"]:
        raise Refused("the bank hash does not follow from the bank")
    accounts = {address(key): row for key, row in stored.items() if row.lamports}
    if sum(row.lamports for row in accounts.values()) != bank["capitalization"]:
        raise Refused("the lamports of all accounts are not the capitalization")
    context = {k: address(v) if isinstance(v, bytes) else v for k, v in bank.items()}
    return Snapshot(slot, accounts, context, tuple((n, address(h), fee) for n, h, fee in queue), context["bank_hash"], accounts_hash, (
        "all accounts add up to the lattice that the bank stores", "the lattice gives the accounts hash in the file name",
        "parent hash, signature count, last blockhash and lattice give the bank hash", "all lamports add up to the capitalization"))
