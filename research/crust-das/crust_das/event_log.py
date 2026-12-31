"""Durable append-only raw event log with SHA-256 hash chaining and corruption detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .schema import (
    AccountChangeEvent,
    GapMarker,
    SchemaError,
    canonical_json_bytes,
    sha256_hex,
)

GENESIS_CHAIN_HASH = "0" * 64


class JournalCorruptionError(RuntimeError):
    """Raised when the append-only raw event log fails hash-chain or parse verification."""


class AppendOnlyEventLog:
    """Append-only JSONL journal for raw account-change events and gap markers."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0
        self._last_hash = GENESIS_CHAIN_HASH
        if self.path.exists():
            self._verify_and_scan()

    @property
    def offset(self) -> int:
        return self._seq

    @property
    def tip_hash(self) -> str:
        return self._last_hash

    def _verify_and_scan(self) -> None:
        prev = GENESIS_CHAIN_HASH
        seq = 0
        with self.path.open("rb") as f:
            for line_no, raw_line in enumerate(f, start=1):
                if not raw_line.endswith(b"\n"):
                    raise JournalCorruptionError(f"truncated trailing journal line {line_no} (missing newline)")
                try:
                    rec = json.loads(raw_line.decode("utf-8"))
                except Exception as exc:
                    raise JournalCorruptionError(f"corrupt JSON at journal line {line_no}: {exc}") from exc
                if not isinstance(rec, dict):
                    raise JournalCorruptionError(f"journal line {line_no} is not an object")
                if rec.get("seq") != seq:
                    raise JournalCorruptionError(f"journal sequence mismatch at line {line_no}: {rec.get('seq')} != {seq}")
                if rec.get("prev_hash") != prev:
                    raise JournalCorruptionError(f"journal chain broken at line {line_no}")
                kind = rec.get("kind")
                payload = rec.get("payload")
                if kind not in ("event", "gap"):
                    raise JournalCorruptionError(f"unknown journal record kind at line {line_no}: {kind!r}")
                expected_hash = sha256_hex(
                    canonical_json_bytes({"seq": seq, "prev_hash": prev, "kind": kind, "payload": payload})
                )
                if rec.get("entry_hash") != expected_hash:
                    raise JournalCorruptionError(f"entry_hash mismatch at line {line_no}")
                # Also validate schema strictly
                try:
                    if kind == "event":
                        AccountChangeEvent.from_dict(payload)
                    else:
                        GapMarker(**payload)
                except Exception as exc:
                    raise JournalCorruptionError(f"invalid payload at line {line_no}: {exc}") from exc
                prev = expected_hash
                seq += 1
        self._seq = seq
        self._last_hash = prev

    def _append_record(self, kind: str, payload: dict[str, Any]) -> int:
        seq = self._seq
        prev = self._last_hash
        entry_hash = sha256_hex(
            canonical_json_bytes({"seq": seq, "prev_hash": prev, "kind": kind, "payload": payload})
        )
        rec = {
            "seq": seq,
            "prev_hash": prev,
            "kind": kind,
            "payload": payload,
            "entry_hash": entry_hash,
        }
        line = canonical_json_bytes(rec) + b"\n"
        with self.path.open("ab") as f:
            start = f.tell()
            try:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
            except OSError:  # a half-written line would make the whole journal unreadable
                os.truncate(self.path, start)
                raise
        self._seq = seq + 1
        self._last_hash = entry_hash
        return seq

    def append_event(self, event: AccountChangeEvent) -> int:
        if not isinstance(event, AccountChangeEvent):
            raise SchemaError("append_event requires AccountChangeEvent")
        return self._append_record("event", event.to_dict())

    def append_gap(self, from_slot: int, to_slot: int, reason: str) -> GapMarker:
        gap = GapMarker(from_slot=from_slot, to_slot=to_slot, reason=reason, detected_at_seq=self._seq)
        self._append_record("gap", gap.to_dict())
        return gap

    def iter_records(self) -> list[tuple[int, str, AccountChangeEvent | GapMarker]]:
        """Read and verify all records from the append-only log."""
        out: list[tuple[int, str, AccountChangeEvent | GapMarker]] = []
        if not self.path.exists():  # nothing written yet
            return out
        self._verify_and_scan()
        with self.path.open("rb") as f:
            for raw_line in f:
                rec = json.loads(raw_line.decode("utf-8"))
                seq = rec["seq"]
                kind = rec["kind"]
                if kind == "event":
                    out.append((seq, kind, AccountChangeEvent.from_dict(rec["payload"])))
                else:
                    out.append((seq, kind, GapMarker(**rec["payload"])))
        return out
