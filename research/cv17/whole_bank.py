"""The hash of the whole bank after each of the 68 blocks, computed by Crust and compared with the one that Agave 4.5.2 logged.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.whole_bank > NEW.json

``block_replay`` runs the 168 transactions and knows 30 accounts. A block changes seven more by itself: the clock and its nanoseconds, the
lists of recent slots, of all slots and of recent blockhashes, the vote account, and the wallet that receives the fees. This file computes
those seven too, adds every change to the sum over all accounts, and hashes. The next block starts from Crust's own hash, never from Agave's.

One input is not in the saved evidence: at which nanosecond the leader closed each block. ``--find-times`` finds it by trying: Agave's hash of
the block holds only for one. A wrong rule could not hide there, since the search has less than 24 bits of freedom and the hash has 256.
"""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from itertools import islice
import json
from multiprocessing import Pool
from pathlib import Path
import re
import struct
import sys

from blake3 import blake3

from crust_sdk.app import address, address_bytes
from research.cv17 import block_replay, message
from research.cv17.v0_alt import ALT_PROGRAM, admit_v0
from research.cv_state_01 import pilot, snapshot, state
from research.cv16 import sysvars

SCHEMA = "crust/cv17-whole-bank-hash/receipt/v1"
HERE = Path(__file__).resolve().parent
TIMES = HERE / "whole-bank-times.json"
CLOCK, NANOSECONDS = sysvars.CLOCK, "GaGQ2vyb3xuUwjKiq9tQQWoqhzWYh7LbiLXvqG2sUzzG"
SLOT_HASHES, SLOT_HISTORY = "SysvarS1otHashes111111111111111111111111111", "SysvarS1otHistory11111111111111111111111111"
BLOCKHASHES, VOTE = "SysvarRecentB1ockHashes11111111111111111111", "Vote111111111111111111111111111111111111111"
FEE, SECOND = 5000, 10**9
WORDS = struct.Struct("<1024H")
REACH = 60_000_000                      # nanoseconds before the log line. A block is closed, then hashed, then logged.


class Different(ValueError):
    """Crust and Agave do not agree. The replay stops there."""


@dataclass(frozen=True)
class Row:
    lamports: int
    data: bytes
    owner: str
    executable: bool


def row(account):
    return Row(account.lamports, bytes(account.data), account.owner, account.executable) if account is not None and account.lamports else None


def words(key, account):
    """What one account adds to the sum."""
    if account is None:
        return (0,) * 1024
    raw = struct.pack("<Q", account.lamports) + account.data + bytes([account.executable]) + address_bytes(account.owner) + address_bytes(key)
    return WORDS.unpack(blake3(raw).digest(2048))


def moved(total, key, old, new):
    return total if old == new else tuple(t - a + b & 65535 for t, a, b in zip(total, words(key, old), words(key, new), strict=True))


def bank_hash(parent, signatures, blockhash, total):
    return hashlib.sha256(hashlib.sha256(parent + struct.pack("<Q", signatures) + blockhash).digest() + WORDS.pack(*total)).digest()


# ---- the seven accounts

def slot_hashes(data, parent, parent_hash):
    """The parent and its hash in front, and at most 512 of them."""
    count = struct.unpack_from("<Q", data)[0]
    kept = data[8:8 + 40 * min(count, 511)]
    return (struct.pack("<QQ", min(count, 511) + 1, parent) + parent_hash + kept).ljust(len(data), b"\0")


def blockhashes(data, newest, price):
    count = struct.unpack_from("<Q", data)[0]
    kept = data[8:8 + 40 * min(count, 149)]
    return (struct.pack("<Q", min(count, 149) + 1) + newest + struct.pack("<Q", price) + kept).ljust(len(data), b"\0")


def slot_history(data, slot):
    """One bit for each of the last 2^20 slots, and the next slot."""
    tag, blocks = struct.unpack_from("<BQ", data)
    bits, following = struct.unpack_from("<QQ", data, 9 + 8 * blocks)
    if (tag, blocks, bits, following) != (1, 1 << 14, 1 << 20, slot):
        raise Different("another history of slots, or a slot was left out")
    out = bytearray(data)
    at, bit = 9 + (slot % bits >> 3), 1 << (slot & 7)
    out[at] |= bit
    struct.pack_into("<Q", out, 17 + 8 * blocks, slot + 1)
    return bytes(out)


