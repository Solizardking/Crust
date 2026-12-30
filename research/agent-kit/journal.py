"""Durable transactional SQLite WAL journal with CAS nonce & budget reservation.

Provides:
- Atomic compare-and-swap (BEGIN IMMEDIATE) for nonce and budget reservation.
- Atomic refuse (refused proposals leave spent, reserved, and next_nonce unchanged).
- Reservation reconciliation (commit actual <= reserved, or release on execution fault).
- Crash/restart recovery with full receipt hash-chain verification and manifest/ELF pin checks.
- Consequential owner approval binding (exact intent/tx/amount/max_fee/accounts/expiry) with
  one-time consumption to prevent TOCTOU, duplicate, and stale approvals.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from manifest_validator import U64_MAX, canonical_bytes, is_u64, sha256_json


def compute_state_root(
    agent_id: str,
    manifest_sha256: str,
    constitution_elf_sha256: str,
    budget_limit: int,
    spent: int,
    reserved: int,
    next_nonce: int,
    last_intent_sha256: str | None,
) -> str:
    return sha256_json({
        "agent_id": agent_id,
        "manifest_sha256": manifest_sha256,
        "constitution_elf_sha256": constitution_elf_sha256,
        "budget_limit": budget_limit,
        "spent": spent,
        "reserved": reserved,
        "next_nonce": next_nonce,
        "last_intent_sha256": last_intent_sha256,
    })


class DurableJournal:
    """SQLite WAL-backed transactional journal; safe under concurrent threads/processes."""

    def __init__(self, db_path: Path):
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
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    agent_id TEXT NOT NULL,
                    owner_id TEXT NOT NULL,
                    manifest_sha256 TEXT NOT NULL,
                    constitution_source_sha256 TEXT NOT NULL,
                    constitution_elf_sha256 TEXT NOT NULL,
                    budget_limit INTEGER NOT NULL,
                    spent INTEGER NOT NULL,
                    reserved INTEGER NOT NULL,
                    next_nonce INTEGER NOT NULL,
                    last_intent_sha256 TEXT,
                    last_receipt_sha256 TEXT,
                    state_root TEXT NOT NULL,
                    invocation_counts_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reservations (
                    reservation_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    nonce INTEGER NOT NULL UNIQUE,
                    tool_name TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    bound_intent_sha256 TEXT NOT NULL,
                    expires_slot INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_slot INTEGER NOT NULL,
                    updated_slot INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY,
                    bound_intent_sha256 TEXT NOT NULL,
                    tx_digest TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    max_fee INTEGER NOT NULL,
                    accounts_json TEXT NOT NULL,
                    expires_slot INTEGER NOT NULL,
                    consumed INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS receipts (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    receipt_sha256 TEXT NOT NULL UNIQUE,
                    previous_receipt_sha256 TEXT,
                    idempotency_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    receipt_json TEXT NOT NULL
                );
                """
            )
        finally:
            conn.close()

    def initialize_agent(self, manifest: dict[str, Any]) -> dict[str, Any]:
        """Persist initial agent state once; idempotent if matching manifest already exists."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            if row is not None:
                if (
                    row["agent_id"] != manifest["agent_id"]
                    or row["manifest_sha256"] != manifest["manifest_sha256"]
                    or row["constitution_elf_sha256"] != manifest["constitution_elf_sha256"]
                ):
                    conn.execute("ROLLBACK")
                    raise ValueError("journal already initialized for a different agent/manifest/ELF")
                conn.execute("COMMIT")
                return dict(row)

            root = compute_state_root(
                manifest["agent_id"],
                manifest["manifest_sha256"],
                manifest["constitution_elf_sha256"],
                manifest["budget_limit"],
                0,
                0,
                0,
                None,
            )
            conn.execute(
                """
                INSERT INTO agent_state (
                    id, agent_id, owner_id, manifest_sha256, constitution_source_sha256,
                    constitution_elf_sha256, budget_limit, spent, reserved, next_nonce,
                    last_intent_sha256, last_receipt_sha256, state_root, invocation_counts_json
                ) VALUES (1, ?, ?, ?, ?, ?, ?, 0, 0, 0, NULL, NULL, ?, '{}')
                """,
                (
                    manifest["agent_id"],
                    manifest["owner_id"],
                    manifest["manifest_sha256"],
                    manifest["constitution_source_sha256"],
                    manifest["constitution_elf_sha256"],
                    manifest["budget_limit"],
                    root,
                ),
            )
            conn.execute("COMMIT")
            return self.get_state()
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get_state(self) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            if row is None:
                raise RuntimeError("journal not initialized")
            d = dict(row)
            d["invocation_counts"] = json.loads(d.pop("invocation_counts_json"))
            return d
        finally:
            conn.close()

    def register_owner_approval(
        self,
        approval_id: str,
        bound_intent_sha256: str,
        tx_digest: str,
        amount: int,
        max_fee: int,
        accounts: list[str],
        expires_slot: int,
    ) -> dict[str, Any]:
        """Register an explicit owner approval bound to exact transaction/intent parameters."""
        if not is_u64(amount) or not is_u64(max_fee) or not is_u64(expires_slot):
            raise ValueError("invalid u64 approval parameter")
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO approvals (
                    approval_id, bound_intent_sha256, tx_digest, amount, max_fee,
                    accounts_json, expires_slot, consumed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    approval_id,
                    bound_intent_sha256,
                    tx_digest,
                    amount,
                    max_fee,
                    json.dumps(accounts, sort_keys=True),
                    expires_slot,
                ),
            )
            conn.execute("COMMIT")
            return {
                "approval_id": approval_id,
                "bound_intent_sha256": bound_intent_sha256,
                "tx_digest": tx_digest,
                "amount": amount,
                "max_fee": max_fee,
                "accounts": accounts,
                "expires_slot": expires_slot,
            }
        except sqlite3.IntegrityError as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise ValueError(f"duplicate approval_id: {approval_id!r}") from exc
        finally:
            conn.close()

    def reserve_cas(
        self,
        tool_spec: dict[str, Any],
        nonce: int,
        amount: int,
        expires_slot: int,
        trusted_slot: int,
        idempotency_key: str,
        bound_intent_sha256: str,
        approval_id: str | None = None,
        approval_accounts: list[str] | None = None,
        approval_max_fee: int | None = None,
    ) -> dict[str, Any]:
        """Atomically evaluate and reserve budget + advance nonce via BEGIN IMMEDIATE CAS.

        Never mutates state on refusal. Returns dict with admitted=True/False,
        state_root_before, state_root_after, reservation_id (if admitted), reason.
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            st = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            if st is None:
                raise RuntimeError("journal not initialized")
            before_root = st["state_root"]
            counts = json.loads(st["invocation_counts_json"])

            def refuse(reason: str) -> dict[str, Any]:
                conn.execute("COMMIT")
                return {
                    "admitted": False,
                    "reason": reason,
                    "reservation_id": None,
                    "state_root_before": before_root,
                    "state_root_after": before_root,
                    "spent": st["spent"],
                    "reserved": st["reserved"],
                    "next_nonce": st["next_nonce"],
                }

            # Duplicate idempotency key check
            dup = conn.execute(
                "SELECT reservation_id FROM reservations WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if dup is not None:
                return refuse("duplicate idempotency_key")

            # Strict nonce CAS & no u64 wrap
            if nonce != st["next_nonce"]:
                return refuse(f"nonce mismatch: expected {st['next_nonce']}, got {nonce}")
            if st["next_nonce"] >= U64_MAX:
                return refuse("nonce at u64 max; wrap forbidden")

            # Trusted clock expiry check
            if trusted_slot > expires_slot:
                return refuse(f"proposal expired: trusted_slot {trusted_slot} > expires_slot {expires_slot}")

            # Amount and remaining unreserved budget check
            if amount <= 0:
                return refuse("amount must be positive")
            if amount > tool_spec["max_amount"]:
                return refuse("amount exceeds per-tool max_amount")
            if st["spent"] + st["reserved"] + amount > st["budget_limit"]:
                return refuse("insufficient remaining unreserved budget")

            # Per-tool invocation limit
            used_invocations = int(counts.get(tool_spec["name"], 0))
            if used_invocations >= tool_spec["max_invocations"]:
                return refuse("per-tool max_invocations exceeded")

            # Consequential tool requires bound, unconsumed, non-expired owner approval (TOCTOU-proof)
            if tool_spec.get("approval_required"):
                if not approval_id:
                    return refuse("consequential tool requires explicit owner approval_id")
                ap = conn.execute(
                    "SELECT * FROM approvals WHERE approval_id = ?",
                    (approval_id,),
                ).fetchone()
                if ap is None:
                    return refuse("unknown approval_id")
                if ap["consumed"]:
                    return refuse("approval already consumed (duplicate use rejected)")
                if trusted_slot > ap["expires_slot"]:
                    return refuse("owner approval expired (stale approval rejected)")
                if ap["bound_intent_sha256"] != bound_intent_sha256:
                    return refuse("approval bound_intent_sha256 mismatch (TOCTOU rejected)")
                if ap["amount"] != amount:
                    return refuse("approval amount mismatch (TOCTOU rejected)")
                if approval_max_fee is not None and ap["max_fee"] != approval_max_fee:
                    return refuse("approval max_fee mismatch")
                if approval_accounts is not None and ap["accounts_json"] != json.dumps(approval_accounts, sort_keys=True):
                    return refuse("approval accounts mismatch")
                conn.execute("UPDATE approvals SET consumed = 1 WHERE approval_id = ?", (approval_id,))

            new_reserved = st["reserved"] + amount
            new_nonce = st["next_nonce"] + 1
            counts[tool_spec["name"]] = used_invocations + 1
            after_root = compute_state_root(
                st["agent_id"],
                st["manifest_sha256"],
                st["constitution_elf_sha256"],
                st["budget_limit"],
                st["spent"],
                new_reserved,
                new_nonce,
                bound_intent_sha256,
            )
            res_id = hashlib.sha256(f"{st['agent_id']}:{nonce}:{idempotency_key}".encode("utf-8")).hexdigest()[:24]
            conn.execute(
                """
                INSERT INTO reservations (
                    reservation_id, idempotency_key, nonce, tool_name, amount,
                    bound_intent_sha256, expires_slot, status, created_slot, updated_slot
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'reserved', ?, ?)
                """,
                (
                    res_id,
                    idempotency_key,
                    nonce,
                    tool_spec["name"],
                    amount,
                    bound_intent_sha256,
                    expires_slot,
                    trusted_slot,
                    trusted_slot,
                ),
            )
            conn.execute(
                """
                UPDATE agent_state
                SET reserved = ?, next_nonce = ?, last_intent_sha256 = ?,
                    state_root = ?, invocation_counts_json = ?
                WHERE id = 1
                """,
                (new_reserved, new_nonce, bound_intent_sha256, after_root, json.dumps(counts, sort_keys=True)),
            )
            conn.execute("COMMIT")
            return {
                "admitted": True,
                "reason": None,
                "reservation_id": res_id,
                "state_root_before": before_root,
                "state_root_after": after_root,
                "spent": st["spent"],
                "reserved": new_reserved,
                "next_nonce": new_nonce,
            }
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def reconcile_commit(self, reservation_id: str, actual_amount: int, trusted_slot: int) -> dict[str, Any]:
        """Settle a reserved action into spent (actual_amount <= reserved amount)."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            st = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            res = conn.execute("SELECT * FROM reservations WHERE reservation_id = ?", (reservation_id,)).fetchone()
            if res is None or res["status"] != "reserved":
                raise ValueError(f"reservation {reservation_id!r} not in reserved state")
            if actual_amount < 0 or actual_amount > res["amount"]:
                raise ValueError("actual_amount exceeds reservation")
            new_spent = st["spent"] + actual_amount
            new_reserved = st["reserved"] - res["amount"]
            if new_spent + new_reserved > st["budget_limit"]:
                raise RuntimeError("invariant violation on commit")
            after_root = compute_state_root(
                st["agent_id"],
                st["manifest_sha256"],
                st["constitution_elf_sha256"],
                st["budget_limit"],
                new_spent,
                new_reserved,
                st["next_nonce"],
                st["last_intent_sha256"],
            )
            conn.execute(
                "UPDATE reservations SET status = 'committed', updated_slot = ? WHERE reservation_id = ?",
                (trusted_slot, reservation_id),
            )
            conn.execute(
                "UPDATE agent_state SET spent = ?, reserved = ?, state_root = ? WHERE id = 1",
                (new_spent, new_reserved, after_root),
            )
            conn.execute("COMMIT")
            return {"spent": new_spent, "reserved": new_reserved, "state_root": after_root}
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def reconcile_release(self, reservation_id: str, trusted_slot: int) -> dict[str, Any]:
        """Release a reserved action after execution fault without incrementing spent."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            st = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            res = conn.execute("SELECT * FROM reservations WHERE reservation_id = ?", (reservation_id,)).fetchone()
            if res is None or res["status"] != "reserved":
                raise ValueError(f"reservation {reservation_id!r} not in reserved state")
            new_reserved = st["reserved"] - res["amount"]
            after_root = compute_state_root(
                st["agent_id"],
                st["manifest_sha256"],
                st["constitution_elf_sha256"],
                st["budget_limit"],
                st["spent"],
                new_reserved,
                st["next_nonce"],
                st["last_intent_sha256"],
            )
            conn.execute(
                "UPDATE reservations SET status = 'released', updated_slot = ? WHERE reservation_id = ?",
                (trusted_slot, reservation_id),
            )
            conn.execute(
                "UPDATE agent_state SET reserved = ?, state_root = ? WHERE id = 1",
                (new_reserved, after_root),
            )
            conn.execute("COMMIT")
            return {"spent": st["spent"], "reserved": new_reserved, "state_root": after_root}
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def append_receipt(self, receipt_body: dict[str, Any]) -> dict[str, Any]:
        """Atomically chain and persist a canonical v2 receipt."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            st = conn.execute("SELECT last_receipt_sha256 FROM agent_state WHERE id = 1").fetchone()
            prev_sha = st["last_receipt_sha256"] if st else None
            record = dict(receipt_body)
            record["previous_receipt_sha256"] = prev_sha
            record.pop("receipt_sha256", None)
            record["receipt_sha256"] = sha256_json(record)
            conn.execute(
                """
                INSERT INTO receipts (receipt_sha256, previous_receipt_sha256, idempotency_key, status, receipt_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record["receipt_sha256"],
                    prev_sha,
                    record["idempotency_key"],
                    record["status"],
                    canonical_bytes(record).decode("utf-8"),
                ),
            )
            conn.execute(
                "UPDATE agent_state SET last_receipt_sha256 = ? WHERE id = 1",
                (record["receipt_sha256"],),
            )
            conn.execute("COMMIT")
            return record
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def list_receipts(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT receipt_json FROM receipts ORDER BY seq ASC").fetchall()
            return [json.loads(r["receipt_json"]) for r in rows]
        finally:
            conn.close()

    def verify_integrity(self, manifest: dict[str, Any], expected_elf_sha256: str) -> dict[str, Any]:
        """Verify durable state, manifest/ELF pin, budget invariant, and full receipt hash chain."""
        issues: list[str] = []
        conn = self._connect()
        try:
            st = conn.execute("SELECT * FROM agent_state WHERE id = 1").fetchone()
            if st is None:
                return {"ok": False, "issues": ["journal not initialized"], "receipt_count": 0}
            if st["manifest_sha256"] != manifest["manifest_sha256"]:
                issues.append("journal manifest_sha256 does not match manifest")
            if st["constitution_elf_sha256"] != expected_elf_sha256:
                issues.append("journal constitution_elf_sha256 does not match compiled ELF")
            if st["spent"] + st["reserved"] > st["budget_limit"]:
                issues.append("budget invariant violated in journal state")
            expected_root = compute_state_root(
                st["agent_id"],
                st["manifest_sha256"],
                st["constitution_elf_sha256"],
                st["budget_limit"],
                st["spent"],
                st["reserved"],
                st["next_nonce"],
                st["last_intent_sha256"],
            )
            if st["state_root"] != expected_root:
                issues.append("journal state_root mismatch (state tampered)")

            rows = conn.execute("SELECT * FROM receipts ORDER BY seq ASC").fetchall()
            prev: str | None = None
            for row in rows:
                try:
                    rec = json.loads(row["receipt_json"])
                except ValueError:
                    issues.append(f"corrupt JSON in receipt seq={row['seq']}")
                    continue
                claimed = rec.get("receipt_sha256")
                body = {k: v for k, v in rec.items() if k != "receipt_sha256"}
                recomputed = sha256_json(body)
                if claimed != recomputed or claimed != row["receipt_sha256"]:
                    issues.append(f"receipt hash tampered at seq={row['seq']}")
                if rec.get("previous_receipt_sha256") != prev or row["previous_receipt_sha256"] != prev:
                    issues.append(f"receipt chain broken at seq={row['seq']}")
                prev = claimed
            if prev != st["last_receipt_sha256"]:
                issues.append("agent_state last_receipt_sha256 does not match latest receipt")

            open_res = conn.execute("SELECT reservation_id FROM reservations WHERE status = 'reserved'").fetchall()
            return {
                "ok": len(issues) == 0,
                "issues": issues,
                "receipt_count": len(rows),
                "open_reservations": [r["reservation_id"] for r in open_res],
                "next_nonce": st["next_nonce"],
                "spent": st["spent"],
                "reserved": st["reserved"],
                "budget_limit": st["budget_limit"],
            }
        finally:
            conn.close()
