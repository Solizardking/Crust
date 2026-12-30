"""Blocks of local transactions, kept in SQLite with the complete state after each one.

A block is written in one database transaction, so after a crash it is there completely or not at all.
These blocks are groups of transactions. They are not Solana blocks: no slots, votes, leader or bank hash.
"""
from dataclasses import astuple
import hashlib
import json
from pathlib import Path
import sqlite3
import struct

from crust_sdk.app import AccountMeta, Instruction, address_bytes
from research.cv14.m1.bank import ABSENT, Account, Config, Outcome, Transaction
from .bank import Bank

SCHEMA = "crust/local-blocks/v1"
TABLES = """
CREATE TABLE meta (one INTEGER PRIMARY KEY CHECK (one = 1), schema TEXT NOT NULL, fee INTEGER NOT NULL, rent INTEGER NOT NULL);
CREATE TABLE blocks (n INTEGER PRIMARY KEY, body TEXT NOT NULL, state TEXT NOT NULL, chain TEXT NOT NULL);
CREATE TABLE accounts (key TEXT NOT NULL, n INTEGER NOT NULL REFERENCES blocks (n), lamports TEXT NOT NULL,
    data BLOB NOT NULL, owner TEXT NOT NULL, executable INTEGER NOT NULL, PRIMARY KEY (key, n)) WITHOUT ROWID;
"""


class Damaged(Exception):
    """The file does not hold a valid chain of blocks. Nothing is repaired or guessed."""


def pack(txs, outcomes):
    return json.dumps([[tx.payer, [[i.program_id, [[a.address, a.signer, a.writable] for a in i.accounts], i.data.hex()]
                                   for i in tx.instructions], list(astuple(o))]
                       for tx, o in zip(txs, outcomes, strict=True)], separators=(",", ":"))


def unpack(body):
    rows = json.loads(body)
    return ([Transaction(payer, tuple(Instruction(p, tuple(AccountMeta(*a) for a in accounts), bytes.fromhex(data))
                                      for p, accounts, data in instructions)) for payer, instructions, _ in rows],
            [Outcome(*o) for _, _, o in rows])


def link(parent, n, body, state):
    """Binds a block to all earlier ones. Not a Solana bank hash."""
    return hashlib.sha256(SCHEMA.encode() + struct.pack("<Q", n) + bytes.fromhex(parent) + bytes.fromhex(state)
                          + hashlib.sha256(body.encode()).digest()).hexdigest()


