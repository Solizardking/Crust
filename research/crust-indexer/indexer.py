"""Crust Lean Indexer (I0/I1): Canonical offline block/transaction index with SQLite WAL.

Schema: crust/chain-index/v1
Storage: Transactional SQLite WAL (single writer, durable checkpoint, atomic insert, rollback control).

Honest evidence boundaries:
- An index Merkle root is NOT Solana consensus.
- Commitment is reported by the capture, not verified as consensus finality.
- CV-STATE-01 local capture used confirmed commitment and omitted previousBlockhash
  (labeled confirmed-local, never finalized).
- Excluded simulation refusals (in_block=False) are never indexed as chain transactions.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Literal

from research.observer.wire import parse as parse_wire_tx

ROOT = Path(__file__).resolve().parents[2]
CV_STATE_01_DIR = ROOT / "research" / "cv_state_01" / "evidence"
CV_STATE_01_GENESIS = "3GQYoiRybvtYxREf95GzeJiVRWZBVViWxg2WMVmkmBjN"
CV_STATE_01_PINS = {
    "blocks.json": "a80a9c2af90a2590f0b73cc1e0efcb445beb5589728fb8e78ce63141c561cf17",
    "agave.json": "8188d471e6b31dd45575a8500acff5ff33af5190918b8ae002ed90069999f3fc",
}

SCHEMA_VERSION = "crust/chain-index/v1"
SUPPORTED_TX_VERSIONS = frozenset({"legacy", "v0"})
SUPPORTED_COMMITMENTS = frozenset({"confirmed-local", "finalized-reported-fixture"})
MAX_U64 = (1 << 64) - 1
BASE58_ALPHABET = frozenset("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")

Commitment = Literal["confirmed-local", "finalized-reported-fixture"]


def canonical_json(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def canonical_sha256(obj: object) -> str:
    return hashlib.sha256(canonical_json(obj)).hexdigest()


def validate_u64(val: object, field: str = "value") -> int:
    if type(val) is not int or not (0 <= val <= MAX_U64):
        raise ValueError(f"{field} must be u64 integer.")
    return val


def validate_b58(val: object, field: str = "pubkey") -> str:
    if type(val) is not str or not (32 <= len(val) <= 48) or any(c not in BASE58_ALPHABET for c in val):
        raise ValueError(f"Invalid Base58 {field}.")
    return val


def validate_hex(val: object, num_bytes: int, field: str = "hex") -> str:
    if type(val) is not str or len(val) != num_bytes * 2 or any(c not in "0123456789abcdef" for c in val):
        raise ValueError(f"Invalid canonical lowercase hex for {field} (expected {num_bytes} bytes).")
    return val


def compute_merkle_root(leaves: list[str]) -> str:
    """Deterministic binary SHA-256 Merkle root over canonical leaf hashes."""
    if not leaves:
        return hashlib.sha256(b"crust/chain-index/v1:empty").hexdigest()
    level = list(leaves)
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(hashlib.sha256(f"node:{left}:{right}".encode("ascii")).hexdigest())
        level = nxt
    return level[0]


def build_merkle_proof(leaves: list[str], index: int) -> list[dict]:
    if not (0 <= index < len(leaves)):
        raise ValueError("Leaf index out of bounds.")
    proof = []
    level = list(leaves)
    idx = index
    while len(level) > 1:
        is_right = (idx % 2 == 1)
        sibling_idx = idx - 1 if is_right else (idx + 1 if idx + 1 < len(level) else idx)
        proof.append({
            "position": "left" if is_right else "right",
            "hash": level[sibling_idx],
        })
        nxt = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            nxt.append(hashlib.sha256(f"node:{left}:{right}".encode("ascii")).hexdigest())
        level = nxt
        idx //= 2
    return proof


def verify_merkle_proof(leaf_hash: str, proof: list[dict], expected_root: str) -> bool:
    cur = leaf_hash
    for step in proof:
        sib = step["hash"]
        if step["position"] == "left":
            cur = hashlib.sha256(f"node:{sib}:{cur}".encode("ascii")).hexdigest()
        elif step["position"] == "right":
            cur = hashlib.sha256(f"node:{cur}:{sib}".encode("ascii")).hexdigest()
        else:
            return False
    return cur == expected_root


@dataclass(frozen=True)
class IndexedTx:
    signature: str          # 64-byte canonical lowercase hex
    ordinal: int            # 0-based position in block
    wire_sha256: str        # 32-byte canonical lowercase hex
    version: str            # "legacy" or "v0"
    program_ids: tuple[str, ...] = ()
    in_block: bool = True

    def canonical_dict(self) -> dict:
        return {
            "signature": self.signature,
            "ordinal": self.ordinal,
            "wire_sha256": self.wire_sha256,
            "version": self.version,
            "program_ids": list(self.program_ids),
        }

    def leaf_hash(self) -> str:
        return canonical_sha256(self.canonical_dict())


@dataclass(frozen=True)
class IndexedBlock:
    genesis: str
    slot: int
    blockhash: str
    parent_slot: int | None
    previous_blockhash: str | None
    transactions: tuple[IndexedTx, ...]

    def canonical_dict(self) -> dict:
        return {
            "genesis": self.genesis,
            "slot": self.slot,
            "blockhash": self.blockhash,
            "parent_slot": self.parent_slot,
            "previous_blockhash": self.previous_blockhash,
            "tx_hashes": [tx.leaf_hash() for tx in self.transactions],
        }

    def leaf_hash(self) -> str:
        return canonical_sha256(self.canonical_dict())


class ChainIndexStore:
    """Single-writer transactional SQLite WAL store for crust/chain-index/v1."""

    def __init__(
        self,
        db_path: str | Path,
        *,
        genesis: str,
        commitment: Commitment,
        source_sha256: str,
        anchor_slot: int | None = None,
        anchor_blockhash: str | None = None,
    ):
        self.db_path = str(db_path)
        self.genesis = validate_b58(genesis, "genesis")
        if commitment not in SUPPORTED_COMMITMENTS:
            raise ValueError(f"Unsupported commitment: {commitment}")
        self.commitment = commitment
        self.source_sha256 = validate_hex(source_sha256, 32, "source_sha256")
        if commitment == "finalized-reported-fixture":
            if anchor_slot is None or anchor_blockhash is None:
                raise ValueError("finalized-reported-fixture requires explicit anchor_slot and anchor_blockhash.")
            validate_u64(anchor_slot, "anchor_slot")
            validate_b58(anchor_blockhash, "anchor_blockhash")
        self.anchor_slot = anchor_slot
        self.anchor_blockhash = anchor_blockhash

        self.conn = sqlite3.connect(self.db_path, isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=FULL;")
        self.conn.execute("PRAGMA foreign_keys=ON;")
        self._init_schema()

    def close(self) -> None:
        self.conn.close()

    def _init_schema(self) -> None:
        self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS meta (
                    k TEXT PRIMARY KEY,
                    v TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS blocks (
                    genesis TEXT NOT NULL,
                    slot INTEGER NOT NULL,
                    blockhash TEXT NOT NULL,
                    parent_slot INTEGER,
                    previous_blockhash TEXT,
                    tx_count INTEGER NOT NULL,
                    leaf_hash TEXT NOT NULL,
                    parent_linkage_status TEXT NOT NULL,
                    PRIMARY KEY (genesis, slot)
                );
                CREATE TABLE IF NOT EXISTS transactions (
                    genesis TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    slot INTEGER NOT NULL,
                    ordinal INTEGER NOT NULL,
                    wire_sha256 TEXT NOT NULL,
                    version TEXT NOT NULL,
                    program_ids_json TEXT NOT NULL,
                    leaf_hash TEXT NOT NULL,
                    PRIMARY KEY (genesis, signature),
                    FOREIGN KEY (genesis, slot) REFERENCES blocks(genesis, slot)
                );
                CREATE TABLE IF NOT EXISTS program_activity (
                    genesis TEXT NOT NULL,
                    program_id TEXT NOT NULL,
                    slot INTEGER NOT NULL,
                    ordinal INTEGER NOT NULL,
                    signature TEXT NOT NULL,
                    PRIMARY KEY (genesis, program_id, slot, ordinal, signature)
                );
                CREATE TABLE IF NOT EXISTS excluded_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slot INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    detail TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS checkpoints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    max_slot INTEGER NOT NULL,
                    block_count INTEGER NOT NULL,
                    tx_count INTEGER NOT NULL,
                    dataset_root TEXT NOT NULL
                );
        """)
        self.conn.execute("BEGIN IMMEDIATE;")
        try:
            existing = dict(self.conn.execute("SELECT k, v FROM meta").fetchall())
            if not existing:
                meta_rows = [
                    ("schema", SCHEMA_VERSION),
                    ("genesis", self.genesis),
                    ("commitment", self.commitment),
                    ("source_sha256", self.source_sha256),
                    ("anchor_slot", "" if self.anchor_slot is None else str(self.anchor_slot)),
                    ("anchor_blockhash", "" if self.anchor_blockhash is None else self.anchor_blockhash),
                ]
                self.conn.executemany("INSERT INTO meta(k, v) VALUES (?, ?)", meta_rows)
            else:
                if existing.get("genesis") != self.genesis:
                    raise ValueError("Genesis mismatch against existing SQLite index store.")
                if existing.get("commitment") != self.commitment:
                    raise ValueError("Commitment mismatch against existing SQLite index store.")
            self.conn.execute("COMMIT;")
        except Exception:
            self.conn.execute("ROLLBACK;")
            raise

    def record_excluded(self, slot: int, kind: str, detail: str) -> None:
        validate_u64(slot, "slot")
        self.conn.execute("BEGIN IMMEDIATE;")
        try:
            self.conn.execute(
                "INSERT INTO excluded_events(slot, kind, detail) VALUES (?, ?, ?)",
                (slot, kind, detail[:256]),
            )
            self.conn.execute("COMMIT;")
        except Exception:
            self.conn.execute("ROLLBACK;")
            raise

    def ingest_block(self, block: IndexedBlock) -> Literal["inserted", "idempotent"]:
        """Atomically validate and ingest a block + its transactions into SQLite WAL."""
        if block.genesis != self.genesis:
            raise ValueError("Mixed genesis refused.")
        validate_u64(block.slot, "slot")
        validate_b58(block.blockhash, "blockhash")
        if block.parent_slot is not None:
            validate_u64(block.parent_slot, "parent_slot")
            if block.parent_slot >= block.slot:
                raise ValueError("parent_slot must be strictly less than slot.")
        if block.previous_blockhash is not None:
            validate_b58(block.previous_blockhash, "previous_blockhash")

        seen_sigs: set[str] = set()
        for expected_ord, tx in enumerate(block.transactions):
            if not tx.in_block:
                raise ValueError("Simulation refusal (in_block=False) must never be indexed as a chain transaction.")
            if tx.version not in SUPPORTED_TX_VERSIONS:
                raise ValueError(f"Unsupported transaction version: {tx.version}")
            validate_hex(tx.signature, 64, "signature")
            validate_hex(tx.wire_sha256, 32, "wire_sha256")
            if tx.ordinal != expected_ord:
                raise ValueError("Transaction ordinals must be contiguous 0..n-1.")
            if tx.signature in seen_sigs:
                raise ValueError("Duplicate transaction signature within block.")
            seen_sigs.add(tx.signature)

        leaf = block.leaf_hash()

        self.conn.execute("BEGIN IMMEDIATE;")
        try:
            existing = self.conn.execute(
                "SELECT leaf_hash FROM blocks WHERE genesis = ? AND slot = ?",
                (self.genesis, block.slot),
            ).fetchone()
            if existing is not None:
                if existing[0] == leaf:
                    self.conn.execute("COMMIT;")
                    return "idempotent"
                raise ValueError(f"Conflicting block identity at slot {block.slot}.")

            # Parent linkage verification
            parent_linkage = "missing_parent_fields"
            if self.commitment == "finalized-reported-fixture":
                if block.parent_slot is None or block.previous_blockhash is None:
                    raise ValueError("finalized-reported-fixture requires parent_slot and previous_blockhash.")
                if block.parent_slot == self.anchor_slot:
                    if block.previous_blockhash != self.anchor_blockhash:
                        raise ValueError("Anchor previous_blockhash mismatch.")
                    parent_linkage = "verified_parent_hash_chain_anchor"
                else:
                    parent_row = self.conn.execute(
                        "SELECT blockhash FROM blocks WHERE genesis = ? AND slot = ?",
                        (self.genesis, block.parent_slot),
                    ).fetchone()
                    if parent_row is None:
                        raise ValueError(f"Missing expected parent slot {block.parent_slot}.")
                    if parent_row[0] != block.previous_blockhash:
                        raise ValueError(f"Parent blockhash mismatch for slot {block.slot}.")
                    parent_linkage = "verified_parent_hash_chain"
            elif block.parent_slot is not None and block.previous_blockhash is not None:
                parent_row = self.conn.execute(
                    "SELECT blockhash FROM blocks WHERE genesis = ? AND slot = ?",
                    (self.genesis, block.parent_slot),
                ).fetchone()
                if parent_row and parent_row[0] == block.previous_blockhash:
                    parent_linkage = "observed_parent_hash_match"
                else:
                    parent_linkage = "observed_parent_unverified"

            self.conn.execute(
                """INSERT INTO blocks(genesis, slot, blockhash, parent_slot, previous_blockhash, tx_count, leaf_hash, parent_linkage_status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (self.genesis, block.slot, block.blockhash, block.parent_slot, block.previous_blockhash,
                 len(block.transactions), leaf, parent_linkage),
            )
            for tx in block.transactions:
                tx_leaf = tx.leaf_hash()
                dup_tx = self.conn.execute(
                    "SELECT leaf_hash FROM transactions WHERE genesis = ? AND signature = ?",
                    (self.genesis, tx.signature),
                ).fetchone()
                if dup_tx is not None:
                    raise ValueError(f"Conflicting/duplicate transaction signature across blocks: {tx.signature}")
                self.conn.execute(
                    """INSERT INTO transactions(genesis, signature, slot, ordinal, wire_sha256, version, program_ids_json, leaf_hash)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (self.genesis, tx.signature, block.slot, tx.ordinal, tx.wire_sha256, tx.version,
                     json.dumps(list(tx.program_ids)), tx_leaf),
                )
                for pid in tx.program_ids:
                    self.conn.execute(
                        """INSERT OR IGNORE INTO program_activity(genesis, program_id, slot, ordinal, signature)
                           VALUES (?, ?, ?, ?, ?)""",
                        (self.genesis, pid, block.slot, tx.ordinal, tx.signature),
                    )
            self.conn.execute("COMMIT;")
            return "inserted"
        except Exception:
            self.conn.execute("ROLLBACK;")
            raise

    def dataset_root_and_leaves(self) -> tuple[str, list[tuple[int, str]]]:
        rows = self.conn.execute(
            "SELECT slot, leaf_hash FROM blocks WHERE genesis = ? ORDER BY slot ASC",
            (self.genesis,),
        ).fetchall()
        root = compute_merkle_root([r[1] for r in rows])
        return root, rows

    def write_checkpoint(self) -> dict:
        self.conn.execute("BEGIN IMMEDIATE;")
        try:
            root, rows = self.dataset_root_and_leaves()
            max_slot = rows[-1][0] if rows else 0
            block_count = len(rows)
            tx_count = self.conn.execute(
                "SELECT COUNT(*) FROM transactions WHERE genesis = ?",
                (self.genesis,),
            ).fetchone()[0]
            prev = self.conn.execute("SELECT max_slot FROM checkpoints ORDER BY id DESC LIMIT 1").fetchone()
            if prev is not None and max_slot < prev[0]:
                raise ValueError("Checkpoint monotonicity violation: max_slot regressed.")
            self.conn.execute(
                "INSERT INTO checkpoints(max_slot, block_count, tx_count, dataset_root) VALUES (?, ?, ?, ?)",
                (max_slot, block_count, tx_count, root),
            )
            cp_id = self.conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            self.conn.execute("COMMIT;")
            return {
                "checkpoint_id": cp_id,
                "max_slot": max_slot,
                "block_count": block_count,
                "tx_count": tx_count,
                "dataset_root": root,
            }
        except Exception:
            self.conn.execute("ROLLBACK;")
            raise

    def status_receipt(self) -> dict:
        root, rows = self.dataset_root_and_leaves()
        slots = [r[0] for r in rows]
        tx_count = self.conn.execute("SELECT COUNT(*) FROM transactions WHERE genesis = ?", (self.genesis,)).fetchone()[0]
        excl = self.conn.execute("SELECT kind, COUNT(*) FROM excluded_events GROUP BY kind").fetchall()
        cp = self.conn.execute("SELECT id, max_slot, block_count, tx_count, dataset_root FROM checkpoints ORDER BY id DESC LIMIT 1").fetchone()
        missing_slots = []
        if slots:
            slot_set = set(slots)
            missing_slots = [s for s in range(slots[0], slots[-1] + 1) if s not in slot_set]
        return {
            "schema": SCHEMA_VERSION,
            "genesis": self.genesis,
            "commitment": self.commitment,
            "source_sha256": self.source_sha256,
            "covered_slot_range": [slots[0], slots[-1]] if slots else None,
            "block_count": len(slots),
            "transaction_count": tx_count,
            "slot_skips_in_range": missing_slots,
            "excluded_events": dict(excl),
            "dataset_root": root,
            "latest_checkpoint": {
                "id": cp[0], "max_slot": cp[1], "block_count": cp[2], "tx_count": cp[3], "dataset_root": cp[4]
            } if cp else None,
            "evidence_layers": {
                "rpc_observed": True,
                "independently_executed": False,
                "model_proof": "Lean 4.36.0 CrustIndexer.Model (16 theorems, abstract model only)",
                "verified_executable": False,
                "cryptographic_consensus": False,
            },
            "limitations": [
                "An index Merkle root is NOT Solana consensus.",
                "Completeness applies ONLY to the declared covered slot range, never all chain history.",
                "confirmed-local captures omit previousBlockhash; verified parent hash chains require finalized-reported captures with parent fields.",
            ],
        }

    def get_block_with_proof(self, slot: int) -> dict:
        validate_u64(slot, "slot")
        root, rows = self.dataset_root_and_leaves()
        slots = [r[0] for r in rows]
        row = self.conn.execute(
            """SELECT slot, blockhash, parent_slot, previous_blockhash, tx_count, leaf_hash, parent_linkage_status
               FROM blocks WHERE genesis = ? AND slot = ?""",
            (self.genesis, slot),
        ).fetchone()
        if row is None:
            in_range = bool(slots and slots[0] <= slot <= slots[-1])
            return {
                "schema": SCHEMA_VERSION,
                "status": "slot_skip_gap" if in_range else "outside_covered_range",
                "slot": slot,
                "covered_slot_range": [slots[0], slots[-1]] if slots else None,
                "dataset_root": root,
            }
        txs = self.conn.execute(
            """SELECT signature, ordinal, wire_sha256, version, program_ids_json, leaf_hash
               FROM transactions WHERE genesis = ? AND slot = ? ORDER BY ordinal ASC""",
            (self.genesis, slot),
        ).fetchall()
        idx = slots.index(slot)
        proof = build_merkle_proof([r[1] for r in rows], idx)
        return {
            "schema": SCHEMA_VERSION,
            "status": "indexed",
            "genesis": self.genesis,
            "commitment": self.commitment,
            "slot": row[0],
            "blockhash": row[1],
            "parent_slot": row[2],
            "previous_blockhash": row[3],
            "tx_count": row[4],
            "leaf_hash": row[5],
            "parent_linkage_status": row[6],
            "transactions": [
                {
                    "signature": t[0],
                    "ordinal": t[1],
                    "wire_sha256": t[2],
                    "version": t[3],
                    "program_ids": json.loads(t[4]),
                    "leaf_hash": t[5],
                }
                for t in txs
            ],
            "inclusion_witness": {
                "leaf_hash": row[5],
                "dataset_root": root,
                "proof": proof,
                "verified_locally": verify_merkle_proof(row[5], proof, root),
            },
            "covered_slot_range": [slots[0], slots[-1]],
        }


