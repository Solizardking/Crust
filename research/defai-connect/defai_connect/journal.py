"""Atomic SQLite WAL journal for CONNECT C0/C1 invocation, claim, and one-time approval tracking.

Guarantees:
- Atomic BEGIN IMMEDIATE transactions with PRAGMA synchronous=FULL.
- Refused operations leave durable state root, invocation set, and claim set completely unchanged.
- Replayed invocation IDs and duplicate claim IDs are rejected deterministically.
- One-time human approval consumption bound to exact (preview_digest, policy_digest, expiry_ts).
- Crash/restart recovery with full receipt hash-chain verification.
"""
from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any

from .schema import RefusalCode, RefusalError, sha256_json


class ConnectJournal:
    """Durable transactional SQLite WAL journal for offline CONNECT runs."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invocations (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    invocation_id TEXT NOT NULL UNIQUE,
                    request_digest TEXT NOT NULL,
                    preview_digest TEXT NOT NULL,
                    policy_digest TEXT NOT NULL,
                    prev_chain_hash TEXT NOT NULL,
                    chain_hash TEXT NOT NULL,
                    created_at_ts INTEGER NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS claims (
                    claim_id TEXT PRIMARY KEY,
                    invocation_id TEXT NOT NULL,
                    amount INTEGER NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY,
                    preview_digest TEXT NOT NULL,
                    policy_digest TEXT NOT NULL,
                    expires_at_ts INTEGER NOT NULL,
                    consumed_by_invocation TEXT
                );
                """
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def state_root(self) -> str:
        conn = self._connect()
        try:
            invs = [dict(r) for r in conn.execute("SELECT * FROM invocations ORDER BY seq ASC").fetchall()]
            claims = [dict(r) for r in conn.execute("SELECT * FROM claims ORDER BY claim_id ASC").fetchall()]
            approvals = [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY approval_id ASC").fetchall()]
            return sha256_json({"invocations": invs, "claims": claims, "approvals": approvals})
        finally:
            conn.close()

    def register_approval(
        self,
        approval_id: str,
        preview_digest: str,
        policy_digest: str,
        expires_at_ts: int,
    ) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                """
                INSERT INTO approvals (approval_id, preview_digest, policy_digest, expires_at_ts, consumed_by_invocation)
                VALUES (?, ?, ?, ?, NULL)
                """,
                (approval_id, preview_digest, policy_digest, expires_at_ts),
            )
            conn.execute("COMMIT;")
        except sqlite3.IntegrityError as exc:
            conn.execute("ROLLBACK;")
            raise RefusalError(RefusalCode.REPLAYED_INVOCATION, f"duplicate approval_id: {approval_id}") from exc
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def commit_preview(
        self,
        *,
        invocation_id: str,
        request_digest: str,
        preview_digest: str,
        policy_digest: str,
        runtime_ts: int,
        claim_id: str | None = None,
        claim_amount: int = 0,
        approval_id: str | None = None,
        simulate_crash_before_commit: bool = False,
    ) -> str:
        """Atomically record an accepted preview (and optional claim/one-time approval).

        If any check fails or simulate_crash_before_commit=True, rolls back so durable state is unchanged.
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")

            existing_inv = conn.execute(
                "SELECT 1 FROM invocations WHERE invocation_id = ?", (invocation_id,)
            ).fetchone()
            if existing_inv is not None:
                raise RefusalError(
                    RefusalCode.REPLAYED_INVOCATION,
                    f"invocation_id already recorded: {invocation_id}",
                )

            if claim_id is not None:
                existing_claim = conn.execute(
                    "SELECT 1 FROM claims WHERE claim_id = ?", (claim_id,)
                ).fetchone()
                if existing_claim is not None:
                    raise RefusalError(
                        RefusalCode.DUPLICATE_CLAIM,
                        f"claim_id already recorded: {claim_id}",
                    )

            if approval_id is not None:
                row = conn.execute(
                    "SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)
                ).fetchone()
                if row is None:
                    raise RefusalError(
                        RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
                        f"unknown approval_id: {approval_id}",
                    )
                if row["consumed_by_invocation"] is not None:
                    raise RefusalError(
                        RefusalCode.REPLAYED_INVOCATION,
                        f"approval_id already consumed: {approval_id}",
                    )
                if row["preview_digest"] != preview_digest:
                    raise RefusalError(
                        RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
                        "approval preview_digest does not match current unsigned preview",
                    )
                if row["policy_digest"] != policy_digest:
                    raise RefusalError(
                        RefusalCode.PREVIEW_OR_POLICY_MISMATCH,
                        "approval policy_digest does not match current policy",
                    )
                if runtime_ts > int(row["expires_at_ts"]):
                    raise RefusalError(
                        RefusalCode.STALE_CHECKPOINT,
                        f"approval expired at {row['expires_at_ts']} < runtime {runtime_ts}",
                    )
                conn.execute(
                    "UPDATE approvals SET consumed_by_invocation = ? WHERE approval_id = ?",
                    (invocation_id, approval_id),
                )

            last_row = conn.execute(
                "SELECT chain_hash FROM invocations ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = last_row["chain_hash"] if last_row else ("0" * 64)
            chain_hash = sha256_json({
                "prev_chain_hash": prev_hash,
                "invocation_id": invocation_id,
                "request_digest": request_digest,
                "preview_digest": preview_digest,
                "policy_digest": policy_digest,
                "created_at_ts": runtime_ts,
            })

            conn.execute(
                """
                INSERT INTO invocations (
                    invocation_id, request_digest, preview_digest, policy_digest,
                    prev_chain_hash, chain_hash, created_at_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invocation_id,
                    request_digest,
                    preview_digest,
                    policy_digest,
                    prev_hash,
                    chain_hash,
                    runtime_ts,
                ),
            )
            if claim_id is not None:
                conn.execute(
                    "INSERT INTO claims (claim_id, invocation_id, amount) VALUES (?, ?, ?)",
                    (claim_id, invocation_id, claim_amount),
                )

            if simulate_crash_before_commit:
                raise RuntimeError("simulated power-loss crash before SQLite COMMIT")

            conn.execute("COMMIT;")
            return chain_hash
        except Exception:
            conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def verify_chain(self) -> tuple[bool, int]:
        """Re-open and verify the full receipt hash-chain after crash/restart."""
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM invocations ORDER BY seq ASC").fetchall()
            prev = "0" * 64
            for r in rows:
                if r["prev_chain_hash"] != prev:
                    return False, len(rows)
                expected = sha256_json({
                    "prev_chain_hash": prev,
                    "invocation_id": r["invocation_id"],
                    "request_digest": r["request_digest"],
                    "preview_digest": r["preview_digest"],
                    "policy_digest": r["policy_digest"],
                    "created_at_ts": r["created_at_ts"],
                })
                if r["chain_hash"] != expected:
                    return False, len(rows)
                prev = r["chain_hash"]
            return True, len(rows)
        finally:
            conn.close()
