"""Puts a bounded part of a snapshot into the Crust bank, and runs signed transactions on it.

This is the only file that produces Crust results. It gets the snapshot, the scope, and the blocks: raw transactions and blockhashes.
It never sees what the reference answered.
"""
import base64
import hashlib
import json
import struct

from solders.transaction import Transaction as Signed

from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address, address_bytes
from research.cv14.m1.bank import Account, Config, Transaction, Unsupported, describe
from research.cv14.m4.bank import MAX_AGE, message as canonical
from research.cv16.bank import Bank
from research.cv16.invoke import UPGRADEABLE
from research.cv17 import message

RENT_SYSVAR = "SysvarRent111111111111111111111111111111111"
SCHEMA = "crust/cv-state-01/run/v1"


class NotImported(ValueError):
    """The snapshot does not hold what the scope says, so nothing starts."""


def config(snapshot):
    """Fee and rent, from the snapshot itself."""
    per_byte, threshold, _ = struct.unpack("<QdB", snapshot.accounts[RENT_SYSVAR].data)
    if threshold != 1.0:
        raise NotImported("a rent that this bank does not know")
    return Config(snapshot.hashes[-1][2], per_byte)


def program_file(snapshot, key):
    """The file of a program that nobody can change any more, from its two accounts."""
    row = snapshot.accounts.get(key)
    if row is None or row.owner != UPGRADEABLE or not row.executable or len(row.data) != 36 or row.data[:4] != b"\2\0\0\0":
        raise NotImported(f"{key} is not a program of the upgradeable loader")
    held = snapshot.accounts.get(address(row.data[4:]))
    # Who can change it: nobody, or the address of zeros, which has no key. The local validator writes the second.
    if held is None or held.owner != UPGRADEABLE or held.data[:4] != b"\3\0\0\0" or held.data[12:45] not in (bytes(33), b"\1" + bytes(32)):
        raise NotImported(f"{key} has no file, or someone can still change it")
    if struct.unpack_from("<Q", held.data, 4)[0] >= snapshot.slot:
        raise NotImported(f"{key} is too new to run")
    return held.data[45:]


def represent(row):
    """An account in the four fields that the bank has. The fifth, rent_epoch, is only in the snapshot."""
    return Account(row.lamports, row.data, row.owner, row.executable)


