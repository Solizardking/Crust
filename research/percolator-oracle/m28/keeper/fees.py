"""The keeper's fee book. It is on disk before a transaction leaves, so a crash or a restart cannot lose a fee or the daily limit.

Each signature is reserved first. Then it is either settled with the fee from its finalized transaction, failed ones too, or released
because it can never land any more: its blockhash is long over at a finalized height, and two looks far apart did not find it. Until
then it counts against the limit on every day. At last the wallet's own finalized balance has to agree with the book. A balance that is
too low means a fee that nobody wrote down. That is a fault, it stays on disk, and only the owner can clear it.

It goes back to #1293, which wrote down and settled the fees, and released none.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import sqlite3

GRACE = 150                                                                  # blocks after the last valid one, and again between the two looks
KEEP = 3                                                                     # days that single transactions stay; the sums of a day stay forever


class BudgetError(ValueError):
    pass


class Fees:
    def __init__(self, path, identity, cap, *, new=False, carry=0, audit_from=0):
        """``new`` makes the book. ``carry`` is what the wallet may have spent today without it, ``audit_from`` the height where its balance counts."""
        if not new and not os.path.exists(path):
            raise BudgetError("there is no fee book")
        self.db, self.cap = sqlite3.connect(path, timeout=10, isolation_level=None), cap
        os.chmod(path, 0o600)
        try:
            self.begin(identity, new, carry, audit_from)
        except BaseException:
            self.db.close()
            raise

    def begin(self, identity, new, carry, audit_from):
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=FULL")
        with self.write():
            for table in ("identity (wallet TEXT PRIMARY KEY, cap INTEGER NOT NULL)",
                          "fees (number INTEGER PRIMARY KEY, signature TEXT UNIQUE NOT NULL, reserved INTEGER NOT NULL, last_height INTEGER NOT NULL, absent_at INTEGER, state TEXT NOT NULL DEFAULT 'pending', fee INTEGER, slot INTEGER, day TEXT)",
                          "days (day TEXT PRIMARY KEY, carry INTEGER NOT NULL DEFAULT 0, settled INTEGER NOT NULL DEFAULT 0, landed INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0, released INTEGER NOT NULL DEFAULT 0)",
                          "audit (base INTEGER, from_height INTEGER NOT NULL, received INTEGER NOT NULL DEFAULT 0, unsure INTEGER NOT NULL DEFAULT 0, slot INTEGER NOT NULL DEFAULT 0)",
                          "fault (reason TEXT NOT NULL)"):
                self.db.execute(f"CREATE TABLE IF NOT EXISTS {table}")
            self.db.execute("CREATE INDEX IF NOT EXISTS open_ones ON fees(state)")
            row = self.db.execute("SELECT wallet, cap FROM identity").fetchone()
            if row is None:
                if not new or type(carry) is not int or not 0 <= carry <= self.cap:
                    raise BudgetError("the fee book is empty")
                self.db.execute("INSERT INTO identity VALUES (?,?)", (identity, self.cap))
                self.db.execute("INSERT INTO audit(from_height) VALUES (?)", (audit_from,))
                self.add(self.today(), carry=carry)
            elif row != (identity, self.cap):
                raise BudgetError("the fee book belongs to another wallet or limit")

    @staticmethod
    def today():
        return datetime.now(timezone.utc).date().isoformat()

    @contextmanager
    def write(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        self.db.commit()

    def add(self, day, **sums):
        self.db.execute("INSERT OR IGNORE INTO days(day) VALUES (?)", (day,))
        for name, value in sums.items():
            self.db.execute(f"UPDATE days SET {name}={name}+? WHERE day=?", (value, day))

    def one(self, what, *values):
        return self.db.execute(f"SELECT {what}", values).fetchone()

    def totals(self, day=None):
        """What a day has cost, and what is still open from any day."""
        spent = self.one("carry+settled FROM days WHERE day=?", day or self.today())
        return spent[0] if spent else 0, self.one("COALESCE(SUM(reserved),0) FROM fees WHERE state='pending'")[0]

    def report(self):
        day = self.db.execute("SELECT settled, landed, failed, released, carry FROM days WHERE day=?", (self.today(),)).fetchone() or (0,) * 5
        return {**dict(zip(("settled", "landed", "failed", "released", "carry"), day)), "open": self.totals()[1], "received": self.one("received FROM audit")[0], "fault": self.fault()}

    def fault(self):
        row = self.one("reason FROM fault")
        return row[0] if row else None

    def stop(self, reason):
        with self.write():
            if not self.fault():
                self.db.execute("INSERT INTO fault VALUES (?)", (reason,))
        raise BudgetError(reason)

    def reserve(self, signatures, bound, last_height):
        """All of them or none, before the first one leaves."""
        if type(bound) is not int or bound <= 0 or type(last_height) is not int or not signatures or not all(isinstance(s, str) and s for s in signatures):
            raise BudgetError("not a reservation")
        with self.write():
            if self.fault():
                raise BudgetError(self.fault())
            if sum(self.totals()) + bound * len(signatures) > self.cap:
                raise BudgetError("spent the most for today")
            try:
                self.db.executemany("INSERT INTO fees(signature, reserved, last_height) VALUES (?,?,?)", [(s, bound, last_height) for s in signatures])
            except sqlite3.IntegrityError:
                raise BudgetError("this transaction was sent before") from None

    def pending(self, limit=256):
        return self.db.execute("SELECT signature, last_height FROM fees WHERE state='pending' ORDER BY COALESCE(absent_at, 0), number LIMIT ?", (limit,)).fetchall()

    def settle(self, signature, fee, failed, slot, block_time):
        """Writes the real fee down, on the day of its block. False if the block is from a day that has not begun here."""
        if any(type(x) is not int or x < 0 for x in (fee, slot, block_time)):
            raise BudgetError("not a finalized fee")
        day = datetime.fromtimestamp(block_time, timezone.utc).date().isoformat()
        if day > self.today():
            return False
        with self.write():
            row = self.one("reserved, state FROM fees WHERE signature=?", signature)
            if not row:
                raise BudgetError("nobody reserved this signature")
            if row[1] != "pending":
                return True
            self.db.execute("UPDATE fees SET state='settled', fee=?, slot=?, day=? WHERE signature=?", (fee, slot, day, signature))
            self.db.execute("UPDATE audit SET slot=MAX(slot,?)", (slot,))
            self.add(day, settled=fee, landed=1, failed=int(failed))
            self.db.execute("DELETE FROM fees WHERE state='settled' AND day<? OR state='released' AND day<?", ((datetime.fromisoformat(self.today()) - timedelta(days=KEEP)).date().isoformat(),) * 2)
        if fee > row[0]:
            self.stop("a fee was higher than its reservation")
        return True

    def absent(self, signature, height):
        """No node knows this signature at a finalized height. Releases it at the second look. True if it did."""
        with self.write():
            row = self.one("last_height, absent_at FROM fees WHERE signature=? AND state='pending'", signature)
            if not row or height <= row[0] + GRACE:
                return False
            if row[1] is None:
                self.db.execute("UPDATE fees SET absent_at=? WHERE signature=?", (height, signature))
                return False
            if height < row[1] + GRACE:
                return False
            self.db.execute("UPDATE fees SET state='released', day=? WHERE signature=?", (self.today(), signature))
            self.add(self.today(), released=1)
            return True

    def seen(self, signature):
        self.db.execute("UPDATE fees SET absent_at=NULL WHERE signature=? AND absent_at IS NOT NULL AND state='pending'", (signature,))

    def audited_slot(self):
        """A balance has to be at least this new, so that it holds every fee that is settled."""
        return self.one("slot FROM audit")[0]

    def audit(self, balance, height):
        """The wallet has to hold what came in, less every settled fee. Only the open ones may be missing or not."""
        base, start, unsure = self.one("base, from_height, unsure FROM audit")
        settled, open_ones = self.one("COALESCE(SUM(settled),0) FROM days")[0], self.totals()[1]
        if type(balance) is not int or type(height) is not int or height < start:
            return False
        more = 0 if base is None else balance + settled - base
        if base is None or more > unsure:                                    # the first look, or somebody sent test SOL to the wallet
            with self.write():                                               # open ones may be paid already, so the base may still rise by that much
                self.db.execute("UPDATE audit SET base=?, unsure=?, received=received+?", (balance + settled, open_ones, max(0, more - unsure)))
        elif more > 0:
            with self.write():
                self.db.execute("UPDATE audit SET base=base+?, unsure=unsure-?", (more, more))
        elif balance + settled + open_ones < base:
            self.stop(f"the wallet lacks {base - settled - open_ones - balance} lamports that the book does not know")
        return True

    def close(self):
        self.db.close()