def clock(data, slot, time):
    return struct.pack("<Q", slot) + data[8:32] + struct.pack("<q", time // SECOND)


def voted(data, slot, time):
    """The only validator has finalized ``slot``. Its vote account then holds that slot as its one vote and as its root."""
    if data[:4] != b"\3\0\0\0" or data[144] != 1:
        raise Different("a vote account of another version")
    at = 193
    count, latency, old, confirmations = struct.unpack_from("<QBQI", data, at)
    rooted, root, voters = struct.unpack_from("<BQQ", data, at + 21)
    end = at + 38 + 40 * voters
    credits, last, seconds = struct.unpack_from("<QQq", data, end)
    if (count, latency, confirmations, rooted, credits) != (1, 0, 1, 1, 0) or old != root or slot <= old:
        raise Different("a vote account that this replay does not know")
    if time // SECOND > seconds:
        last, seconds = slot, time // SECOND
    return b"".join((data[:at], struct.pack("<QBQI", 1, 0, slot, 1), struct.pack("<BQ", 1, slot), data[at + 30:end], struct.pack("<QQq", 0, last, seconds), data[end + 24:]))


# ---- the transactions, as block_replay runs them

@contextmanager
def replay(evidence, before, saved=None):
    """A run of block_replay's bank from the first snapshot, or from what a run saved, one event at a time."""
    held = {sysvars.CLOCK: before.accounts[sysvars.CLOCK].data, sysvars.RENT: before.accounts[sysvars.RENT].data}
    memo = {block_replay.MEMO_V0: before.accounts[block_replay.MEMO_V0].data}
    tables = {k: state.represent(v) for k, v in before.accounts.items() if v.owner == ALT_PROGRAM}

    class Bank(block_replay.FullReplayBank):
        def __init__(self, accounts, config, programs, sv=None):
            super().__init__(accounts, config, programs, sv or held, memo)

        @classmethod
        def restore(cls, saved):
            if saved.get("schema") != cls.schema:
                raise ValueError("a checkpoint of another bank")
            bank = cls({k: state.Account(int(a["lamports"]), bytes.fromhex(a["data"]), a["owner"], a["executable"]) for k, a in saved["accounts"].items()},
                       state.Config(**saved["config"]), *({k: bytes.fromhex(v) for k, v in saved[what].items()} for what in ("programs", "sysvars")))
            if bank.digest() != saved["state_sha256"]:
                raise ValueError("the checkpoint does not match its digest")
            return bank

    class Run(state.Run):
        def __init__(self, *args):
            super().__init__(*args)
            self.scope = self.scope | set(held)

        def admit(self, raw, read):
            return admit_v0(raw, self.bank, self.scope, tables, self.slot) if read.version == "0" else super().admit(raw, read)

    kept, state.Bank = state.Bank, Bank
    try:
        yield Run.load(saved) if saved else Run(before, evidence.manifest["scope"])
    finally:
        state.Bank = kept


class WholeBank:
    """All accounts of the chain, and the hash of the bank."""

    def __init__(self, before):
        self.accounts = {key: row(a) for key, a in before.accounts.items()}
        self.total = WORDS.unpack(snapshot.lattice((address_bytes(k), a) for k, a in before.accounts.items()))
        self.slot, self.hash, self.capital = before.slot, address_bytes(before.bank_hash), before.context["capitalization"]
        self.price = before.hashes[-1][2]
        votes = [k for k, a in self.accounts.items() if a.owner == VOTE]
        if len(votes) != 1:
            raise Different("more than one validator")
        self.vote = votes[0]
        self.leader = address(self.accounts[self.vote].data[4 + 96:4 + 128])        # who receives the fees, as the vote account says

    def change(self, key, new):
        old = self.accounts.get(key)
        self.total = moved(self.total, key, old, new)
        self.capital += (new.lamports if new else 0) - (old.lamports if old else 0)
        if new is None:
            self.accounts.pop(key, None)
        else:
            self.accounts[key] = new

    def data(self, key, data):
        old = self.accounts[key]
        self.change(key, Row(old.lamports, data, old.owner, old.executable))

    def open(self, slot):
        if slot != self.slot + 1:
            raise Different("a slot was left out")
        self.data(SLOT_HASHES, slot_hashes(self.accounts[SLOT_HASHES].data, self.slot, self.hash))

    def close(self, slot, blockhash, signatures):
        """Everything but what depends on the time."""
        self.data(BLOCKHASHES, blockhashes(self.accounts[BLOCKHASHES].data, blockhash, self.price))
        self.data(SLOT_HISTORY, slot_history(self.accounts[SLOT_HISTORY].data, slot))
        payee = self.accounts[self.leader]
        self.change(self.leader, Row(payee.lamports + signatures * FEE // 2, payee.data, payee.owner, payee.executable))

    def timed(self, slot, time, slot_time):
        """The rows that the time decides, but for the nanoseconds."""
        return {CLOCK: clock(self.accounts[CLOCK].data, slot, time), self.vote: voted(self.accounts[self.vote].data, slot - 1, time - slot_time)}

    def finish(self, slot, blockhash, signatures, time, slot_time):
        if time <= struct.unpack("<q", self.accounts[NANOSECONDS].data)[0]:
            raise Different("time goes back")
        for key, data in {**self.timed(slot, time, slot_time), NANOSECONDS: struct.pack("<q", time)}.items():
            self.data(key, data)
        self.hash, self.slot = bank_hash(self.hash, signatures, blockhash, self.total), slot
        return self.hash


# ---- Agave's side

LINE = re.compile(r"\[([\d\-T:]+)\.(\d{9})Z INFO +solana_runtime::bank\] bank frozen: (\d+) hash: (\w+) signature_count: (\d+) last_blockhash: (\w+) "
                  r"capitalization: (\d+), accounts_lt_hash checksum: (\w+),")


def logged(evidence):
    """What the running node wrote when it finished each bank."""
    found = {}
    for when, nanos, slot, own, signatures, blockhash, capital, checksum in LINE.findall(evidence.raw("validator.log").decode()):
        at = int(datetime.fromisoformat(when).replace(tzinfo=timezone.utc).timestamp()) * SECOND + int(nanos)
        if int(slot) in found:
            raise Different("a slot twice in the log")
        found[int(slot)] = {"at": at, "bank_hash": own, "signatures": int(signatures), "blockhash": blockhash, "capitalization": int(capital), "accounts_hash": checksum}
    return found


EVEN = int.from_bytes(b"\xff\xff\0\0" * 512, "little")            # every other number, so that a sum of two has room to grow


def _try(work):
    """The first time in a range that gives the wanted hash of all accounts."""
    base, front, back, wanted, times = work
    base = int.from_bytes(base, "little")
    even, odd = base & EVEN, base >> 16 & EVEN
    for time in times:
        more = int.from_bytes(blake3(front + struct.pack("<q", time) + back).digest(2048), "little")
        total = even + (more & EVEN) & EVEN | (odd + (more >> 16 & EVEN) & EVEN) << 16
        if blake3(total.to_bytes(2048, "little")).digest() == wanted:
            return time
    return None


def find_time(bank, slot, log, slot_time, pool):
    """Tries every nanosecond before the log line, the latest first."""
    old = bank.accounts[NANOSECONDS]
    front = struct.pack("<Q", old.lamports)
    back = bytes([old.executable]) + address_bytes(old.owner) + address_bytes(NANOSECONDS)
    without = tuple(a - b & 65535 for a, b in zip(bank.total, words(NANOSECONDS, old), strict=True))
    bases = {}

    def pieces(size=20_000):
        for end in range(log["at"], log["at"] - REACH, -size):
            # A second may end inside a piece, for the clock or for the vote. Then it is cut there.
            cuts = sorted({end - size, end, *(c for c in (end // SECOND * SECOND - 1, (end - slot_time) // SECOND * SECOND + slot_time - 1) if end - size < c < end)})
            for low, high in reversed(list(zip(cuts, cuts[1:]))):
                rows = bank.timed(slot, high, slot_time)
                name = tuple(rows.values())
                if name not in bases:
                    total = without
                    for key, data in rows.items():
                        a = bank.accounts[key]
                        total = moved(total, key, a, Row(a.lamports, data, a.owner, a.executable))
                    bases[name] = WORDS.pack(*total)
                yield bases[name], front, back, address_bytes(log["accounts_hash"]), range(high, low, -1)

    work = pieces()
    while batch := list(islice(work, 32)):
        for found in pool.map(_try, batch, 1):
            if found is not None:
                return found
    raise Different(f"no time gives the hash that Agave has for slot {slot}")


# ---- the whole run

def run(times=None, pool=None, evidence=None):
    """Replays all blocks. Without ``times`` it finds them. Yields what Crust has after each block, next to Agave's log."""
    evidence = evidence or pilot.Evidence()
    before, log = evidence.snapshot("before"), logged(evidence)
    bank = WholeBank(before)
    slot_time = before.context["ns_per_slot"]          # features that shorten a slot count from the next epoch on
    if before.context["epoch"]:
        raise Different("another epoch than the first")
    if log[bank.slot]["bank_hash"] != before.bank_hash or not log[bank.slot]["at"] - REACH < struct.unpack("<q", bank.accounts[NANOSECONDS].data)[0] < log[bank.slot]["at"]:
        raise Different("the log is of another chain")
    with replay(evidence, before) as txs:
        known, signatures, opened = sorted(txs.scope - {sysvars.CLOCK, sysvars.RENT}), 0, False
        for event in evidence.events():
            if not opened:
                bank.open(bank.slot + 1)
                opened = True
            said = txs.apply(event)
            if said is not None:
                if said["status"] in ("unsupported", "blocked"):
                    raise Different(f"a transaction that Crust does not run: {said}")
                if said["status"] != "rejected":
                    signatures += message.parse(state.base64.b64decode(event["transaction"])).signers
                continue
            slot, blockhash = event["slot"], address_bytes(event["blockhash"])
            for key in known:
                bank.change(key, row(txs.bank.get(key)))
            bank.close(slot, blockhash, signatures)
            time = times[str(slot)] if times else find_time(bank, slot, log[slot], slot_time, pool)
            own = bank.finish(slot, blockhash, signatures, time, slot_time)
            mine = {"bank_hash": address(own), "signatures": signatures, "blockhash": event["blockhash"], "capitalization": bank.capital,
                    "accounts_hash": address(blake3(WORDS.pack(*bank.total)).digest())}
            yield slot, time, mine, {k: log[slot][k] for k in mine}, bank
            signatures, opened = 0, False


def receipt(times, evidence=None):
    evidence = evidence or pilot.Evidence()
    after, rows, bank = evidence.snapshot("after"), [], None
    for slot, _, mine, theirs, bank in run(times, evidence=evidence):
        if mine != theirs:
            raise Different(f"slot {slot}: {[k for k in mine if mine[k] != theirs[k]]}")
        rows.append([slot, mine["bank_hash"]])
    theirs = {key: row(a) for key, a in after.accounts.items()}
    if bank.accounts != theirs or address(bank.hash) != after.bank_hash or bank.slot != after.slot:
        raise Different(f"the last snapshot has other accounts: {sorted(k for k in {*theirs, *bank.accounts} if theirs.get(k) != bank.accounts.get(k))}")
    return {
        "schema": SCHEMA, "reference": "Agave 4.5.2, one private node: its log for each block, and its snapshots of slots 4 and 72",
        "first_bank_hash": evidence.snapshot("before").bank_hash, "bank_hashes": rows,
        "blocks": len(rows), "bank_hashes_same": len(rows), "different": 0,
        "also_the_same_after_each_block": ["accounts hash", "number of signatures", "last blockhash", "sum of all lamports"],
        "accounts_at_the_end": len(theirs), "accounts_at_the_end_same": len(theirs),
        "times": {"file": TIMES.name, "sha256": hashlib.sha256(TIMES.read_bytes()).hexdigest(), "from": "found by trying against Agave's accounts hash; the evidence does not hold the ends of the blocks"},
        "claims": {"whole_bank_hash_computed": True, "times_independent_of_agave": False, "snapshot_authenticated_by_votes": False, "certificates_checked": False,
                   "leader_checked": False, "more_than_one_validator": False, "epoch_boundary": False, "public_cluster_readiness": False, "reviewed_by_someone_else": False},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--find-times", action="store_true")
    if parser.parse_args().find_times:
        found = {}
        with Pool() as pool:
            for slot, time, mine, theirs, _ in run(pool=pool):
                if mine != theirs:
                    raise Different(f"slot {slot}: {mine} {theirs}")
                found[str(slot)] = time
                print(slot, time, file=sys.stderr, flush=True)
        TIMES.write_text(json.dumps(found, indent=1) + "\n")
    else:
        print(json.dumps(receipt(json.loads(TIMES.read_text())), indent=1))


if __name__ == "__main__":
    main()
