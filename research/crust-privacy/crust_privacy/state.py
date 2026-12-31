"""Deterministic stateful admission, replay prevention, budget bounds, and conservation.

Inspired by research/agent-kit/journal.py and examples/private-perps/OrderAdmission.lean.
Never stores private witnesses or secret key material.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Any

from .schema import U64_MAX, is_u64, validate_identifier


@dataclass(frozen=True)
class AdmissionOutcome:
    admitted: bool
    code: str
    reason: str
    policy_id: str
    subject: str
    spent_after: int
    available_after: int
    reserved_after: int


class InMemoryPrivacyState:
    """Pure in-memory deterministic state mirror matching the Lean 4.36.0 model."""

    def __init__(self, fictional_totals: dict[str, int] | None = None) -> None:
        self._spent: dict[tuple[str, str], int] = {}
        self._nonces: set[tuple[str, str, str]] = set()
        self._available: dict[str, int] = {}
        self._reserved: dict[str, int] = {}
        for acct, total in (fictional_totals or {}).items():
            if not is_u64(total):
                raise ValueError(f"invalid fictional total for {acct}")
            self._available[acct] = total
            self._reserved[acct] = 0

    def snapshot(self) -> dict[str, Any]:
        return {
            "spent": sorted(self._spent.items()),
            "nonces": sorted(self._nonces),
            "available": sorted(self._available.items()),
            "reserved": sorted(self._reserved.items()),
        }

    def get_spent(self, policy_id: str, subject: str) -> int:
        return self._spent.get((policy_id, subject), 0)

    def has_nonce(self, policy_id: str, subject: str, challenge: str) -> bool:
        return (policy_id, subject, challenge) in self._nonces

    def get_fictional_balances(self, account_id: str) -> tuple[int, int]:
        return self._available.get(account_id, 0), self._reserved.get(account_id, 0)

    def admit_or_refuse(
        self,
        *,
        policy_id: str,
        subject: str,
        challenge: str,
        amount: int,
        budget_limit: int,
        authorized: bool,
        checkpoint_valid: bool,
        not_expired: bool,
        fictional_account: str | None = None,
    ) -> AdmissionOutcome:
        """Deterministic admission step. Any refusal leaves state completely unchanged."""
        spent = self.get_spent(policy_id, subject)
        avail, resv = self.get_fictional_balances(fictional_account) if fictional_account else (0, 0)

        def refuse(code: str, reason: str) -> AdmissionOutcome:
            return AdmissionOutcome(
                admitted=False,
                code=code,
                reason=reason,
                policy_id=policy_id,
                subject=subject,
                spent_after=spent,
                available_after=avail,
                reserved_after=resv,
            )

        if not is_u64(amount) or not is_u64(budget_limit):
            return refuse("ERR_BOUNDS", "amount or budget_limit outside u64 bounds")
        if not checkpoint_valid:
            return refuse("ERR_CHECKPOINT", "checkpoint failed independent verification")
        if not not_expired:
            return refuse("ERR_EXPIRED", "request expired under trusted runtime clock")
        if not authorized:
            return refuse("ERR_UNAUTHORIZED", "subject/action/asset not authorized by policy")
        if self.has_nonce(policy_id, subject, challenge):
            return refuse("ERR_REPLAY", "challenge/nonce already consumed for policy and subject")
        if spent + amount > U64_MAX or spent + amount > budget_limit:
            return refuse("ERR_BUDGET", "budget_limit exceeded or u64 overflow")
        if fictional_account is not None:
            if amount > avail or resv + amount > U64_MAX:
                return refuse("ERR_INSUFFICIENT_FICTIONAL_RESERVE", "insufficient fictional available balance")

        # Commit atomically
        new_spent = spent + amount
        self._spent[(policy_id, subject)] = new_spent
        self._nonces.add((policy_id, subject, challenge))
        new_avail, new_resv = avail, resv
        if fictional_account is not None:
            new_avail = avail - amount
            new_resv = resv + amount
            self._available[fictional_account] = new_avail
            self._reserved[fictional_account] = new_resv

        return AdmissionOutcome(
            admitted=True,
            code="OK_ADMITTED",
            reason="admitted under deterministic policy model",
            policy_id=policy_id,
            subject=subject,
            spent_after=new_spent,
            available_after=new_avail,
            reserved_after=new_resv,
        )


class DurablePrivacyJournal:
    """SQLite WAL durable state for replay prevention, budget tracking, and crash recovery.

    Stores ONLY public policy/subject/challenge/budget metadata — NEVER private witnesses.
    """

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(str(self.db_path), isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=FULL;")
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_budget (
                policy_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                spent INTEGER NOT NULL,
                PRIMARY KEY (policy_id, subject)
            );
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS consumed_challenges (
                policy_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                challenge TEXT NOT NULL,
                receipt_digest TEXT NOT NULL,
                admitted_at INTEGER NOT NULL,
                PRIMARY KEY (policy_id, subject, challenge)
            );
            """
        )

    def close(self) -> None:
        self.conn.close()

    def get_spent(self, policy_id: str, subject: str) -> int:
        row = self.conn.execute(
            "SELECT spent FROM policy_budget WHERE policy_id=? AND subject=?",
            (policy_id, subject),
        ).fetchone()
        return int(row[0]) if row else 0

    def is_challenge_consumed(self, policy_id: str, subject: str, challenge: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM consumed_challenges WHERE policy_id=? AND subject=? AND challenge=?",
            (policy_id, subject, challenge),
        ).fetchone()
        return row is not None

    def commit_admission(
        self,
        *,
        policy_id: str,
        subject: str,
        challenge: str,
        amount: int,
        budget_limit: int,
        receipt_digest: str,
        now_ts: int,
        simulate_crash_before_commit: bool = False,
    ) -> AdmissionOutcome:
        validate_identifier(policy_id, "policy_id")
        validate_identifier(subject, "subject")
        validate_identifier(challenge, "challenge")
        if not is_u64(amount) or not is_u64(budget_limit):
            return AdmissionOutcome(False, "ERR_BOUNDS", "u64 bounds violation", policy_id, subject, self.get_spent(policy_id, subject), 0, 0)

        self.conn.execute("BEGIN IMMEDIATE;")
        try:
            row = self.conn.execute(
                "SELECT spent FROM policy_budget WHERE policy_id=? AND subject=?",
                (policy_id, subject),
            ).fetchone()
            spent = int(row[0]) if row else 0

            dup = self.conn.execute(
                "SELECT 1 FROM consumed_challenges WHERE policy_id=? AND subject=? AND challenge=?",
                (policy_id, subject, challenge),
            ).fetchone()
            if dup is not None:
                self.conn.execute("ROLLBACK;")
                return AdmissionOutcome(False, "ERR_REPLAY", "challenge already consumed", policy_id, subject, spent, 0, 0)

            if spent + amount > U64_MAX or spent + amount > budget_limit:
                self.conn.execute("ROLLBACK;")
                return AdmissionOutcome(False, "ERR_BUDGET", "budget_limit exceeded", policy_id, subject, spent, 0, 0)

            new_spent = spent + amount
            self.conn.execute(
                """
                INSERT INTO policy_budget(policy_id, subject, spent) VALUES(?, ?, ?)
                ON CONFLICT(policy_id, subject) DO UPDATE SET spent=excluded.spent
                """,
                (policy_id, subject, new_spent),
            )
            self.conn.execute(
                """
                INSERT INTO consumed_challenges(policy_id, subject, challenge, receipt_digest, admitted_at)
                VALUES(?, ?, ?, ?, ?)
                """,
                (policy_id, subject, challenge, receipt_digest, now_ts),
            )
            if simulate_crash_before_commit:
                raise RuntimeError("simulated interruption before SQLite commit")
            self.conn.execute("COMMIT;")
            return AdmissionOutcome(True, "OK_ADMITTED", "committed to durable WAL journal", policy_id, subject, new_spent, 0, 0)
        except Exception:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK;")
            raise
