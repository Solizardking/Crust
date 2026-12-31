"""One journal of source records for two indexes: the blocks (`research/crust-indexer`) and the accounts (`research/crust-das`).

    session -> startup_account* -> startup_complete -> (write* -> block -> status)* , and gap anywhere after the session

A slot reaches the two indexes only when the source calls it rooted, and then whole. After each one `envelope()` names both
indexes, what the source was and what it did not cover, and its id is the hash of exactly that.

The journal decides. The two indexes are derived from it, so after a crash they are brought up to it, and never the other way.
Nothing here uses a network. That a source calls a slot rooted is its word: no vote is checked.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT, ROOT / "sdk" / "python", ROOT / "research" / "crust-indexer", ROOT / "research" / "crust-das"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from crust_das.index_store import DasIndexStore  # noqa: E402
from crust_das.schema import (  # noqa: E402
    AccountChangeEvent, SchemaError, base58_decode, canonical_json_bytes, check_u64, sha256_hex, validate_hash_b58,
    validate_pubkey, validate_sha256_hex,
)
from crust_das.verifier import TrustedCheckpointPolicy  # noqa: E402
from indexer import ChainIndexStore, IndexedBlock, IndexedTx, compute_merkle_root, verify_merkle_proof  # noqa: E402

JOURNAL_SCHEMA = "crust/index-source/v1"
ENVELOPE_SCHEMA = "crust/index-envelope/v1"
START = "0" * 64
TRUST = "local_agave_snapshot"

_ACCOUNT = {"pubkey", "owner", "lamports", "executable", "rent_epoch", "data_b64", "write_version"}
FIELDS = {
    "session": {"schema", "genesis", "session_id", "commitment", "source_sha256", "scope"},
    "startup_account": _ACCOUNT,
    "startup_complete": {"slot", "blockhash", "accounts", "accounts_sha256"},
    "write": _ACCOUNT | {"slot", "transaction"},
    "block": {"slot", "blockhash", "parent_slot", "previous_blockhash", "transactions", "writes"},
    "status": {"slot", "blockhash", "status"},
    "gap": {"from_slot", "to_slot", "reason"},
}


class Refused(ValueError):
    """The record contradicts the journal, or is not one that this index understands. Nothing of it is kept."""


class Damaged(RuntimeError):
    """The files on disk are not what this journal made."""


def _digest(value: Any) -> str:
    return sha256_hex(canonical_json_bytes(value))


def _row(record: dict[str, Any]) -> dict[str, Any]:
    return {name: record[name] for name in sorted(_ACCOUNT)}


@dataclass
class _Block:
    record: dict[str, Any]
    writes: list[dict[str, Any]]


@dataclass
class _State:
    """All that the journal says so far. `step` is the only thing that changes it, and it does no input or output."""

    session: dict[str, Any] | None = None
    sessions: list[str] = field(default_factory=list)
    startup: dict[str, dict[str, Any]] = field(default_factory=dict)
    snapshot: dict[str, Any] | None = None
    writes: dict[int, list[dict[str, Any]]] = field(default_factory=dict)      # of slots without their block yet
    pending: dict[int, _Block] = field(default_factory=dict)                    # blocks that are not rooted yet
    rooted: dict[int, _Block] = field(default_factory=dict)
    abandoned: dict[int, str] = field(default_factory=dict)
    last: tuple[int, str] | None = None                                         # the newest rooted slot, or the snapshot's
    gaps: list[dict[str, Any]] = field(default_factory=list)
    unlinked: int = 0
    fresh_session: bool = False                                                 # no block rooted since the source restarted


class Handoff:
    """A folder with the journal and the two indexes that are made from it."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "source.jsonl"
        self.chain: ChainIndexStore | None = None
        self.assets: DasIndexStore | None = None
        self.state = _State()
        self.records, self.tip = 0, START
        self._events = self._seals = 0              # how many of the two an index has been given, counted from the journal's start
        self._old_events: list[tuple[int, str, Any]] = []
        self._old_seals: list[str] = []
        self.envelopes: list[dict[str, Any]] = []
        for record in self._read():
            self._apply(record)
        if len(self._old_events) > self._events or len(self._old_seals) > self._seals:
            raise Damaged("the account index holds more than the journal")

    def close(self) -> None:
        for store in (self.chain, self.assets):
            if store is not None:
                store.close()

    # -- the journal

    def _read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        raw, out = self.path.read_bytes(), []
        whole = raw.rfind(b"\n") + 1
        if whole != len(raw):                       # the last write was cut short; it was never acted on
            os.truncate(self.path, whole)
        previous = START
        for number, line in enumerate(raw[:whole].splitlines()):
            try:
                entry = json.loads(line)
                record, name = entry["record"], entry["hash"]
            except (ValueError, KeyError, TypeError) as why:
                raise Damaged(f"journal line {number + 1}: {why}") from why
            if set(entry) != {"record", "hash"} or canonical_json_bytes(entry) != line or name != _digest([previous, record]):
                raise Damaged(f"journal line {number + 1} does not follow from the one before")
            previous = name
            out.append(record)
        return out

    def _write(self, record: dict[str, Any]) -> None:
        line = canonical_json_bytes({"record": record, "hash": _digest([self.tip, record])}) + b"\n"
        with self.path.open("ab") as file:
            at = file.tell()
            try:
                file.write(line)
                file.flush()
                os.fsync(file.fileno())
            except OSError:
                os.truncate(self.path, at)
                raise

    def accept(self, record: dict[str, Any]) -> bool:
        """Check the record, write it down, then act on it. False: this very record was there already."""
        try:
            check(record)
        except (SchemaError, TypeError) as why:
            raise Refused(str(why)) from why
        if self._known(record):
            return False
        self._judge(record)
        self._write(record)
        self._apply(record)
        return True

    # -- what a record may say after the ones before it

    def _known(self, record: dict[str, Any]) -> bool:
        s, kind = self.state, record["kind"]
        if kind == "session":
            return record == s.session
        if kind == "gap":
            return {k: record[k] for k in FIELDS["gap"]} in s.gaps
        if kind == "startup_complete":
            return s.snapshot == record
        if kind == "startup_account":
            return s.startup.get(record["pubkey"]) == record
        slot = record["slot"]
        held = s.rooted.get(slot) or s.pending.get(slot)
        if kind == "write":
            return record in (held.writes if held else s.writes.get(slot, []))
        if kind == "block":
            return held is not None and held.record == record
        return (record["status"] == "rooted" and slot in s.rooted and s.rooted[slot].record["blockhash"] == record["blockhash"]) or (
            record["status"] == "abandoned" and s.abandoned.get(slot) == record["blockhash"])

    def _judge(self, record: dict[str, Any]) -> None:
        s, kind = self.state, record["kind"]
        if kind == "session":
            if s.session is None:
                return
            if record["session_id"] in s.sessions:
                raise Refused("this session was here before, and said something else or ended")
            for name in ("genesis", "commitment", "scope"):
                if record[name] != s.session[name]:
                    raise Refused(f"another {name} than this index was made with")
            if s.snapshot is None and s.startup:
                raise Refused("the source started again before its accounts were complete; start a new index")
            return
        if s.session is None:
            raise Refused("no session yet")
        scope = s.session["scope"]
        if kind in ("startup_account", "write") and scope is not None and record["pubkey"] not in scope:
            raise Refused(f"{record['pubkey']} is not in the declared scope")
        if kind == "startup_account":
            if s.snapshot or s.last or s.writes or s.pending:
                raise Refused("an account of the start after the start")
            if record["pubkey"] in s.startup:
                raise Refused(f"two states at the start for {record['pubkey']}")
        elif kind == "startup_complete":
            if s.snapshot or s.last or s.writes or s.pending:
                raise Refused("the start ends twice, or too late")
            if (record["accounts"], record["accounts_sha256"]) != startup_digest(s.startup.values()):
                raise Refused("the accounts at the start are not the ones that the source counted")
        elif kind == "gap":
            if s.snapshot and record["to_slot"] <= s.snapshot["slot"]:
                raise Refused("a gap before the start says nothing about this index")
        else:
            self._judge_slot(record)

    def _judge_slot(self, record: dict[str, Any]) -> None:
        s, kind, slot = self.state, record["kind"], record["slot"]
        if s.startup and not s.snapshot:
            raise Refused("the accounts at the start are not complete yet")
        if slot in s.rooted or slot in s.abandoned or (s.last and slot <= s.last[0]):
            raise Refused(f"slot {slot} is already decided, and this says something else")
        if kind == "write":
            if slot in s.pending:
                raise Refused(f"a write after the end of slot {slot}")
            if any(w["write_version"] >= record["write_version"] for w in s.writes.get(slot, [])):
                raise Refused(f"the writes of slot {slot} are out of order, or two have one number")
        elif kind == "block":
            if slot in s.pending:
                raise Refused(f"two blocks for slot {slot}")
            writes = s.writes.get(slot, [])
            if len(writes) != record["writes"]:
                raise Refused(f"slot {slot} has {record['writes']} writes and {len(writes)} came")
            inside = None if record["transactions"] is None else {t["signature"] for t in record["transactions"]}
            for write in writes:
                if write["transaction"] is not None and inside is not None and write["transaction"] not in inside:
                    raise Refused(f"a write of slot {slot} names a transaction that is not in the block")
        else:
            if slot not in s.pending or s.pending[slot].record["blockhash"] != record["blockhash"]:
                raise Refused(f"no such block in slot {slot}")
            if record["status"] == "abandoned":
                return
            block = s.pending[slot].record
            inside = {t["signature"] for t in block["transactions"] or ()}
            for other in s.rooted.values():             # both were open when they came
                if other.record["blockhash"] == block["blockhash"] or any(t["signature"] in inside for t in other.record["transactions"] or ()):
                    raise Refused(f"slot {slot} repeats what the rooted slot {other.record['slot']} has")
            if block["parent_slot"] is None:
                open_ = sorted(n for n in {*s.pending, *s.writes} if n < slot)
                if open_:
                    raise Refused(f"slot {open_[0]} is open, and nothing says whether slot {slot} comes after it")
            elif s.last:
                parent = block["parent_slot"]
                if parent in s.pending:
                    raise Refused(f"slot {parent} has to be rooted before its child {slot}")
                if parent < s.last[0] or parent in s.abandoned or (parent == s.last[0] and block["previous_blockhash"] != s.last[1]):
                    raise Refused(f"slot {slot} is on another fork than the rooted slot {s.last[0]}")

    # -- acting on it

    def _apply(self, record: dict[str, Any]) -> None:
        """The same for a new record and for one from the journal."""
        s, kind = self.state, record["kind"]
        self.tip, self.records = _digest([self.tip, record]), self.records + 1
        if kind == "session":
            if s.session is None:
                self._open(record)
            else:
                s.fresh_session = True
            s.session = record
            s.sessions.append(record["session_id"])
            s.writes.clear()                        # writes without their block: the new session has to say them again
            s.pending.clear()
        elif kind == "startup_account":
            s.startup[record["pubkey"]] = record
        elif kind == "startup_complete":
            s.snapshot, s.last = record, (record["slot"], record["blockhash"])
            for account in sorted(s.startup.values(), key=lambda a: a["pubkey"]):
                self._event(account, record["slot"], record["blockhash"], record["blockhash"], None)
            self._seal(record["slot"])
        elif kind == "gap":
            self._gap(record["from_slot"], record["to_slot"], record["reason"])
        elif kind == "write":
            s.writes.setdefault(record["slot"], []).append(record)
        elif kind == "block":
            s.pending[record["slot"]] = _Block(record, s.writes.pop(record["slot"], []))
        elif record["status"] == "abandoned":
            del s.pending[record["slot"]]
            s.abandoned[record["slot"]] = record["blockhash"]
        else:
            self._root(record["slot"])

    def _open(self, session: dict[str, Any]) -> None:
        self.chain = ChainIndexStore(self.folder / "chain.sqlite", genesis=session["genesis"], commitment="confirmed-local",
                                     source_sha256=session["source_sha256"])
        # crustDAS calls an index complete for its declared accounts. Which those are stands only in the envelope, see `asset_policy`.
        self.assets = DasIndexStore(self.folder / "assets.sqlite", self.folder / "assets.jsonl", genesis_hash=session["genesis"], trust_level=TRUST)
        self._old_events = self.assets.event_log.iter_records()
        self._old_seals = [c.index_root for c in self.assets.checkpoints()]

    def _root(self, slot: int) -> None:
        s = self.state
        block = s.pending.pop(slot)
        record = block.record
        for other in [n for n in {*s.pending, *s.writes} if n < slot]:       # a sibling that lost
            if other in s.pending:
                s.abandoned[other] = s.pending.pop(other).record["blockhash"]
            s.writes.pop(other, None)
        # A parent that was never seen, or none named and slots left out, or a source that was away: something may be missing.
        if s.last is None:
            first, why = 0, "the source gave no accounts to start from"
        elif record["parent_slot"] is not None:
            first, why = s.last[0] + 1, "the parent of this block was not seen"
            slot_before = record["parent_slot"]
        else:
            first = s.last[0] + 1
            why = "the source started again and names no parent" if s.fresh_session else "slots without a word from the source"
        if s.last is None or (record["parent_slot"] is None and (slot != first or s.fresh_session)):
            self._gap(first, max(first, slot - 1), why)
        elif record["parent_slot"] is not None and record["parent_slot"] != s.last[0]:
            self._gap(first, slot_before, why)
        s.fresh_session = False
        s.unlinked += record["parent_slot"] is None
        if record["transactions"] is not None:
            self.chain.ingest_block(chain_block(s.session["genesis"], record))
        for write in block.writes:
            self._event(write, slot, record["blockhash"], record["previous_blockhash"] or record["blockhash"], write["transaction"])
        s.rooted[slot], s.last = block, (slot, record["blockhash"])
        self._seal(slot)

    def _give(self, kind: str, body: dict[str, Any], put) -> None:
        """Hand one record to the account index, or see that it has exactly this one from before the restart."""
        if self._events < len(self._old_events):
            _, old_kind, old = self._old_events[self._events]
            if old_kind != kind or {k: old.to_dict()[k] for k in body} != body:
                raise Damaged(f"record {self._events} of the account index is not the journal's")
        else:
            put()
        self._events += 1

    def _event(self, account: dict[str, Any], slot: int, blockhash: str, parent: str, transaction: str | None) -> None:
        raw = base64.b64decode(account["data_b64"])
        gone = account["lamports"] == 0
        event = AccountChangeEvent(
            genesis_hash=self.state.session["genesis"], slot=slot, blockhash=blockhash, parent_blockhash=parent,
            session_id=self.state.session["session_id"], write_version=account["write_version"], pubkey=account["pubkey"],
            owner=account["owner"], lamports=account["lamports"], executable=account["executable"], rent_epoch=account["rent_epoch"],
            data_b64=account["data_b64"], data_sha256=sha256_hex(raw), tx_signature=transaction, rooted=True, is_tombstone=gone)
        self._give("event", event.to_dict(), lambda: self.assets.ingest_event(event))

    def _gap(self, first: int, last: int, reason: str) -> None:
        gap = {"from_slot": first, "to_slot": last, "reason": reason}
        self.state.gaps.append(gap)
        self._give("gap", gap, lambda: self.assets.record_gap(first, last, reason))

    def _seal(self, slot: int) -> None:
        if self._seals < len(self._old_seals):
            sealed = self.assets.checkpoints()[self._seals]
        else:
            sealed = self.assets.seal_checkpoint(slot)
        if sealed.slot != slot:
            raise Damaged(f"checkpoint {self._seals} of the account index is for slot {sealed.slot}, not {slot}")
        self._seals += 1
        self.envelopes.append(self._envelope(sealed))

    # -- what both indexes are together

    def _envelope(self, sealed: Any) -> dict[str, Any]:
        s = self.state
        root, rows = self.chain.dataset_root_and_leaves()
        kept = [r for r in rows if r[0] <= sealed.slot]
        if len(kept) != len(rows):                  # after a restart the block index is ahead of an old envelope
            from indexer import compute_merkle_root
            root = compute_merkle_root([leaf for _, leaf in kept])
        with_blocks = [n for n, b in s.rooted.items() if b.record["transactions"] is not None]
        if [n for n, _ in kept] != sorted(with_blocks):
            raise Damaged("the block index does not hold the journal's blocks")
        body = {
            "schema": ENVELOPE_SCHEMA,
            "genesis": s.session["genesis"],
            "commitment_reported": s.session["commitment"],
            "source": {
                "source_sha256": s.session["source_sha256"], "sessions": list(s.sessions),
                "journal_records": self.records, "journal_tip": self.tip,
                "startup": None if s.snapshot is None else {k: s.snapshot[k] for k in sorted(FIELDS["startup_complete"])},
            },
            "slot": sealed.slot,
            "chain": {"schema": "crust/chain-index/v1", "dataset_root": root, "blocks": len(kept),
                      "transactions": sum(len(s.rooted[n].record["transactions"]) for n in with_blocks),
                      "slots_without_transactions": sorted(set(s.rooted) - set(with_blocks)),
                      "blocks_without_parent": s.unlinked},
            "assets": {"schema": sealed.schema_version, "index_root": sealed.index_root, "primary_root": sealed.primary_root,
                       "owner_index_root": sealed.owner_index_root, "mint_index_root": sealed.mint_index_root,
                       "prev_checkpoint_root": sealed.prev_checkpoint_root},
            "coverage": {
                "scope_sha256": None if s.session["scope"] is None else _digest(s.session["scope"]),
                "accounts_in_scope": None if s.session["scope"] is None else len(s.session["scope"]),
                "every_account_of_the_chain": s.session["scope"] is None,
                "complete_for_its_scope": not s.gaps, "gaps": list(s.gaps),
            },
            "previous": self.envelopes[-1]["checkpoint_id"] if self.envelopes else None,
            "claims": {"consensus_verified": False, "transactions_executed_here": False, "parents_verified": s.unlinked == 0},
        }
        return {**body, "checkpoint_id": _digest(body)}

    def envelope(self) -> dict[str, Any]:
        if not self.envelopes:
            raise Refused("nothing is rooted yet")
        return self.envelopes[-1]


