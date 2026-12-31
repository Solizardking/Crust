"""Conservative, crash-durable fee reservations for one Devnet keeper wallet.

Unknown submissions remain reserved across UTC days until finalized transaction
metadata is available. No timeout or missing status alone releases a reservation.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import sqlite3


class BudgetError(ValueError):
    pass


class Fees:
    def __init__(self, path, identity, cap, *, initialize=False, carry_in=0, carry_day=None):
        if not initialize and not os.path.isfile(path):
            raise BudgetError('fee journal missing: owner reconciliation required')
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        os.chmod(path, 0o600)
        self.cap = cap
        try:
            self.db.execute('PRAGMA journal_mode=DELETE')
            self.db.execute('PRAGMA synchronous=FULL')
            check = self.db.execute('PRAGMA integrity_check').fetchone()
            if not check or check[0] != 'ok':
                raise BudgetError('fee journal corrupted: owner reconciliation required')
            self._initialize(identity, initialize, carry_in, carry_day)
        except sqlite3.DatabaseError as error:
            self.db.close()
            raise BudgetError(f'fee journal corrupted or unreadable: {error}') from None
        except BaseException:
            self.db.close()
            raise

    def _initialize(self, identity, initialize, carry_in, carry_day):
        cap = self.cap
        with self.write():
            self.db.execute('CREATE TABLE IF NOT EXISTS identity (wallet TEXT PRIMARY KEY, cap INTEGER NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS fees (signature TEXT PRIMARY KEY, reserved INTEGER NOT NULL, fee INTEGER, day TEXT)')
            self.db.execute('CREATE TABLE IF NOT EXISTS carry (day TEXT PRIMARY KEY, amount INTEGER NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS fault (reason TEXT NOT NULL)')
            self.db.execute('CREATE TABLE IF NOT EXISTS folded (day TEXT PRIMARY KEY, amount INTEGER NOT NULL, transactions INTEGER NOT NULL)')
            row = self.db.execute('SELECT wallet, cap FROM identity').fetchone()
            if row is None:
                if not initialize or type(carry_in) is not int or not 0 <= carry_in <= cap:
                    raise BudgetError('fee journal uninitialized: owner reconciliation required')
                day = self.today()
                if carry_day is not None and carry_day != day:
                    raise BudgetError('migration UTC day changed: owner reconciliation required')
                self.db.execute('INSERT INTO identity VALUES (?,?)', (identity, cap))
                self.db.execute('INSERT INTO carry VALUES (?,?)', (day, carry_in))
            elif row != (identity, cap):
                raise BudgetError('fee journal wallet or cap mismatch')
            elif carry_in or carry_day is not None:
                raise BudgetError('fee journal already initialized: cannot apply carry-in')

    @staticmethod
    def today():
        return datetime.now(timezone.utc).date().isoformat()

    @contextmanager
    def write(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    def totals(self, day=None):
        day = day or self.today()
        settled, pending = self.db.execute('SELECT COALESCE(SUM(CASE WHEN day=? THEN fee ELSE 0 END),0), COALESCE(SUM(CASE WHEN fee IS NULL THEN reserved ELSE 0 END),0) FROM fees', (day,)).fetchone()
        older = self.db.execute('SELECT (SELECT COALESCE(SUM(amount),0) FROM carry WHERE day=?) + (SELECT COALESCE(SUM(amount),0) FROM folded WHERE day=?)', (day, day)).fetchone()[0]
        return settled + older, pending

    def carried(self, day, amount):
        """Whether this journal began with exactly this carry-in. It changes nothing."""
        return self.db.execute('SELECT day, amount FROM carry').fetchall() == [(day, amount)]

    def fold(self):
        """Replaces the settled rows of finished days by one sum a day, so that the file stops growing.

        Today and yesterday stay whole. An unresolved reservation is never folded, however old it is.
        """
        before = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
        with self.write():
            self.db.execute('INSERT INTO folded SELECT day, SUM(fee), COUNT(*) FROM fees WHERE fee IS NOT NULL AND day<? GROUP BY day '
                            'ON CONFLICT(day) DO UPDATE SET amount=amount+excluded.amount, transactions=transactions+excluded.transactions', (before,))
            return self.db.execute('DELETE FROM fees WHERE fee IS NOT NULL AND day<?', (before,)).rowcount

    def pending(self, limit=256):
        return [row[0] for row in self.db.execute('SELECT signature FROM fees WHERE fee IS NULL ORDER BY rowid LIMIT ?', (limit,))]

    def pending_page(self, after, limit=256):
        # Rotate across unresolved signatures so old unknowns cannot hide
        # recently finalized fees from reconciliation indefinitely.
        return self.db.execute(
            'SELECT rowid, signature FROM fees WHERE fee IS NULL AND rowid>? ORDER BY rowid LIMIT ?',
            (after, limit)).fetchall()

    def reserve(self, signature, bound):
        if type(bound) is not int or not 0 < bound <= self.cap or not isinstance(signature, str) or not signature:
            raise BudgetError('invalid fee reservation')
        with self.write():
            if self.db.execute('SELECT 1 FROM fault').fetchone():
                raise BudgetError('fee journal fault: owner reconciliation required')
            row = self.db.execute('SELECT 1 FROM fees WHERE signature=?', (signature,)).fetchone()
            if row:
                return False  # never create a new spend or resend from a prior process
            if sum(self.totals()) + bound > self.cap:
                raise BudgetError('spent or reserved the most for today')
            self.db.execute('INSERT INTO fees(signature,reserved) VALUES (?,?)', (signature, bound))
        return True

    def reserve_batch(self, reservations, balance, floor):
        """Atomically retain every exact-message bound before the first send.

        The caller supplies a fresh balance observation. A dedicated single
        writer is required; reserve_batch also serializes the budget checks.
        Duplicate or partial batches must not be sent.
        """
        items = list(reservations)
        if (not items or any(type(bound) is not int or not 0 < bound <= self.cap
                             or not isinstance(sig, str) or not sig
                             for sig, bound in items)
                or len({sig for sig, _ in items}) != len(items)
                or type(balance) is not int or type(floor) is not int
                or min(balance, floor) < 0):
            raise BudgetError('invalid batch reservation')
        with self.write():
            if self.db.execute('SELECT 1 FROM fault').fetchone():
                raise BudgetError('fee journal fault: owner reconciliation required')
            settled, pending = self.totals()
            total = sum(bound for _, bound in items)
            if settled + pending + total > self.cap:
                raise BudgetError('spent or reserved the most for today')
            if balance < floor + pending + total:
                raise BudgetError('insufficient unreserved test SOL')
            try:
                self.db.executemany('INSERT INTO fees(signature,reserved) VALUES (?,?)', items)
            except sqlite3.IntegrityError:
                raise BudgetError('duplicate signature: no batch submitted') from None

    def settle(self, signature, fee, block_time):
        if type(fee) is not int or fee < 0 or type(block_time) is not int or block_time < 0:
            raise BudgetError('invalid finalized fee metadata')
        day = datetime.fromtimestamp(block_time, timezone.utc).date().isoformat()
        if day > self.today():
            raise BudgetError('finalized fee timestamp in future')
        exceeded = False
        with self.write():
            row = self.db.execute('SELECT reserved, fee, day FROM fees WHERE signature=?', (signature,)).fetchone()
            if not row:
                raise BudgetError('unreserved signature')
            if row[1] is not None:
                if row[1:] != (fee, day):
                    raise BudgetError('inconsistent finalized fee metadata')
                return
            if fee > row[0]:
                self.db.execute('INSERT INTO fault VALUES (?)', ('finalized fee exceeded reservation',))
                exceeded = True
            self.db.execute('UPDATE fees SET fee=?, day=? WHERE signature=?', (fee, day, signature))
        if exceeded:
            raise BudgetError('finalized fee exceeded reservation: owner reconciliation required')

    def close(self):
        self.db.close()
