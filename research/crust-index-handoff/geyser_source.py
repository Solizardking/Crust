#!/usr/bin/env python3
"""What an Agave node told its Geyser plugin (`geyser/`), as source records for the journal.

    python research/crust-index-handoff/geyser_source.py FILE.jsonl --folder INDEX --genesis GENESIS_HASH [--follow]

Nothing here asks an RPC server. Three things are not said by the node and are worked out here:

- The start. A node that begins at a snapshot names all its accounts; one that begins at genesis writes them in slot 0. Then it goes through
  the slots of its ledger again, with their writes and without their blocks. All that comes before the first block is put together to the
  accounts at that block's parent, and the block names the parent's slot and hash.
- After a restart, the same is compared with the index, account by account, before anything new is taken.
- The root of a slot is also the root of the slots before it on its fork.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import time
from typing import Any, Iterable, Iterator

from handoff import JOURNAL_SCHEMA, Handoff, Refused, startup_digest
from crust_das.schema import base58_encode, sha256_hex
from research.observer.wire import Unreadable, parse
from solders.transaction import VersionedTransaction


def lines(raw: Iterable[bytes]) -> Iterator[dict[str, Any]]:
    """The last line may have been cut off when the node stopped. Then it says nothing."""
    for line in raw:
        if line.endswith(b"\n"):
            yield json.loads(line)


def follow(path: Path, idle: float = 0.05) -> Iterator[dict[str, Any]]:
    """The lines of a file that a node is still writing, for ever."""
    with path.open("rb") as file:
        rest = b""
        while True:
            got = file.readline()
            if not got:
                time.sleep(idle)
                continue
            rest += got
            if rest.endswith(b"\n"):
                yield json.loads(rest)
                rest = b""


def _account(kind: str, line: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"kind": kind, "pubkey": line["pubkey"], "owner": line["owner"], "lamports": line["lamports"], "executable": line["executable"],
            "rent_epoch": line["rent_epoch"], "data_b64": line["data"], "write_version": line["write_version"], **more}


def _transaction(line: dict[str, Any]) -> dict[str, Any]:
    raw = base64.b64decode(line["wire"], validate=True)
    try:
        read = parse(raw)
    except Unreadable as why:
        raise Refused(f"transaction {line['signature']}: {why}") from why
    if base58_encode(read.signatures[0]) != line["signature"]:
        raise Refused(f"the bytes of {line['signature']} have another signature")
    message = VersionedTransaction.from_bytes(raw).message      # programs are always among the message's own keys
    programs = list(dict.fromkeys(str(message.account_keys[i.program_id_index]) for i in message.instructions))
    return {"signature": line["signature"], "wire_sha256": sha256_hex(raw), "version": "v0" if read.version == "0" else read.version, "program_ids": programs}


class Source:
    """One run of the node, given line by line to a `Handoff`."""

    def __init__(self, handoff: Handoff, genesis: str, source_sha256: str, *, replayed_slots: bool = False) -> None:
        """`replayed_slots`: a new index may begin after slots that the node went through again. It does not say which of them are on the
        fork of the first block, so that is only for a ledger known to have one fork, or if the bank hash is checked."""
        self.handoff, self.genesis, self.source, self.replayed_slots = handoff, genesis, source_sha256, replayed_slots
        self.session: str | None = None
        self.early: list[dict[str, Any]] | None = []            # until the first block
        self.started = False
        self.banks: dict[int, tuple[list[dict[str, Any]], list[dict[str, Any]]]] = {}
        self.done: set[int] = set()
        self.accounts: dict[str, dict[str, Any]] | None = {}     # until the run has caught up with the index
        self.compared = 0

    def take(self, line: dict[str, Any]) -> None:
        what = line["e"]
        if self.session is None:
            if what != "session" or line["reload"]:
                raise Refused("a run begins with its session")
            self.session = line["session"]
        elif what in ("write", "transaction") and self.early is None:
            self._bank(line)
        elif what in ("start", "write", "transaction"):
            if what == "start" and self.started:
                raise Refused("an account of the start after its end")
            self.early.append(line)
        elif what == "started":
            self.started = True
        elif what == "block":
            self._block(line)
        elif what == "status":
            self._status(line)
        else:
            raise Refused(f"{what}: {line.get('what')}")

    def _bank(self, line: dict[str, Any]) -> None:
        if line["bank"] in self.done:
            raise Refused(f"slot {line['slot']} goes on after its block")
        self.banks.setdefault(line["bank"], ([], []))[line["e"] == "transaction"].append(line)

    def _begin(self, block: dict[str, Any]) -> None:
        """The first block: everything up to its parent becomes the accounts there."""
        parent, early, self.early = block["parent_slot"], self.early, None
        starts = [line for line in early if line["e"] == "start"]
        if starts and not self.started:
            raise Refused("the accounts of the start did not come to their end")
        for line in sorted(starts, key=lambda line: line["slot"]):
            self.accounts[line["pubkey"]] = line
        if starts:
            base = max(line["slot"] for line in starts)
        else:
            base = 0
            if not any(line["e"] == "write" and line["slot"] == 0 for line in early):
                raise Refused("neither a snapshot nor the genesis accounts")
        passed = set()
        for line in early:
            if line["e"] != "start" and line["slot"] > parent:
                self._bank(line)
            elif line["e"] == "write":
                self.accounts[line["pubkey"]] = line
                passed.add(line["slot"])
        state, blockhash = self.handoff.state, block["previous_blockhash"]
        if state.last is None:                                    # also if it was stopped while it took these accounts
            if passed - {0} and not self.replayed_slots:
                raise Refused(f"the node went through {len(passed)} slots after slot {base} without naming their blocks")
            rows = [_account("startup_account", line) for _, line in sorted(self.accounts.items()) if line["lamports"]]
            count, digest = startup_digest(rows)
            for record in (self._session(), *rows, {"kind": "startup_complete", "slot": parent, "blockhash": blockhash, "accounts": count, "accounts_sha256": digest}):
                self.handoff.accept(record)
            self.accounts = None
        else:
            self.handoff.accept(self._session())

    def _session(self) -> dict[str, Any]:
        return {"kind": "session", "schema": JOURNAL_SCHEMA, "genesis": self.genesis, "session_id": self.session, "commitment": "rooted-local",
                "source_sha256": self.source, "scope": None}

    def _compare(self) -> None:
        """The run stands at the newest rooted slot of the index: both have to have the same accounts."""
        mine = {key: (line["owner"], line["lamports"], line["executable"], sha256_hex(base64.b64decode(line["data"])))
                for key, line in self.accounts.items() if line["lamports"]}
        held = {row["pubkey"]: (row["owner"], row["lamports"], row["executable"], row["data_sha256"])
                for row, _ in self.handoff.assets.primary_rows() if not row["is_tombstone"]}
        for key in sorted({*mine, *held}):
            if mine.get(key) != held.get(key):
                raise Refused(f"after the restart the node has another {key} than the index")
        self.compared, self.accounts = len(held), None

    def _block(self, line: dict[str, Any]) -> None:
        if self.early is not None:
            self._begin(line)
        slot, state = line["slot"], self.handoff.state
        writes, transactions = self.banks.pop(line["bank"], ([], []))
        self.done.add(line["bank"])
        if self.accounts is not None:
            if slot <= state.last[0]:                             # the index has this slot already
                if slot in state.rooted and state.rooted[slot].blockhash != line["blockhash"]:
                    raise Refused(f"after the restart slot {slot} has another block")
                if slot in state.rooted:
                    self.accounts.update((write["pubkey"], write) for write in writes)
                return
            if line["parent_slot"] == state.last[0]:
                self._compare()
            else:                                                 # it went further than the index, which then gets a gap
                self.accounts = None
        transactions.sort(key=lambda one: one["index"])
        if [one["index"] for one in transactions] != list(range(len(transactions))) or len(transactions) != line["transactions"]:
            raise Refused(f"slot {slot} has {line['transactions']} transactions and {len(transactions)} came")
        for write in writes:
            self.handoff.accept(_account("write", write, slot=slot, transaction=write["transaction"]))
        self.handoff.accept({"kind": "block", "slot": slot, "blockhash": line["blockhash"], "parent_slot": line["parent_slot"],
                             "previous_blockhash": line["previous_blockhash"], "transactions": [_transaction(one) for one in transactions], "writes": len(writes)})

    def _status(self, line: dict[str, Any]) -> None:
        slot, pending = line["slot"], self.handoff.state.pending
        if line["status"] == "rooted":
            chain = []
            while slot in pending:
                chain.append(slot)
                slot = pending[slot].record["parent_slot"]
            for one in reversed(chain):
                self._say(one, "rooted")
        elif line["status"] == "dead":
            self.banks.pop(line["bank"], None)
            if slot in pending:
                self._say(slot, "abandoned")

    def _say(self, slot: int, status: str) -> None:
        self.handoff.accept({"kind": "status", "slot": slot, "blockhash": self.handoff.state.pending[slot].record["blockhash"], "status": status})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--genesis", required=True)
    parser.add_argument("--follow", action="store_true", help="go on while the node writes")
    args = parser.parse_args()
    with args.file.open("rb") as file:                          # a file that still grows is known by its first line, which names the run
        name = hashlib.sha256(file.readline()).hexdigest()
    handoff = Handoff(args.folder)
    source = Source(handoff, args.genesis, name)
    try:
        for line in follow(args.file) if args.follow else lines(args.file.open("rb")):
            before = len(handoff.envelopes)
            source.take(line)
            for envelope in handoff.envelopes[before:]:
                print(envelope["slot"], envelope["checkpoint_id"], "complete" if envelope["coverage"]["complete_for_its_scope"] else "with gaps", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        handoff.close()


if __name__ == "__main__":
    main()