def startup_digest(accounts: Any) -> tuple[int, str]:
    rows = sorted((_row(a) for a in accounts), key=lambda a: a["pubkey"])
    return len(rows), _digest(rows)


def chain_block(genesis: str, record: dict[str, Any]) -> IndexedBlock:
    return IndexedBlock(genesis, record["slot"], record["blockhash"], record["parent_slot"], record["previous_blockhash"], tuple(
        IndexedTx(signature=base58_decode(t["signature"]).hex(), ordinal=n, wire_sha256=t["wire_sha256"], version=t["version"],
                  program_ids=tuple(t["program_ids"])) for n, t in enumerate(record["transactions"])))


def check(record: Any) -> None:
    """The form of one record, without looking at others."""
    if not isinstance(record, dict) or record.get("kind") not in FIELDS:
        raise SchemaError("not a source record")
    kind = record["kind"]
    if set(record) != FIELDS[kind] | {"kind"}:
        raise SchemaError(f"a {kind} record has the fields {sorted(FIELDS[kind])}")
    for name in ("slot", "from_slot", "to_slot", "accounts", "writes", "write_version", "lamports", "rent_epoch"):
        if name in record:
            check_u64(record[name], name)
    for name in ("genesis", "blockhash"):
        if name in record:
            validate_hash_b58(record[name], name)
    for name in ("pubkey", "owner"):
        if name in record:
            validate_pubkey(record[name], name)
    for name in ("source_sha256", "accounts_sha256"):
        if name in record:
            validate_sha256_hex(record[name], name)
    if "data_b64" in record:
        if not isinstance(record["data_b64"], str) or type(record["executable"]) is not bool:
            raise SchemaError("data_b64 is a string and executable a bool")
        try:
            raw = base64.b64decode(record["data_b64"], validate=True)
        except ValueError as why:
            raise SchemaError(f"data_b64: {why}") from why
        if base64.b64encode(raw).decode() != record["data_b64"]:
            raise SchemaError("data_b64 has another usual form")
        if record["lamports"] == 0 and (raw or kind == "startup_account"):
            raise SchemaError("an account without lamports does not exist: no data, and not at the start")
    if kind == "session":
        if record["schema"] != JOURNAL_SCHEMA or record["commitment"] not in ("confirmed-local", "rooted-local"):
            raise SchemaError("another schema or commitment")
        if not isinstance(record["session_id"], str) or not 0 < len(record["session_id"]) <= 128:
            raise SchemaError("session_id")
        if record["scope"] is not None:
            for key in record["scope"]:
                validate_pubkey(key, "scope")
            if not isinstance(record["scope"], list) or record["scope"] != sorted(set(record["scope"])) or not record["scope"]:
                raise SchemaError("the scope is a sorted list without repeats")
    elif kind == "write" and record["transaction"] is not None:
        _signature(record["transaction"])
    elif kind == "status" and record["status"] not in ("rooted", "abandoned"):
        raise SchemaError("status is rooted or abandoned")
    elif kind == "gap" and (record["to_slot"] < record["from_slot"] or not isinstance(record["reason"], str) or not record["reason"]):
        raise SchemaError("a gap has two slots in order and a reason")
    elif kind == "block":
        if (record["parent_slot"] is None) != (record["previous_blockhash"] is None):
            raise SchemaError("the slot and the hash of the parent come together")
        if record["parent_slot"] is not None:
            check_u64(record["parent_slot"], "parent_slot")
            validate_hash_b58(record["previous_blockhash"], "previous_blockhash")
            if record["parent_slot"] >= record["slot"]:
                raise SchemaError("the parent is not earlier")
        if record["transactions"] is not None:
            names = [_transaction(t) for t in record["transactions"]]
            if len(set(names)) != len(names):
                raise SchemaError("one transaction twice in a block")