class Run:
    """The bank, and what a block needs around it: the recent blockhashes and the transactions that were already there."""

    def __init__(self, snapshot, scope):
        """``scope`` lists the accounts to import, the addresses that must not exist yet, and the programs."""
        for key in scope["absent"]:
            if key in snapshot.accounts:
                raise NotImported(f"{key} exists already")
        held = {}
        for key in scope["accounts"]:
            if key not in snapshot.accounts:
                raise NotImported(f"{key} is not in the snapshot")
            held[key] = represent(snapshot.accounts[key])
            if held[key].executable:
                raise NotImported(f"{key} is a program")
        self.bank = Bank(held, config(snapshot), {key: program_file(snapshot, key) for key in scope["programs"]})
        for key, shown in self.bank.shown.items():
            if represent(snapshot.accounts[key]) != shown:
                raise NotImported(f"{key} looks different to programs than the bank thinks")
        self.scope = frozenset(scope["accounts"]) | frozenset(scope["absent"])
        self.source = hashlib.sha256(snapshot.bank_hash.encode() + json.dumps(scope, sort_keys=True).encode()).hexdigest()
        self.slot, self.done = snapshot.slot, 0
        self.hashes = [h for _, h, _ in snapshot.hashes][-(MAX_AGE + 1):]
        self.seen, self.stale = {}, set()

    # -- one event of the input: a transaction, or the end of a block

    def apply(self, event):
        self.done += 1
        if "blockhash" in event:
            if event["slot"] != self.slot + 1 or event["blockhash"] in self.hashes:
                raise ValueError("a block that does not follow")
            address_bytes(event["blockhash"])
            self.slot, self.hashes = event["slot"], [*self.hashes, event["blockhash"]][-(MAX_AGE + 1):]
            self.seen = {k: h for k, h in self.seen.items() if h in self.hashes}
            return None
        return self.transaction(base64.b64decode(event["transaction"], validate=True))

    def transaction(self, raw):
        """What Crust says about these bytes: an outcome, or why it has none. An account that a transaction without outcome could change is unknown from then on."""
        read = message.parse(raw)                       # an unreadable one stops the run: nobody knows what it changes
        touched = [k for k in read.keys if k not in self.bank.programs]
        try:
            lost = sorted(self.stale.intersection(touched))
            if lost:
                return self.unknown(read, "blocked", f"needs an account that an unsupported transaction could change: {', '.join(lost)}")
            tx, blockhash, name = self.admit(raw, read)
            if blockhash not in self.hashes:
                return {"status": "rejected", "error": "BlockhashNotFound", "fee": 0, "units": 0}
            if name in self.seen:
                return {"status": "rejected", "error": "AlreadyProcessed", "fee": 0, "units": 0}
            outcome = self.bank.execute(tx)
        except Unsupported as why:
            return self.unknown(read, "unsupported", str(why))
        if outcome.status != "rejected":
            self.seen[name] = blockhash
        return describe(outcome)

    def unknown(self, read, status, why):
        written = {k for n, k in enumerate(read.keys) if read.writable(n)}
        fixed = set(self.bank.programs) | {address(row.data[4:]) for k, row in self.bank.shown.items() if k != SYSTEM_PROGRAM}
        if written & fixed:
            raise ValueError("an unsupported transaction that could change a program")
        self.stale |= written
        return {"status": status, "why": why}

    def admit(self, raw, read):
        """Checks every signature, and that the bank's form of the transaction is exactly the signed one."""
        if read.version != "legacy":
            raise Unsupported(f"a version {read.version} message")
        signed = Signed.from_bytes(raw)
        if not all(signed.verify_with_results()):
            raise ValueError("a wrong signature")       # not one of ours: the run stops
        tx = Transaction(read.keys[0], tuple(Instruction(read.keys[i.program], tuple(
            AccountMeta(read.keys[a], a < read.signers, read.writable(a)) for a in i.accounts), i.data) for i in read.instructions))
        for i in tx.instructions:
            if i.program_id not in self.bank.programs:
                raise Unsupported(f"program {i.program_id}")
        outside = set(read.keys) - self.scope - self.bank.programs
        if outside:
            raise Unsupported(f"an account that was not imported: {', '.join(sorted(outside))}")
        blockhash = str(signed.message.recent_blockhash)
        body = bytes(signed.message)
        if canonical(self.bank, tx, address_bytes(blockhash)) != body:
            raise Unsupported("accounts in an order that the bank does not make")
        return tx, blockhash, hashlib.sha256(body).hexdigest()

    # -- stop and continue

    def digest(self):
        """Binds everything that later results depend on. Not a Solana bank hash."""
        rest = json.dumps([SCHEMA, self.source, self.slot, self.done, self.hashes, sorted(self.seen.items()), sorted(self.stale), sorted(self.scope)])
        return hashlib.sha256(bytes.fromhex(self.bank.digest()) + rest.encode()).hexdigest()

    def save(self):
        return {"schema": SCHEMA, "bank": self.bank.snapshot(), "source": self.source, "slot": self.slot, "done": self.done, "hashes": self.hashes,
                "seen": self.seen, "stale": sorted(self.stale), "scope": sorted(self.scope), "state_sha256": self.digest()}

    @classmethod
    def load(cls, saved, source=None):
        if saved.get("schema") != SCHEMA:
            raise ValueError(f"not a {SCHEMA} checkpoint")
        run = cls.__new__(cls)
        run.bank = Bank.restore(saved["bank"])
        run.source, run.slot, run.done, run.hashes, run.seen = (saved[k] for k in ("source", "slot", "done", "hashes", "seen"))
        run.stale, run.scope = set(saved["stale"]), frozenset(saved["scope"])
        if run.digest() != saved["state_sha256"]:
            raise ValueError("the checkpoint does not match its digest")
        if source not in (None, run.source):
            raise ValueError("a checkpoint of another starting state")
        return run