def load_cv_state_01(db_path: str | Path = ":memory:", evidence_dir: Path = CV_STATE_01_DIR) -> ChainIndexStore:
    """Ingest the pinned CV-STATE-01 68-block local Agave 4.5.2 capture into SQLite WAL."""
    docs = {}
    for name, expected_sha in CV_STATE_01_PINS.items():
        raw = (evidence_dir / name).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected_sha:
            raise ValueError(f"CV-STATE-01 pin mismatch for {name}: {actual} != {expected_sha}")
        docs[name] = json.loads(raw.decode("utf-8"))

    store = ChainIndexStore(
        db_path,
        genesis=CV_STATE_01_GENESIS,
        commitment="confirmed-local",
        source_sha256=canonical_sha256(CV_STATE_01_PINS),
    )

    events = docs["blocks.json"]["events"]
    answers = iter(docs["agave.json"]["answers"])
    pending: list[tuple[int, IndexedTx]] = []
    last_slot: int | None = None

    for ev in events:
        if set(ev) == {"slot", "blockhash"}:
            slot = ev["slot"]
            if any(s != slot for s, _ in pending):
                raise ValueError("Transaction slot mismatch in CV-STATE-01.")
            txs = tuple(
                IndexedTx(
                    signature=tx.signature,
                    ordinal=i,
                    wire_sha256=tx.wire_sha256,
                    version=tx.version,
                    program_ids=tx.program_ids,
                    in_block=True,
                )
                for i, (_, tx) in enumerate(pending)
            )
            store.ingest_block(IndexedBlock(
                genesis=CV_STATE_01_GENESIS,
                slot=slot,
                blockhash=ev["blockhash"],
                parent_slot=None,
                previous_blockhash=None,
                transactions=txs,
            ))
            last_slot = slot
            pending = []
        elif set(ev) == {"transaction"}:
            ans = next(answers)
            raw_tx = base64.b64decode(ev["transaction"], validate=True)
            parsed = parse_wire_tx(raw_tx)
            if ans["in_block"] is True:
                pending.append((
                    ans["slot"],
                    IndexedTx(
                        signature=parsed.signatures[0].hex(),
                        ordinal=0,
                        wire_sha256=hashlib.sha256(raw_tx).hexdigest(),
                        version=("v0" if str(parsed.version) == "0" else str(parsed.version)),
                        program_ids=(),
                        in_block=True,
                    ),
                ))
            elif ans["in_block"] is False and not pending and last_slot == ans["slot"]:
                store.record_excluded(ans["slot"], "simulation_refusal", parsed.signatures[0].hex())
            else:
                raise ValueError("Unexpected simulation refusal position in CV-STATE-01.")
        else:
            raise ValueError("Unknown event in CV-STATE-01 blocks.json.")

    if pending or next(answers, None) is not None:
        raise ValueError("Unconsumed events/answers in CV-STATE-01.")
    store.write_checkpoint()
    return store