def _signature(text: Any) -> str:
    try:
        good = isinstance(text, str) and len(base58_decode(text)) == 64
    except ValueError:
        good = False
    if not good:
        raise SchemaError("a signature is 64 bytes in base58")
    return text


def _transaction(t: Any) -> str:
    if not isinstance(t, dict) or set(t) != {"signature", "wire_sha256", "version", "program_ids"} or t["version"] not in ("legacy", "v0"):
        raise SchemaError("not a transaction record")
    validate_sha256_hex(t["wire_sha256"], "wire_sha256")
    for key in t["program_ids"]:
        validate_pubkey(key, "program_ids")
    return _signature(t["signature"])


# -- for whoever gets an envelope and an answer, and has neither index

def check_envelope(envelope: dict[str, Any], checkpoint_id: str) -> None:
    """The id is the hash of all that the envelope says. Get the id from somebody you trust, not from the envelope."""
    body = {k: v for k, v in envelope.items() if k != "checkpoint_id"}
    if envelope.get("schema") != ENVELOPE_SCHEMA or envelope.get("checkpoint_id") != checkpoint_id or _digest(body) != checkpoint_id:
        raise Refused("this is not the envelope with that id")


def asset_policy(envelope: dict[str, Any], checkpoint_id: str, *, whole_chain: bool, **options: Any) -> TrustedCheckpointPolicy:
    """What `crust_das.verifier.verify_receipt` has to hold an answer against.

    A crustDAS receipt that says "complete" means the accounts of this index. Ask for `whole_chain` if a list has to have every asset
    there is: an index of chosen accounts is then no answer.
    """
    check_envelope(envelope, checkpoint_id)
    coverage = envelope["coverage"]
    if whole_chain and not coverage["every_account_of_the_chain"]:
        raise Refused(f"this index has {coverage['accounts_in_scope']} chosen accounts, not all of the chain")
    return TrustedCheckpointPolicy(
        genesis_hash=envelope["genesis"], expected_cluster="localnet", checkpoint_slot=envelope["slot"],
        index_root=envelope["assets"]["index_root"], checkpoint_trust_level=TRUST,
        checkpoint_complete=coverage["complete_for_its_scope"], **options)


def check_block(envelope: dict[str, Any], checkpoint_id: str, answer: dict[str, Any]) -> None:
    """An answer of `ChainIndexStore.get_block_with_proof`: the block's hash is computed again, and then its place under the root."""
    check_envelope(envelope, checkpoint_id)
    block = IndexedBlock(answer["genesis"], answer["slot"], answer["blockhash"], answer["parent_slot"], answer["previous_blockhash"], tuple(
        IndexedTx(t["signature"], t["ordinal"], t["wire_sha256"], t["version"], tuple(t["program_ids"])) for t in answer["transactions"]))
    if [t.ordinal for t in block.transactions] != list(range(len(block.transactions))) or answer["genesis"] != envelope["genesis"]:
        raise Refused("another chain, or transactions left out")
    if not verify_merkle_proof(block.leaf_hash(), answer["inclusion_witness"]["proof"], envelope["chain"]["dataset_root"]):
        raise Refused(f"slot {answer['slot']} is not in this index as the answer says")
