"""Stage D: Trusted context derivation & local SQLite durable authority-scoped nonce journal.

Local test-only research module. Performs NO RPC, NO signing, NO real funds,
and NO mainnet authorization. Demonstrates:
1. TrustedContext: expected genesis, registry/verifier program IDs, authority,
   action digest, runtime Clock slot, and authenticated RegistryRecord snapshot
   supplied strictly by trusted runtime configuration (never envelope flags).
2. DurableNonceJournal: crash-safe SQLite (WAL + BEGIN IMMEDIATE CAS) authority-
   scoped monotonic u64 nonce that survives process restart and key commitment
   rotations without resetting, refuses u64 wrap and concurrent replay, and
   rolls back cleanly on any verification failure.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import sqlite3
from pathlib import Path

import pq_registry as pr

POLICY_VERSION = "clawd-pq-registry-policy-v1"


@dataclass(frozen=True)
class TrustedContext:
    """Caller-independent runtime context (never populated from signed envelopes)."""
    genesis: bytes
    registry_program: bytes
    verifier_program: bytes
    authority: bytes
    action_digest: bytes
    current_slot: int
    record_account_owner: bytes
    record_finalized_slot: int
    record_bytes: bytes
    policy_version: str = POLICY_VERSION

    def authenticate_record(self) -> pr.Record:
        """Verify local provenance invariants before decoding 120-byte account via .crust."""
        if self.record_account_owner != self.registry_program:
            raise ValueError("registry account owner does not match configured registry program")
        if self.record_finalized_slot > self.current_slot:
            raise ValueError("record finalized slot is ahead of trusted runtime clock")
        rec = pr.Record.from_account_data(self.record_bytes)
        if rec.authority != self.authority:
            raise ValueError("decoded record authority does not match expected authority")
        return rec

    def to_expected(self) -> pr.Expected:
        return pr.Expected(
            genesis=self.genesis,
            registry=self.registry_program,
            verifier=self.verifier_program,
            authority=self.authority,
            action_digest=self.action_digest,
            current_slot=self.current_slot,
        )


class DurableNonceJournal:
    """Local crash-safe authority-scoped nonce store (SQLite WAL + atomic CAS).

    Nonces are keyed strictly by `authority_hex`, NOT by commitment hash, so
    rotating PQ keys never resets the authority's monotonic nonce.
    """

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(str(self.db_path), isolation_level=None)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=FULL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS authority_nonces (
                authority_hex TEXT PRIMARY KEY,
                next_nonce TEXT NOT NULL,
                last_commitment_hex TEXT NOT NULL,
                rotations INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS verdict_receipts (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                prev_hash TEXT NOT NULL,
                receipt_hash TEXT NOT NULL,
                authority_hex TEXT NOT NULL,
                commitment_hex TEXT NOT NULL,
                verdict TEXT NOT NULL,
                nonce_before TEXT NOT NULL,
                nonce_after TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )

    def close(self):
        self._conn.close()

    def init_authority(self, authority: bytes, commitment: bytes, initial_nonce: int = 0) -> None:
        pr._b32(authority)
        pr._b32(commitment)
        pr._u64(initial_nonce)
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO authority_nonces (authority_hex, next_nonce, last_commitment_hex, rotations)
                VALUES (?, ?, ?, 0)
                """,
                (authority.hex(), str(initial_nonce), commitment.hex()),
            )
            self._conn.execute("COMMIT")
        except Exception:
            self._conn.execute("ROLLBACK")
            raise

    def get_nonce(self, authority: bytes) -> int:
        row = self._conn.execute(
            "SELECT next_nonce FROM authority_nonces WHERE authority_hex = ?",
            (authority.hex(),),
        ).fetchone()
        if row is None:
            raise KeyError("unknown authority")
        return int(row[0])

    def record_rotation(self, authority: bytes, new_commitment: bytes) -> int:
        """Record a key-commitment rotation WITHOUT resetting the authority nonce."""
        pr._b32(authority)
        pr._b32(new_commitment)
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            row = self._conn.execute(
                "SELECT next_nonce, last_commitment_hex, rotations FROM authority_nonces WHERE authority_hex = ?",
                (authority.hex(),),
            ).fetchone()
            if row is None:
                raise KeyError("unknown authority")
            next_nonce, old_commit, rotations = int(row[0]), row[1], int(row[2])
            if new_commitment.hex() != old_commit:
                self._conn.execute(
                    "UPDATE authority_nonces SET last_commitment_hex = ?, rotations = ? WHERE authority_hex = ?",
                    (new_commitment.hex(), rotations + 1, authority.hex()),
                )
            self._conn.execute("COMMIT")
            return next_nonce
        except Exception:
            self._conn.execute("ROLLBACK")
            raise

    def verify_and_commit(
        self,
        ctx: TrustedContext,
        intent: pr.Intent,
        signed,
        required,
        provider=None,
    ) -> dict:
        """Atomically verify intent against trusted context and advance durable nonce on ok."""
        rec = ctx.authenticate_record()
        expected = ctx.to_expected()
        auth_hex = ctx.authority.hex()

        self._conn.execute("BEGIN IMMEDIATE")
        try:
            row = self._conn.execute(
                "SELECT next_nonce, last_commitment_hex, rotations FROM authority_nonces WHERE authority_hex = ?",
                (auth_hex,),
            ).fetchone()
            if row is None:
                raise KeyError("authority not initialized in durable nonce journal")
            current_nonce = int(row[0])
            old_commit = row[1]
            rotations = int(row[2])

            verdict, next_nonce = pr.verify_all_and_advance(
                intent, expected, rec, signed, required, current_nonce, provider=provider
            )

            if verdict == "ok":
                new_rot = rotations + (1 if rec.commitment.hex() != old_commit else 0)
                cur = self._conn.execute(
                    """
                    UPDATE authority_nonces
                    SET next_nonce = ?, last_commitment_hex = ?, rotations = ?
                    WHERE authority_hex = ? AND next_nonce = ?
                    """,
                    (str(next_nonce), rec.commitment.hex(), new_rot, auth_hex, str(current_nonce)),
                )
                if cur.rowcount != 1:
                    raise RuntimeError("concurrent nonce modification detected")

            prev_row = self._conn.execute(
                "SELECT receipt_hash FROM verdict_receipts ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = prev_row[0] if prev_row else "0" * 64
            payload = {
                "authority_hex": auth_hex,
                "commitment_hex": rec.commitment.hex(),
                "policy_version": ctx.policy_version,
                "verdict": verdict,
                "nonce_before": current_nonce,
                "nonce_after": next_nonce,
                "permits_live_authorization": False,
                "note": "Local hash-chained research receipt (NOT a cryptographic signature or execution permission).",
            }
            payload_json = json.dumps(payload, sort_keys=True)
            receipt_hash = hashlib.sha256((prev_hash + ":" + payload_json).encode()).hexdigest()
            self._conn.execute(
                """
                INSERT INTO verdict_receipts
                (prev_hash, receipt_hash, authority_hex, commitment_hex, verdict, nonce_before, nonce_after, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prev_hash,
                    receipt_hash,
                    auth_hex,
                    rec.commitment.hex(),
                    verdict,
                    str(current_nonce),
                    str(next_nonce),
                    payload_json,
                ),
            )
            self._conn.execute("COMMIT")
            return {"receipt_hash": receipt_hash, "prev_hash": prev_hash, **payload}
        except Exception:
            self._conn.execute("ROLLBACK")
            raise