class Store:
    """``checkpoint(point, n)`` is called at the points where a test may stop the process."""

    def __init__(self, path, checkpoint=lambda point, n: None):
        self.checkpoint = checkpoint
        self.db = sqlite3.connect(path, isolation_level=None)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA foreign_keys=ON")
        except sqlite3.DatabaseError as problem:
            self.close()
            raise Damaged(str(problem)) from problem

    def close(self):
        self.db.close()

    @classmethod
    def create(cls, path, accounts: dict[str, Account], config: Config, **options):
        """A new file. Block 0 holds the accounts to start from."""
        self, bank = cls(path, **options), Bank(accounts, config)
        try:
            self.db.execute("BEGIN IMMEDIATE")
            for statement in TABLES.split(";"):
                self.db.execute(statement)
            self.db.execute("INSERT INTO meta VALUES (1, ?, ?, ?)", (SCHEMA, *astuple(config)))
            self._write(0, "0" * 64, "[]", bank, bank.accounts)
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self.close()
            raise
        self.n, self.bank = 0, bank
        return self

    @classmethod
    def open(cls, path, **options):
        """Read the file, check every block against its digests, and continue after the last complete one."""
        if not Path(path).is_file():
            raise FileNotFoundError(path)       # SQLite would create it
        self = cls(path, **options)
        try:
            self.n, self.bank = self._check()
        except (sqlite3.DatabaseError, ValueError, TypeError, struct.error) as problem:
            self.close()
            raise Damaged(str(problem)) from problem
        except BaseException:
            self.close()
            raise
        return self

    @property
    def chain(self):
        return self.db.execute("SELECT chain FROM blocks WHERE n = ?", (self.n,)).fetchone()[0]

    def digests(self):
        return self.db.execute("SELECT state, chain FROM blocks ORDER BY n").fetchall()

    def append(self, txs):
        """Run one block and store it. If a transaction is unsupported, the block does not happen at all."""
        n, before = self.n + 1, dict(self.bank.accounts)
        work, outcomes = Bank(before, self.bank.config), []
        for tx in txs:
            outcomes.append(work.execute(tx))
            self.checkpoint("after a transaction", n)
        changed = {k: work.get(k) for k in before.keys() | work.accounts.keys() if work.get(k) != before.get(k, ABSENT)}
        parent = self.chain
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._write(n, parent, pack(txs, outcomes), work, changed)
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise
        self.n, self.bank = n, work
        self.checkpoint("after the commit", n)
        return outcomes

    def _write(self, n, parent, body, bank, changed):
        state = bank.digest()
        self.db.execute("INSERT INTO blocks VALUES (?, ?, ?, ?)", (n, body, state, link(parent, n, body, state)))
        for k, a in sorted(changed.items()):
            self.db.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?)",
                            (k, n, str(a.lamports), a.data, a.owner, a.executable))
            self.checkpoint("while writing", n)
        self.checkpoint("before the commit", n)
        self.db.execute("COMMIT")

    # -- reading back

    def _config(self):
        schema, fee, rent = self.db.execute("SELECT schema, fee, rent FROM meta").fetchone() or (None, 0, 0)
        if schema != SCHEMA:
            raise Damaged(f"not a {SCHEMA} file")
        return Config(fee, rent)

    def _check(self):
        config, accounts, parent, last = self._config(), {}, "0" * 64, -1
        for n, body, state, chain in self.db.execute("SELECT n, body, state, chain FROM blocks ORDER BY n").fetchall():
            if n != last + 1:
                raise Damaged(f"block {last + 1} is missing")
            for k, lamports, data, owner, executable in self.db.execute(
                    "SELECT key, lamports, data, owner, executable FROM accounts WHERE n = ?", (n,)):
                address_bytes(k)
                accounts[k] = Account(int(lamports), data, owner, bool(executable))
            bank = Bank(accounts, config)
            if bank.digest() != state:
                raise Damaged(f"the accounts of block {n} do not match its digest")
            if link(parent, n, body, state) != chain:
                raise Damaged(f"block {n} does not follow block {last}")
            parent, last = chain, n
        if last < 0:
            raise Damaged("there is no first block")
        return last, bank

    def state(self, n) -> Bank:
        """The complete state after block ``n``."""
        found = self.db.execute("SELECT state FROM blocks WHERE n = ?", (n,)).fetchone()
        if found is None:
            raise KeyError(n)
        bank = Bank({k: Account(int(lamports), data, owner, bool(executable)) for k, lamports, data, owner, executable in
                     self.db.execute("SELECT key, lamports, data, owner, executable FROM accounts a WHERE n = "
                                     "(SELECT max(n) FROM accounts WHERE key = a.key AND n <= ?)", (n,))}, self._config())
        if bank.digest() != found[0]:
            raise Damaged(f"the accounts of block {n} do not match its digest")
        return bank

    def replay(self):
        """Run every stored transaction again from block 0. Outcomes and states must come out the same."""
        bank = self.state(0)
        for n, body, state in self.db.execute("SELECT n, body, state FROM blocks WHERE n > 0 ORDER BY n").fetchall():
            txs, outcomes = unpack(body)
            if [bank.execute(tx) for tx in txs] != outcomes or bank.digest() != state:
                raise Damaged(f"block {n} does not come out the same when it is run again")
