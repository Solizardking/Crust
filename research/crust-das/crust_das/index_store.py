"""Atomic SQLite materialized index with rooted checkpoints, secondary indices, and Merkle proofs."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any

from .decoders import classify_account
from .audit import index_items
from .event_log import AppendOnlyEventLog
from .merkle import (
    SortedMerkleTree,
    compute_checkpoint_root,
)
from .projection import PRIMARY_FIELDS, index_entry
from .schema import (
    AccountChangeEvent,
    Checkpoint,
    GapMarker,
    SCHEMA_VERSION,
    SchemaError,
    VALID_TRUST_LEVELS,
    canonical_json_bytes,
    validate_hash_b58,
)

ZERO_ROOT = "0" * 64


class IndexConflictError(RuntimeError):
    """Raised on conflicting same-slot/same-session/same-write-version updates or genesis mismatch."""


class IncompleteCoverageError(RuntimeError):
    """Raised when a query requires complete coverage but gaps or incomplete snapshots exist."""


class CrashInjectedError(RuntimeError):
    """Raised intentionally in crash-injection tests before atomic SQLite commit."""


def _primary_record(row: dict[str, Any]) -> dict[str, Any]:
    """The committed primary record, whose canonical JSON is the Merkle leaf."""
    exact = {
        "lamports": int(row["lamports"]),
        "executable": bool(row["executable"]),
        "rent_epoch": int(row["rent_epoch"]),
        "is_tombstone": bool(row["is_tombstone"]),
    }
    return {name: exact.get(name, row[name]) for name in PRIMARY_FIELDS}


def _owner_index_key(owner: str, asset_id: str) -> bytes:
    return (owner + "\x00" + asset_id).encode("utf-8")


def _mint_index_key(mint: str, account_pubkey: str) -> bytes:
    return (mint + "\x00" + account_pubkey).encode("utf-8")


class DasIndexStore:
    """Materialized SQLite index backed by an append-only raw event log."""

    def __init__(
        self,
        db_path: str | Path,
        log_path: str | Path,
        *,
        genesis_hash: str,
        cluster: str = "localnet",
        trust_level: str = "fixture_replay",
        complete_domain: bool = True,
    ) -> None:
        validate_hash_b58(genesis_hash, "genesis_hash")
        if trust_level not in VALID_TRUST_LEVELS:
            raise SchemaError(f"invalid trust_level: {trust_level!r}")
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.event_log = AppendOnlyEventLog(log_path)
        self.genesis_hash = genesis_hash
        self.cluster = cluster
        self.trust_level = trust_level
        self.complete_domain = bool(complete_domain)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA synchronous=FULL;")
        self._init_schema()
        self._catch_up()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS accounts (
                pubkey TEXT PRIMARY KEY,
                owner TEXT NOT NULL,
                slot INTEGER NOT NULL,
                blockhash TEXT NOT NULL,
                parent_blockhash TEXT NOT NULL,
                session_id TEXT NOT NULL,
                write_version INTEGER NOT NULL,
                lamports TEXT NOT NULL,
                executable INTEGER NOT NULL,
                rent_epoch TEXT NOT NULL,
                data_b64 TEXT NOT NULL,
                data_sha256 TEXT NOT NULL,
                is_tombstone INTEGER NOT NULL,
                asset_kind TEXT NOT NULL,
                decoded_json TEXT
            );
            CREATE TABLE IF NOT EXISTS seen_events (
                pubkey TEXT NOT NULL,
                slot INTEGER NOT NULL,
                session_id TEXT NOT NULL,
                write_version INTEGER NOT NULL,
                payload_digest TEXT NOT NULL,
                PRIMARY KEY (pubkey, slot, session_id, write_version)
            );
            CREATE TABLE IF NOT EXISTS rooted_blocks (
                slot INTEGER PRIMARY KEY,
                blockhash TEXT NOT NULL UNIQUE,
                parent_blockhash TEXT             -- NULL: the source did not record it
            );
            CREATE TABLE IF NOT EXISTS staged_unrooted (
                seq INTEGER PRIMARY KEY,
                slot INTEGER NOT NULL,
                blockhash TEXT NOT NULL,
                event_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS idx_owner_assets (
                owner TEXT NOT NULL,
                asset_id TEXT NOT NULL,
                entry_json TEXT NOT NULL,
                PRIMARY KEY (owner, asset_id)
            );
            CREATE TABLE IF NOT EXISTS idx_mint_accounts (
                mint TEXT NOT NULL,
                account_pubkey TEXT NOT NULL,
                entry_json TEXT NOT NULL,
                PRIMARY KEY (mint, account_pubkey)
            );
            CREATE TABLE IF NOT EXISTS gaps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_slot INTEGER NOT NULL,
                to_slot INTEGER NOT NULL,
                reason TEXT NOT NULL,
                detected_at_seq INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS checkpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                schema_version TEXT NOT NULL,
                genesis_hash TEXT NOT NULL,
                slot INTEGER NOT NULL,
                journal_offset INTEGER NOT NULL,
                primary_root TEXT NOT NULL,
                owner_index_root TEXT NOT NULL,
                mint_index_root TEXT NOT NULL,
                prev_checkpoint_root TEXT NOT NULL,
                index_root TEXT NOT NULL,
                trust_level TEXT NOT NULL,
                complete_domain INTEGER NOT NULL,
                earliest_complete_slot INTEGER,
                gap_count INTEGER NOT NULL
            );
            """
        )
        identity = {
            "genesis_hash": self.genesis_hash,
            "cluster": self.cluster,
            "trust_level": self.trust_level,
            "complete_domain": "1" if self.complete_domain else "0",
        }
        self._conn.executemany(
            "INSERT OR IGNORE INTO meta(k, v) VALUES (?, ?)", [*identity.items(), ("journal_applied", "0")]
        )
        self._conn.commit()
        stored = dict(self._conn.execute("SELECT k, v FROM meta").fetchall())
        for name, value in identity.items():
            if stored[name] != value:
                self._conn.close()
                raise IndexConflictError(f"this index was made with {name}={stored[name]!r}, not {value!r}")

    def _applied(self) -> int:
        return int(self._conn.execute("SELECT v FROM meta WHERE k='journal_applied'").fetchone()["v"])

    def _catch_up(self) -> None:
        """Apply the journal records that a crash kept out of the index: a record is written before its commit."""
        applied, written = self._applied(), self.event_log.offset
        if applied > written:
            self._conn.close()
            raise IndexConflictError(f"the index holds {applied} journal records, the journal only {written}")
        if applied < written:
            for seq, _kind, record in self.event_log.iter_records()[applied:]:
                self._apply(record, seq)

    def _apply(self, record: AccountChangeEvent | GapMarker, seq: int | None, *, crash: bool = False) -> Any:
        """One transaction: check the record, change the index, write the journal, commit.

        `seq` is the record's place when it already stands in the journal. A record that is refused
        never reaches the journal, so the journal always replays.
        """
        with self._lock:
            cur = self._conn.cursor()
            try:
                cur.execute("BEGIN IMMEDIATE")
                if isinstance(record, GapMarker):
                    outcome: Any = record
                    cur.execute(
                        "INSERT INTO gaps(from_slot, to_slot, reason, detected_at_seq) VALUES (?,?,?,?)",
                        (record.from_slot, record.to_slot, record.reason, record.detected_at_seq),
                    )
                elif not record.rooted:
                    outcome = False
                    cur.execute(
                        "INSERT INTO staged_unrooted(seq, slot, blockhash, event_json) VALUES (?,?,?,?)",
                        (self.event_log.offset if seq is None else seq, record.slot, record.blockhash,
                         json.dumps(record.to_dict(), sort_keys=True)),
                    )
                else:
                    self._check_block_in_tx(cur, record)
                    outcome = self._apply_rooted_event_in_tx(cur, record)
                    if outcome:
                        self._rebuild_secondary_indices_in_tx(cur)
                if seq is None:
                    if isinstance(record, GapMarker):
                        self.event_log.append_gap(record.from_slot, record.to_slot, record.reason)
                    else:
                        self.event_log.append_event(record)
                cur.execute(
                    "UPDATE meta SET v=? WHERE k='journal_applied'",
                    (str(self.event_log.offset if seq is None else seq + 1),),
                )
                if crash:
                    raise CrashInjectedError("simulated crash before SQLite commit")
                self._conn.commit()
                return outcome
            except Exception:
                self._conn.rollback()
                raise

    def _check_block_in_tx(self, cur: sqlite3.Cursor, ev: AccountChangeEvent) -> None:
        """One slot has one rooted block, and a block comes after its parent.

        A source that has no parent hash repeats the block's own (the captured local-Agave fixture does).
        Such a block is kept as not linked, see `unlinked_slots`.
        """
        block = (ev.slot, ev.blockhash, ev.parent_blockhash if ev.parent_blockhash != ev.blockhash else None)
        known = cur.execute(
            "SELECT slot, blockhash, parent_blockhash FROM rooted_blocks WHERE slot=? OR blockhash=?", block[:2]
        ).fetchall()
        if any(tuple(one) != block for one in known):
            raise IndexConflictError(f"two rooted blocks: {block} and {[tuple(one) for one in known]}")
        parent = cur.execute("SELECT slot FROM rooted_blocks WHERE blockhash=?", (block[2],)).fetchone()
        if parent is not None and parent["slot"] >= ev.slot:
            raise IndexConflictError(f"slot {ev.slot} has its parent in the later slot {parent['slot']}")
        between = cur.execute(
            "SELECT slot FROM rooted_blocks WHERE slot>? AND slot<? LIMIT 1", (parent["slot"], ev.slot)
        ).fetchone() if parent is not None else None
        if between is not None:
            raise IndexConflictError(f"slot {ev.slot} skips the rooted slot {between['slot']}: another fork")
        over = cur.execute(
            "SELECT child.slot FROM rooted_blocks child LEFT JOIN rooted_blocks parent ON parent.blockhash = child.parent_blockhash"
            " WHERE (child.slot > ? AND parent.slot < ?) OR (child.parent_blockhash = ? AND child.slot <= ?) LIMIT 1",
            (ev.slot, ev.slot, ev.blockhash, ev.slot),
        ).fetchone()
        if over is not None:
            raise IndexConflictError(f"slot {ev.slot} is not on the chain of the rooted slot {over['slot']}")
        if not known:
            cur.execute("INSERT INTO rooted_blocks(slot, blockhash, parent_blockhash) VALUES (?,?,?)", block)

    def _apply_rooted_event_in_tx(self, cur: sqlite3.Cursor, ev: AccountChangeEvent) -> bool:
        """Apply a single rooted event inside an open SQLite transaction. Returns True if state changed."""
        if ev.genesis_hash != self.genesis_hash:
            raise IndexConflictError(
                f"cross-cluster event rejected: event genesis {ev.genesis_hash} != store {self.genesis_hash}"
            )
        pdig = ev.payload_digest()
        row = cur.execute(
            "SELECT payload_digest FROM seen_events WHERE pubkey=? AND slot=? AND session_id=? AND write_version=?",
            (ev.pubkey, ev.slot, ev.session_id, ev.write_version),
        ).fetchone()
        if row is not None:
            if row["payload_digest"] == pdig:
                return False  # Idempotent duplicate
            raise IndexConflictError(
                f"conflicting update at same (pubkey={ev.pubkey}, slot={ev.slot}, session={ev.session_id}, wv={ev.write_version})"
            )

        # An account of a token program that is no mint and no token account is kept without fields
        asset_kind, decoded_dict, _reason = classify_account(ev.pubkey, ev.owner, ev.raw_data, ev.effective_tombstone)

        cur.execute(
            "INSERT INTO seen_events(pubkey, slot, session_id, write_version, payload_digest) VALUES (?,?,?,?,?)",
            (ev.pubkey, ev.slot, ev.session_id, ev.write_version, pdig),
        )

        existing = cur.execute(
            "SELECT slot, session_id, write_version FROM accounts WHERE pubkey=?",
            (ev.pubkey,),
        ).fetchone()
        if existing is not None:
            existing_order = (existing["slot"], existing["session_id"], existing["write_version"])
            if existing["slot"] == ev.slot and existing["session_id"] != ev.session_id:
                # write_version counts within one run of the source, so nothing says which write came last
                raise IndexConflictError(
                    f"two sessions wrote {ev.pubkey} in slot {ev.slot}: {existing['session_id']} and {ev.session_id}"
                )
            if ev.order_key() < existing_order:
                # Stale out-of-order arrival: recorded in seen_events, does not overwrite newer state
                return False

        cur.execute(
            """
            INSERT INTO accounts(
                pubkey, owner, slot, blockhash, parent_blockhash, session_id, write_version,
                lamports, executable, rent_epoch, data_b64, data_sha256, is_tombstone,
                asset_kind, decoded_json
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(pubkey) DO UPDATE SET
                owner=excluded.owner,
                slot=excluded.slot,
                blockhash=excluded.blockhash,
                parent_blockhash=excluded.parent_blockhash,
                session_id=excluded.session_id,
                write_version=excluded.write_version,
                lamports=excluded.lamports,
                executable=excluded.executable,
                rent_epoch=excluded.rent_epoch,
                data_b64=excluded.data_b64,
                data_sha256=excluded.data_sha256,
                is_tombstone=excluded.is_tombstone,
                asset_kind=excluded.asset_kind,
                decoded_json=excluded.decoded_json
            """,
            (
                ev.pubkey,
                ev.owner,
                ev.slot,
                ev.blockhash,
                ev.parent_blockhash,
                ev.session_id,
                ev.write_version,
                str(ev.lamports),
                1 if ev.executable else 0,
                str(ev.rent_epoch),
                ev.data_b64,
                ev.data_sha256,
                1 if ev.effective_tombstone else 0,
                asset_kind,
                json.dumps(decoded_dict, sort_keys=True) if decoded_dict is not None else None,
            ),
        )
        return True

    def _rebuild_secondary_indices_in_tx(self, cur: sqlite3.Cursor) -> None:
        """Derive secondary indices directly from committed primary accounts (guarantees zero drift)."""
        cur.execute("DELETE FROM idx_owner_assets")
        cur.execute("DELETE FROM idx_mint_accounts")
        rows = cur.execute(
            "SELECT pubkey, slot, is_tombstone, asset_kind, decoded_json FROM accounts ORDER BY pubkey ASC"
        ).fetchall()
        for r in rows:
            if r["is_tombstone"]:
                continue
            if r["asset_kind"] != "spl_token_account" or not r["decoded_json"]:
                continue
            dec = json.loads(r["decoded_json"])
            owner = dec["owner"]
            mint = dec["mint"]
            acct_pk = r["pubkey"]
            entry_json = canonical_json_bytes(
                index_entry({"pubkey": acct_pk, "slot": r["slot"], "decoded": dec})
            ).decode("utf-8")
            cur.execute(
                "INSERT INTO idx_owner_assets(owner, asset_id, entry_json) VALUES (?,?,?)",
                (owner, acct_pk, entry_json),
            )
            cur.execute(
                "INSERT INTO idx_mint_accounts(mint, account_pubkey, entry_json) VALUES (?,?,?)",
                (mint, acct_pk, entry_json),
            )

    def ingest_event(
        self,
        ev: AccountChangeEvent,
        *,
        append_to_log: bool = True,
        inject_crash_before_commit: bool = False,
    ) -> bool:
        """Ingest one event. Unrooted events are staged; rooted events apply atomically.

        With append_to_log=False the event is applied to the index only, for tests: it is then in no journal.
        """
        if ev.genesis_hash != self.genesis_hash:
            raise IndexConflictError(
                f"cross-cluster event rejected: {ev.genesis_hash} != {self.genesis_hash}"
            )
        seq = None if append_to_log else self.event_log.offset - 1
        return self._apply(ev, seq, crash=inject_crash_before_commit)

    def discard_unrooted_fork(self, blockhash: str) -> int:
        """Drop staged unrooted events belonging to an abandoned fork blockhash."""
        cur = self._conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        cur.execute("DELETE FROM staged_unrooted WHERE blockhash=?", (blockhash,))
        deleted = cur.rowcount
        self._conn.commit()
        return deleted

    def record_gap(self, from_slot: int, to_slot: int, reason: str, *, append_to_log: bool = True) -> GapMarker:
        gap = GapMarker(from_slot=from_slot, to_slot=to_slot, reason=reason, detected_at_seq=self.event_log.offset)
        return self._apply(gap, None if append_to_log else self.event_log.offset - 1)

    def primary_rows(self) -> list[tuple[dict[str, Any], str]]:
        """Every account of the index with its bytes in base64: what `audit_checkpoint` needs."""
        return [
            (_primary_record({**dict(r), "decoded": json.loads(r["decoded_json"]) if r["decoded_json"] else None}), r["data_b64"])
            for r in self._conn.execute("SELECT * FROM accounts ORDER BY pubkey ASC").fetchall()
        ]

    def _check_indexes(self, rows: list[dict[str, Any]], owner_items: list[tuple[bytes, bytes]], mint_items: list[tuple[bytes, bytes]]) -> None:
        """The tables are kept together with the accounts. No root is made over tables that somebody or something else changed."""
        for index, items in (("owner", owner_items), ("mint", mint_items)):
            if items != index_items(rows, index):
                raise IndexConflictError(f"the {index} index is not what the accounts say; rebuild it from the log")

    def build_trees(self) -> tuple[SortedMerkleTree, SortedMerkleTree, SortedMerkleTree]:
        rows = [row for row, _ in self.primary_rows()]
        primary_items = [(row["pubkey"].encode("utf-8"), canonical_json_bytes(row)) for row in rows]

        owner_items: list[tuple[bytes, bytes]] = []
        for r in self._conn.execute(
            "SELECT owner, asset_id, entry_json FROM idx_owner_assets ORDER BY owner ASC, asset_id ASC"
        ).fetchall():
            owner_items.append((_owner_index_key(r["owner"], r["asset_id"]), r["entry_json"].encode("utf-8")))

        mint_items: list[tuple[bytes, bytes]] = []
        for r in self._conn.execute(
            "SELECT mint, account_pubkey, entry_json FROM idx_mint_accounts ORDER BY mint ASC, account_pubkey ASC"
        ).fetchall():
            mint_items.append((_mint_index_key(r["mint"], r["account_pubkey"]), r["entry_json"].encode("utf-8")))

        self._check_indexes(rows, owner_items, mint_items)
        return (
            SortedMerkleTree(primary_items),
            SortedMerkleTree(owner_items),
            SortedMerkleTree(mint_items),
        )

    def seal_checkpoint(self, slot: int | None = None) -> Checkpoint:
        """Atomically seal a rooted checkpoint committing primary + secondary index Merkle roots."""
        primary_tree, owner_tree, mint_tree = self.build_trees()
        prev_row = self._conn.execute(
            "SELECT index_root, slot FROM checkpoints ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev_root = prev_row["index_root"] if prev_row else ZERO_ROOT

        newest = int(self._conn.execute("SELECT COALESCE(MAX(slot), 0) AS ms FROM accounts").fetchone()["ms"])
        if slot is None:
            slot = max(newest, prev_row["slot"] if prev_row else 0)
        if slot < newest:
            raise IndexConflictError(f"cannot seal slot {slot}: the index already holds accounts of slot {newest}")
        if prev_row and slot < prev_row["slot"]:
            raise IndexConflictError(f"cannot seal slot {slot} after slot {prev_row['slot']}")

        gap_count = int(self._conn.execute("SELECT COUNT(*) AS c FROM gaps").fetchone()["c"])
        min_slot_row = self._conn.execute("SELECT MIN(slot) AS ms FROM accounts").fetchone()
        earliest = int(min_slot_row["ms"]) if (
            self.complete_domain and gap_count == 0 and min_slot_row and min_slot_row["ms"] is not None
        ) else None

        index_root = compute_checkpoint_root(
            genesis_hash=self.genesis_hash,
            schema_version=SCHEMA_VERSION,
            slot=slot,
            primary_root=primary_tree.root_hex,
            owner_index_root=owner_tree.root_hex,
            mint_index_root=mint_tree.root_hex,
            prev_checkpoint_root=prev_root,
        )
        cp = Checkpoint(
            schema_version=SCHEMA_VERSION,
            genesis_hash=self.genesis_hash,
            slot=slot,
            journal_offset=self.event_log.offset,
            primary_root=primary_tree.root_hex,
            owner_index_root=owner_tree.root_hex,
            mint_index_root=mint_tree.root_hex,
            prev_checkpoint_root=prev_root,
            index_root=index_root,
            trust_level=self.trust_level,
            complete_domain=self.complete_domain and gap_count == 0,
            earliest_complete_slot=earliest,
            gap_count=gap_count,
        )
        cur = self._conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(
            """
            INSERT INTO checkpoints(
                schema_version, genesis_hash, slot, journal_offset,
                primary_root, owner_index_root, mint_index_root,
                prev_checkpoint_root, index_root, trust_level,
                complete_domain, earliest_complete_slot, gap_count
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                cp.schema_version,
                cp.genesis_hash,
                cp.slot,
                cp.journal_offset,
                cp.primary_root,
                cp.owner_index_root,
                cp.mint_index_root,
                cp.prev_checkpoint_root,
                cp.index_root,
                cp.trust_level,
                1 if cp.complete_domain else 0,
                cp.earliest_complete_slot,
                cp.gap_count,
            ),
        )
        self._conn.commit()
        return cp

    def latest_checkpoint(self) -> Checkpoint | None:
        r = self._conn.execute("SELECT * FROM checkpoints ORDER BY id DESC LIMIT 1").fetchone()
        return None if r is None else self._checkpoint(r)

    def checkpoints(self) -> list[Checkpoint]:
        """Every checkpoint, oldest first."""
        return [self._checkpoint(r) for r in self._conn.execute("SELECT * FROM checkpoints ORDER BY id").fetchall()]

    @staticmethod
    def _checkpoint(r: sqlite3.Row) -> Checkpoint:
        return Checkpoint(
            schema_version=r["schema_version"],
            genesis_hash=r["genesis_hash"],
            slot=r["slot"],
            journal_offset=r["journal_offset"],
            primary_root=r["primary_root"],
            owner_index_root=r["owner_index_root"],
            mint_index_root=r["mint_index_root"],
            prev_checkpoint_root=r["prev_checkpoint_root"],
            index_root=r["index_root"],
            trust_level=r["trust_level"],
            complete_domain=bool(r["complete_domain"]),
            earliest_complete_slot=r["earliest_complete_slot"],
            gap_count=r["gap_count"],
        )

    def unlinked_slots(self) -> list[int]:
        """Slots whose block has no recorded parent: nothing shows that they are on one chain."""
        rows = self._conn.execute("SELECT slot FROM rooted_blocks WHERE parent_blockhash IS NULL ORDER BY slot").fetchall()
        return [r["slot"] for r in rows]

    def list_gaps(self) -> list[dict[str, Any]]:
        return [
            {
                "from_slot": r["from_slot"],
                "to_slot": r["to_slot"],
                "reason": r["reason"],
                "detected_at_seq": r["detected_at_seq"],
            }
            for r in self._conn.execute("SELECT * FROM gaps ORDER BY id ASC").fetchall()
        ]

    def get_account_row(self, pubkey: str) -> dict[str, Any] | None:
        r = self._conn.execute("SELECT * FROM accounts WHERE pubkey=?", (pubkey,)).fetchone()
        if r is None:
            return None
        d = dict(r)
        d["lamports"] = int(d["lamports"])
        d["rent_epoch"] = int(d["rent_epoch"])
        d["decoded"] = json.loads(d["decoded_json"]) if d["decoded_json"] else None
        return d

    def get_owner_entries(self, owner: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT entry_json FROM idx_owner_assets WHERE owner=? ORDER BY asset_id ASC",
            (owner,),
        ).fetchall()
        return [json.loads(r["entry_json"]) for r in rows]

    def get_mint_entries(self, mint: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT entry_json FROM idx_mint_accounts WHERE mint=? ORDER BY account_pubkey ASC",
            (mint,),
        ).fetchall()
        return [json.loads(r["entry_json"]) for r in rows]

    def rebuild_from_log(self) -> Checkpoint:
        """Wipe materialized tables and deterministically replay the entire append-only raw event log."""
        cur = self._conn.cursor()
        cur.execute("BEGIN IMMEDIATE")
        for tbl in ("accounts", "seen_events", "rooted_blocks", "staged_unrooted", "idx_owner_assets", "idx_mint_accounts", "gaps", "checkpoints"):
            cur.execute(f"DELETE FROM {tbl}")
        cur.execute("UPDATE meta SET v='0' WHERE k='journal_applied'")
        self._conn.commit()

        self._catch_up()
        return self.seal_checkpoint()

    def snapshot_state_dict(self) -> dict[str, Any]:
        """Export deterministic materialized state for independent comparator checks."""
        accts = {}
        for r in self._conn.execute("SELECT * FROM accounts ORDER BY pubkey ASC").fetchall():
            d = dict(r)
            accts[r["pubkey"]] = {
                "owner": d["owner"],
                "slot": d["slot"],
                "session_id": d["session_id"],
                "write_version": d["write_version"],
                "lamports": int(d["lamports"]),
                "executable": bool(d["executable"]),
                "rent_epoch": int(d["rent_epoch"]),
                "data_sha256": d["data_sha256"],
                "is_tombstone": bool(d["is_tombstone"]),
                "asset_kind": d["asset_kind"],
                "decoded": json.loads(d["decoded_json"]) if d["decoded_json"] else None,
            }
        owner_idx = [
            (r["owner"], r["asset_id"], json.loads(r["entry_json"]))
            for r in self._conn.execute("SELECT owner, asset_id, entry_json FROM idx_owner_assets ORDER BY owner ASC, asset_id ASC").fetchall()
        ]
        mint_idx = [
            (r["mint"], r["account_pubkey"], json.loads(r["entry_json"]))
            for r in self._conn.execute("SELECT mint, account_pubkey, entry_json FROM idx_mint_accounts ORDER BY mint ASC, account_pubkey ASC").fetchall()
        ]
        return {
            "accounts": accts,
            "owner_index": owner_idx,
            "mint_index": mint_idx,
            "gaps": self.list_gaps(),
        }
