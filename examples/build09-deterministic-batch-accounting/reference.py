"""Independent integer reference for BUILD-09 deterministic batch accounting.

Implements exact arbitrary-precision Python integer arithmetic with explicit u64
range enforcement and error codes matching batch_accounting.idl.json (6000-6021).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

U64_MAX = (1 << 64) - 1
MAX_ITEMS_LIMIT = 1024
BPS_DENOMINATOR = 10000


class BatchAccountingError(Exception):
    """Raised when a batch accounting precondition or u64 bound fails."""

    def __init__(self, code: int | None, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _require_u64(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BatchAccountingError(None, f"{name} must be an integer")
    if value < 0 or value > U64_MAX:
        raise BatchAccountingError(None, f"{name} out of u64 bounds: {value}")
    return value


def _require_cond(cond: bool, code: int, message: str) -> None:
    if not cond:
        raise BatchAccountingError(code, message)


@dataclass
class BatchLedgerReference:
    """Reference state machine mirroring BatchLedger in batch_accounting.crust."""

    authority: str = ""
    batch_id: int = 0
    max_items: int = 0
    max_gross: int = 0
    fee_bps: int = 0
    item_count: int = 0
    credit_count: int = 0
    debit_count: int = 0
    gross_total: int = 0
    credit_gross: int = 0
    debit_gross: int = 0
    fee_total: int = 0
    net_total: int = 0
    status: int = 0
    initialized: bool = False

    def open_batch(
        self,
        authority: str,
        batch_id: int,
        max_items: int,
        max_gross: int,
        fee_bps: int,
    ) -> dict[str, int | str]:
        if self.initialized:
            raise BatchAccountingError(None, "batch ledger already initialized")
        batch_id = _require_u64(batch_id, "batch_id")
        max_items = _require_u64(max_items, "max_items")
        max_gross = _require_u64(max_gross, "max_gross")
        fee_bps = _require_u64(fee_bps, "fee_bps")

        _require_cond(batch_id > 0, 6000, "required: batch_id > 0")
        _require_cond(1 <= max_items <= MAX_ITEMS_LIMIT, 6001, "required: max_items >= 1 && max_items <= 1024")
        _require_cond(max_gross >= 1, 6002, "required: max_gross >= 1")
        _require_cond(fee_bps <= BPS_DENOMINATOR, 6003, "required: fee_bps <= 10000")

        self.authority = authority
        self.batch_id = batch_id
        self.max_items = max_items
        self.max_gross = max_gross
        self.fee_bps = fee_bps
        self.item_count = 0
        self.credit_count = 0
        self.debit_count = 0
        self.gross_total = 0
        self.credit_gross = 0
        self.debit_gross = 0
        self.fee_total = 0
        self.net_total = 0
        self.status = 0
        self.initialized = True
        return self.state_dict()

    def record_credit(self, authority: str, seq: int, gross: int) -> dict[str, int | str]:
        if not self.initialized:
            raise BatchAccountingError(None, "batch ledger not initialized")
        seq = _require_u64(seq, "seq")
        gross = _require_u64(gross, "gross")

        _require_cond(authority == self.authority, 6004, "required: authority == ledger.authority")
        _require_cond(self.status == 0, 6005, "required: ledger.status == 0")
        _require_cond(self.item_count < self.max_items, 6006, "required: ledger.item_count < ledger.max_items")
        _require_cond(seq == self.item_count + 1, 6007, "required: seq == ledger.item_count + 1")
        _require_cond(gross > 0, 6008, "required: gross > 0")
        _require_cond(
            gross <= self.max_gross - self.gross_total,
            6009,
            "required: gross <= ledger.max_gross - ledger.gross_total",
        )

        fee = (gross * self.fee_bps) // BPS_DENOMINATOR
        net = gross - fee
        assert fee + net == gross

        self.item_count += 1
        self.credit_count += 1
        self.credit_gross += gross
        self.gross_total += gross
        self.fee_total += fee
        self.net_total += net
        self._assert_invariants()
        return self.state_dict()

    def record_debit(self, authority: str, seq: int, gross: int) -> dict[str, int | str]:
        if not self.initialized:
            raise BatchAccountingError(None, "batch ledger not initialized")
        seq = _require_u64(seq, "seq")
        gross = _require_u64(gross, "gross")

        _require_cond(authority == self.authority, 6010, "required: authority == ledger.authority")
        _require_cond(self.status == 0, 6011, "required: ledger.status == 0")
        _require_cond(self.item_count < self.max_items, 6012, "required: ledger.item_count < ledger.max_items")
        _require_cond(seq == self.item_count + 1, 6013, "required: seq == ledger.item_count + 1")
        _require_cond(gross > 0, 6014, "required: gross > 0")
        _require_cond(
            gross <= self.max_gross - self.gross_total,
            6015,
            "required: gross <= ledger.max_gross - ledger.gross_total",
        )

        fee = (gross * self.fee_bps) // BPS_DENOMINATOR
        net = gross - fee
        assert fee + net == gross

        self.item_count += 1
        self.debit_count += 1
        self.debit_gross += gross
        self.gross_total += gross
        self.fee_total += fee
        self.net_total += net
        self._assert_invariants()
        return self.state_dict()

    def seal_batch(
        self,
        authority: str,
        expected_items: int,
        expected_gross: int,
        expected_fee: int,
        expected_net: int,
    ) -> dict[str, int | str]:
        if not self.initialized:
            raise BatchAccountingError(None, "batch ledger not initialized")
        expected_items = _require_u64(expected_items, "expected_items")
        expected_gross = _require_u64(expected_gross, "expected_gross")
        expected_fee = _require_u64(expected_fee, "expected_fee")
        expected_net = _require_u64(expected_net, "expected_net")

        _require_cond(authority == self.authority, 6016, "required: authority == ledger.authority")
        _require_cond(self.status == 0, 6017, "required: ledger.status == 0")
        _require_cond(self.item_count == expected_items, 6018, "required: ledger.item_count == expected_items")
        _require_cond(self.gross_total == expected_gross, 6019, "required: ledger.gross_total == expected_gross")
        _require_cond(self.fee_total == expected_fee, 6020, "required: ledger.fee_total == expected_fee")
        _require_cond(self.net_total == expected_net, 6021, "required: ledger.net_total == expected_net")

        self.status = 1
        self._assert_invariants()
        return self.state_dict()

    def _assert_invariants(self) -> None:
        assert 1 <= self.max_items <= MAX_ITEMS_LIMIT
        assert 1 <= self.max_gross <= U64_MAX
        assert 0 <= self.fee_bps <= BPS_DENOMINATOR
        assert self.item_count == self.credit_count + self.debit_count
        assert self.item_count <= self.max_items
        assert self.gross_total == self.credit_gross + self.debit_gross
        assert self.gross_total <= self.max_gross
        assert self.fee_total + self.net_total == self.gross_total
        assert self.status in (0, 1)

    def state_dict(self) -> dict[str, int | str]:
        return {
            "batch_id": self.batch_id,
            "max_items": self.max_items,
            "max_gross": self.max_gross,
            "fee_bps": self.fee_bps,
            "item_count": self.item_count,
            "credit_count": self.credit_count,
            "debit_count": self.debit_count,
            "gross_total": self.gross_total,
            "credit_gross": self.credit_gross,
            "debit_gross": self.debit_gross,
            "fee_total": self.fee_total,
            "net_total": self.net_total,
            "status": self.status,
        }

    def canonical_digest(self) -> str:
        payload = json.dumps(self.state_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()
