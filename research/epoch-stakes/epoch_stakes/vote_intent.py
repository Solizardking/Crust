"""S3 Offline unsigned vote-intent generator & durable WAL safety.

STRICTLY OFFLINE AND UNSIGNED.
Produces unsigned vote-intent test vectors only. Never signs, never holds real
validator keys, and never authorizes live voting.

Models:
  - TowerBFT doubling lockouts (2^confirmation_count) and root progression (depth 31)
  - Fork ancestry verification against current root & locked-out slots
  - Duplicate vote & equivocation prevention (conflicting slot/hash or lockout breach)
  - Epoch turnover binding to verified epoch-stake snapshot digest
  - Durable hash-chained write-ahead log (WAL) with fsync and fail-closed restart
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .schema import SCHEMA_VERSION, VerificationEnvelope, canonical_json, sha256_hex

MAX_LOCKOUT_HISTORY = 31
WAL_GENESIS_HASH = "0" * 64


class WALCorruptionError(RuntimeError):
    """Raised when the durable WAL is truncated, corrupted, or has a broken hash chain."""


@dataclass(frozen=True)
class TowerLockout:
    slot: int
    confirmation_count: int
    bank_hash: str

    @property
    def lockout_slots(self) -> int:
        return 1 << self.confirmation_count

    @property
    def expiration_slot(self) -> int:
        return self.slot + self.lockout_slots

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "confirmation_count": self.confirmation_count,
            "bank_hash": self.bank_hash,
            "expiration_slot": self.expiration_slot,
        }


@dataclass(frozen=True)
class UnsignedVoteIntent:
    ok: bool
    schema_version: str
    cluster_genesis: str
    epoch: int
    snapshot_digest: str
    slot: int
    bank_hash: str
    root_slot: int | None
    tower_depth: int
    intent_digest: str
    errors: tuple[str, ...]
    unsigned_only: bool = True
    authorization: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "schema_version": self.schema_version,
            "cluster_genesis": self.cluster_genesis,
            "epoch": self.epoch,
            "snapshot_digest": self.snapshot_digest,
            "slot": self.slot,
            "bank_hash": self.bank_hash,
            "root_slot": self.root_slot,
            "tower_depth": self.tower_depth,
            "intent_digest": self.intent_digest,
            "errors": list(self.errors),
            "unsigned_only": True,
            "authorization": False,
        }


class DurableVoteIntentWAL:
    """Hash-chained append-only WAL with fsync and fail-closed corruption detection."""

    def __init__(self, path: Path, *, expected_tip: str | None = None) -> None:
        """`expected_tip`: the `tip_hash` that was kept somewhere else. Whole records missing from the
        end leave a chain that is right in itself, so nothing in this file alone can show that."""
        self.path = Path(path)
        self._tip_hash = WAL_GENESIS_HASH
        self._records: list[dict[str, Any]] = []
        if self.path.exists():
            self._recover_or_fail_closed()
        if expected_tip is not None and self._tip_hash != expected_tip:
            raise WALCorruptionError("WAL does not end at the expected tip: records are missing or were added")

    def _recover_or_fail_closed(self) -> None:
        raw = self.path.read_text(encoding="utf-8")
        if raw and not raw.endswith("\n"):
            raise WALCorruptionError("torn last WAL record: it has no line end")
        prev = WAL_GENESIS_HASH
        loaded: list[dict[str, Any]] = []
        for lineno, line in enumerate(raw.splitlines(), start=1):
            if not line.strip():
                raise WALCorruptionError(f"blank/corrupted line at WAL line {lineno}")
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise WALCorruptionError(f"truncated/invalid JSON at WAL line {lineno}: {exc}") from exc
            if not isinstance(rec, dict) or "prev_hash" not in rec or "record_hash" not in rec or "payload" not in rec:
                raise WALCorruptionError(f"missing WAL envelope fields at line {lineno}")
            if rec["prev_hash"] != prev:
                raise WALCorruptionError(f"hash chain broken at WAL line {lineno}")
            expected = sha256_hex(
                canonical_json({"prev_hash": rec["prev_hash"], "payload": rec["payload"]}).encode("utf-8")
            )
            if rec["record_hash"] != expected:
                raise WALCorruptionError(f"checksum mismatch at WAL line {lineno}")
            prev = expected
            loaded.append(rec["payload"])
        self._tip_hash = prev
        self._records = loaded

    def append(self, payload: dict[str, Any]) -> str:
        rec_hash = sha256_hex(
            canonical_json({"prev_hash": self._tip_hash, "payload": payload}).encode("utf-8")
        )
        envelope = {
            "prev_hash": self._tip_hash,
            "record_hash": rec_hash,
            "payload": payload,
        }
        line = canonical_json(envelope) + "\n"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.path.exists()
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
        if new:  # the name of a new file is durable only once its directory is
            directory = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        self._tip_hash = rec_hash
        self._records.append(payload)
        return rec_hash

    @property
    def records(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._records)

    @property
    def tip_hash(self) -> str:
        return self._tip_hash


class OfflineVoteIntentEngine:
    """Offline TowerBFT safety state machine emitting unsigned vote-intent vectors."""

    def __init__(self, *, cluster_genesis: str, wal_path: Path, expected_tip: str | None = None) -> None:
        self.cluster_genesis = cluster_genesis
        self.wal = DurableVoteIntentWAL(wal_path, expected_tip=expected_tip)
        self.root_slot: int | None = None
        self.tower: list[TowerLockout] = []
        self.voted_slots: dict[int, str] = {}  # slot -> bank_hash (equivocation table)
        self.last_epoch: int | None = None
        self.seen_intents: set[str] = set()
        self._replay_wal()

    def _replay_wal(self) -> None:
        for rec in self.wal.records:
            if rec.get("cluster_genesis") != self.cluster_genesis:
                raise WALCorruptionError("WAL cluster_genesis mismatch on restart")
            if rec.get("root_slot") != self.root_slot:
                raise WALCorruptionError("WAL was written under another tower rule: its root differs")
            slot = int(rec["slot"])
            bhash = str(rec["bank_hash"])
            epoch = int(rec["epoch"])
            intent_digest = str(rec["intent_digest"])
            self.voted_slots[slot] = bhash
            self.seen_intents.add(intent_digest)
            self.last_epoch = epoch
            self._apply_tower_vote(slot, bhash)

    def _apply_tower_vote(self, slot: int, bank_hash: str) -> None:
        """The same steps in the same order as `process_next_vote_slot` of solana-vote-program 4.5.2."""
        # Pop expired lockouts (strictly expired: expiration_slot < slot).
        while self.tower and self.tower[-1].expiration_slot < slot:
            self.tower.pop()
        if len(self.tower) == MAX_LOCKOUT_HISTORY:
            self.root_slot = self.tower.pop(0).slot
        self.tower.append(TowerLockout(slot=slot, confirmation_count=1, bank_hash=bank_hash))
        # A vote gains a confirmation only when more votes stand on it than ever before: after some
        # votes on top have expired, the next ones first have to replace them.
        depth = len(self.tower)
        self.tower = [
            replace(entry, confirmation_count=entry.confirmation_count + 1)
            if depth > i + entry.confirmation_count
            else entry
            for i, entry in enumerate(self.tower)
        ]

    def propose_vote_intent(
        self,
        *,
        snapshot_envelope: VerificationEnvelope,
        slot: int,
        bank_hash: str,
        ancestors: set[int],
    ) -> UnsignedVoteIntent:
        """Validate safety rules and durably record an UNSIGNED vote intent if safe."""
        errors: list[str] = []

        if (
            not snapshot_envelope.valid
            or snapshot_envelope.snapshot is None
            or snapshot_envelope.digest is None
            or snapshot_envelope.snapshot.count == 0
        ):
            errors.append("unqualified or empty epoch-stakes snapshot")
            return self._refuse(0, "", slot, bank_hash, errors)

        epoch = snapshot_envelope.snapshot.epoch
        digest = snapshot_envelope.digest.digest_sha256

        if snapshot_envelope.digest.cluster_genesis != self.cluster_genesis:
            errors.append("cluster_genesis mismatch between engine and snapshot")

        if self.last_epoch is not None and epoch < self.last_epoch:
            errors.append(f"stale epoch turnover refused: {epoch} < {self.last_epoch}")

        if slot < 0 or not bank_hash:
            errors.append("invalid slot or empty bank_hash")

        # 1. Equivocation / duplicate vote refusal.
        if slot in self.voted_slots:
            if self.voted_slots[slot] != bank_hash:
                errors.append(f"equivocation refused at slot {slot}: conflicting bank_hash")
            else:
                errors.append(f"duplicate vote refused at slot {slot}")

        if self.tower and slot <= self.tower[-1].slot:
            errors.append(f"non-monotonic vote slot refused: {slot} <= last voted {self.tower[-1].slot}")

        # 2. Root ancestry check.
        if self.root_slot is not None and self.root_slot not in ancestors:
            errors.append(f"fork choice refused: root slot {self.root_slot} is not an ancestor of {slot}")

        # 3. Lockout check: any unexpired vote in the tower must be an ancestor of the new slot.
        for entry in self.tower:
            if entry.expiration_slot >= slot and entry.slot not in ancestors:
                errors.append(
                    f"lockout violation refused: slot {entry.slot} (locked until {entry.expiration_slot}) "
                    f"is not an ancestor of {slot}"
                )

        intent_digest = sha256_hex(
            canonical_json(
                {
                    "cluster_genesis": self.cluster_genesis,
                    "epoch": epoch,
                    "snapshot_digest": digest,
                    "slot": slot,
                    "bank_hash": bank_hash,
                    "root_slot": self.root_slot,
                }
            ).encode("utf-8")
        )
        if intent_digest in self.seen_intents:
            errors.append("replay refused: intent_digest already recorded in WAL")

        if errors:
            return self._refuse(epoch, digest, slot, bank_hash, errors)

        # Persist to durable WAL BEFORE mutating in-memory tower state (write-ahead).
        self.wal.append(
            {
                "cluster_genesis": self.cluster_genesis,
                "epoch": epoch,
                "snapshot_digest": digest,
                "slot": slot,
                "bank_hash": bank_hash,
                "root_slot": self.root_slot,
                "intent_digest": intent_digest,
                "unsigned_only": True,
                "authorization": False,
            }
        )
        self.voted_slots[slot] = bank_hash
        self.seen_intents.add(intent_digest)
        self.last_epoch = epoch
        self._apply_tower_vote(slot, bank_hash)

        return UnsignedVoteIntent(
            ok=True,
            schema_version=SCHEMA_VERSION,
            cluster_genesis=self.cluster_genesis,
            epoch=epoch,
            snapshot_digest=digest,
            slot=slot,
            bank_hash=bank_hash,
            root_slot=self.root_slot,
            tower_depth=len(self.tower),
            intent_digest=intent_digest,
            errors=(),
            unsigned_only=True,
            authorization=False,
        )

    def _refuse(
        self, epoch: int, digest: str, slot: int, bank_hash: str, errors: list[str]
    ) -> UnsignedVoteIntent:
        return UnsignedVoteIntent(
            ok=False,
            schema_version=SCHEMA_VERSION,
            cluster_genesis=self.cluster_genesis,
            epoch=epoch,
            snapshot_digest=digest,
            slot=slot,
            bank_hash=bank_hash,
            root_slot=self.root_slot,
            tower_depth=len(self.tower),
            intent_digest="",
            errors=tuple(errors),
            unsigned_only=True,
            authorization=False,
        )
