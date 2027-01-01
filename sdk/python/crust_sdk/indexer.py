"""Offline, bounded read-only block and transaction index. No RPC or signing.

Commitment is reported by the capture, not established by this index.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Literal

from compiler import interp
from .app import address_bytes

MAX = (1 << 64) - 1
ROOT = Path(__file__).resolve().parents[3]
RULES = ROOT / "research/lean-indexer/rules.crust"
Commitment = Literal["confirmed-local", "finalized-reported-fixture"]


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def u64(value: int) -> None:
    if type(value) is not int or not 0 <= value <= MAX:
        raise ValueError("not u64")


def hexbytes(value: str, size: int) -> None:
    if not isinstance(value, str) or len(value) != size * 2 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid canonical hex")


@dataclass(frozen=True)
class Transaction:
    signature: str  # first wire signature, hex (identity only)
    wire_sha256: str
    version: str


@dataclass(frozen=True)
class Block:
    slot: int
    blockhash: str
    parent_slot: int | None
    previous_blockhash: str | None
    transactions: tuple[Transaction, ...]


@dataclass(frozen=True)
class Scope:
    genesis: str
    commitment: Commitment
    slots: tuple[int, ...]
    counts: tuple[int, ...]
    source_sha256: str
    anchor_slot: int | None = None
    anchor_hash: str | None = None


class Index:
    def __init__(self, scope: Scope, blocks: tuple[Block, ...]):
        source = RULES.read_text()
        rules = interp.load_module(source)
        address_bytes(scope.genesis)
        hexbytes(scope.source_sha256, 32)
        if scope.commitment not in ("confirmed-local", "finalized-reported-fixture"):
            raise ValueError("unsupported commitment")
        if type(scope.slots) is not tuple or type(scope.counts) is not tuple:
            raise ValueError("immutable scope required")
        if not 0 < len(scope.slots) <= 4096 or len(scope.slots) != len(scope.counts):
            raise ValueError("invalid scope")
        for slot in scope.slots:
            u64(slot)
        if tuple(sorted(set(scope.slots))) != scope.slots:
            raise ValueError("slot order or duplicate")
        for count in scope.counts:
            u64(count)
            if count > 65535:
                raise ValueError("transaction cap")
        if sum(scope.counts) > 100000:
            raise ValueError("transaction scope cap")
        strict = scope.commitment == "finalized-reported-fixture"
        if strict:
            u64(scope.anchor_slot)
            address_bytes(scope.anchor_hash)
        elif scope.anchor_slot is not None or scope.anchor_hash is not None:
            raise ValueError("unsupported parent evidence")
        if len(blocks) > 8192:
            raise ValueError("block input cap")
        indexed: dict[int, Block] = {}
        for block in blocks:
            u64(block.slot)
            address_bytes(block.blockhash)
            if type(block.transactions) is not tuple:
                raise ValueError("transaction list must be immutable")
            if block.slot in indexed:
                if block != indexed[block.slot]:
                    raise ValueError("slot disagreement")
                continue  # byte-equivalent duplicate is idempotent
            indexed[block.slot] = block
        if tuple(sorted(indexed)) != scope.slots:
            raise ValueError("scope incomplete or extra")
        txkeys: dict[str, tuple[int, int]] = {}
        prev_slot, prev_hash = scope.anchor_slot, scope.anchor_hash
        ordered = tuple(indexed[slot] for slot in scope.slots)
        for block, count in zip(ordered, scope.counts, strict=True):
            if len(block.transactions) != count:
                raise ValueError("transaction count mismatch")
            if strict:
                u64(block.parent_slot)
                address_bytes(block.previous_blockhash)
                if block.parent_slot != prev_slot or block.previous_blockhash != prev_hash:
                    raise ValueError("parent disagreement")
            elif block.parent_slot is not None or block.previous_blockhash is not None:
                raise ValueError("unsupported parent evidence")
            if prev_slot is not None:
                if interp.call(rules, "require_next", prev_slot, block.slot) != block.slot - prev_slot:
                    raise ValueError("Crust next-slot mismatch")
            prev_slot, prev_hash = block.slot, block.blockhash
            ordinal = 0
            for tx in block.transactions:
                hexbytes(tx.signature, 64)
                hexbytes(tx.wire_sha256, 32)
                if tx.version not in ("legacy", "0", "1"):
                    raise ValueError("unsupported transaction version")
                if tx.signature in txkeys:
                    raise ValueError("repeat transaction signature in captured scope")
                txkeys[tx.signature] = (block.slot, ordinal)
                ordinal = interp.call(rules, "next_ordinal", ordinal, count)
            if ordinal != count:
                raise ValueError("Crust ordinal mismatch")
        self._scope = scope
        self._blocks = ordered
        self._by_slot = indexed
        self._txkeys = txkeys
        self._receipt = {
            "schema": "crust/lean-index/v1",
            "scope_sha256": digest(asdict(scope)),
            "declared_source_sha256": scope.source_sha256,
            "rules_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "index_sha256": digest({"scope": asdict(scope), "blocks": [asdict(b) for b in ordered]}),
            "genesis": scope.genesis,
            "commitment_reported": scope.commitment,
            "included_transactions": sum(scope.counts),
            "blocks": len(ordered),
            "reported_parent_links_checked": strict,
            "complete_relative_to_declared_capture": True,
            "consensus_verified": False,
            "independent_execution_verified": False,
            "lean_executable_refinement_verified": False,
        }

    def block(self, slot: int) -> Block | None:
        u64(slot)
        return self._by_slot.get(slot)

    def transaction(self, signature: str) -> tuple[int, int, Transaction] | None:
        hexbytes(signature, 64)
        position = self._txkeys.get(signature)
        if position is None:
            return None
        slot, ordinal = position
        return slot, ordinal, self._by_slot[slot].transactions[ordinal]

    def receipt(self) -> dict:
        return dict(self._receipt)

