"""The two captures of real local Agave nodes that are in this repository, as source records. No file is written: the captures stay the
only copy, and the records follow from them.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any, Iterator

from handoff import JOURNAL_SCHEMA, ROOT, startup_digest
from crust_das.schema import base58_encode, canonical_json_bytes, sha256_hex
from research.cv_state_01.pilot import Evidence
from research.observer.wire import parse

NEVER = (1 << 64) - 1       # the rent epoch that Agave gives an account when it stores it
TOKENS = ROOT / "research" / "crust-das" / "fixtures" / "local_agave_fixture.json"


def _account(kind: str, key: str, version: int, *, lamports: int, data: bytes, owner: str, executable: bool, rent_epoch: int) -> dict[str, Any]:
    return {"kind": kind, "pubkey": key, "owner": owner, "lamports": lamports, "executable": executable, "rent_epoch": rent_epoch,
            "data_b64": base64.b64encode(data).decode(), "write_version": version}


def scope_of(evidence: Evidence) -> list[str]:
    return sorted({key for part in evidence.manifest["scope"].values() for key in part})


def cv_state_01(evidence: Evidence | None = None) -> Iterator[dict[str, Any]]:
    """Agave 4.5.2, slots 5 to 72: the 35 accounts that the capture names, from the node's own snapshot of slot 4 on.

    The capture read the accounts once after each group of transactions, and every group ends with its slot. So the state at the end of
    each slot is known. A write names its transaction where the group had only one. The capture has no parent hashes, no rent epoch (see
    NEVER) and no write numbers: they are counted here. Programs are left empty as `research/crust-indexer` leaves them, so that both
    make the same block index.
    """
    evidence = evidence or Evidence()
    scope, before = scope_of(evidence), evidence.snapshot("before")
    source = {name: evidence.manifest["files_sha256"][name] for name in ("blocks.json", "agave.json", evidence.manifest["snapshots"]["before"])}
    yield {"kind": "session", "schema": JOURNAL_SCHEMA, "genesis": evidence.manifest["chain"]["genesis_hash"], "session_id": "cv-state-01",
           "commitment": "confirmed-local", "source_sha256": sha256_hex(canonical_json_bytes(source)), "scope": scope}
    state: dict[str, tuple] = {}
    start = []
    for key in scope:
        row = before.accounts.get(key)
        if row is not None:
            state[key] = (row.lamports, row.data, row.owner, row.executable)
            start.append(_account("startup_account", key, len(start), lamports=row.lamports, data=row.data, owner=row.owner,
                                  executable=row.executable, rent_epoch=row.rent_epoch))
    yield from start
    count, digest = startup_digest(start)
    yield {"kind": "startup_complete", "slot": before.slot, "blockhash": before.hashes[-1][1], "accounts": count, "accounts_sha256": digest}

    answers = iter(json.loads(evidence.raw("agave.json"))["answers"])
    version, block, writes, group = len(start), [], 0, 0
    for event in evidence.events():
        if "transaction" in event:
            answer, raw = next(answers), base64.b64decode(event["transaction"], validate=True)
            group += 1
            if answer["in_block"]:
                read = parse(raw)
                name = base58_encode(read.signatures[0])
                block.append({"signature": name, "wire_sha256": sha256_hex(raw), "version": "v0" if read.version == "0" else read.version, "program_ids": []})
            if not answer["after"]:
                continue
            for key, row in sorted(answer["after"].items()):
                new = (0, b"", "1" * 32, False) if row is None else (row["lamports"], bytes.fromhex(row["data"]), row["owner"], row["executable"])
                if new == state.get(key, (0, b"", "1" * 32, False)):
                    continue
                if not answer["in_block"]:
                    raise ValueError("a transaction that never ran changed an account")
                state[key], version, writes = new, version + 1, writes + 1
                yield {**_account("write", key, version, lamports=new[0], data=new[1], owner=new[2], executable=new[3], rent_epoch=NEVER if new[0] else 0),
                       "slot": answer["slot"], "transaction": name if group == 1 else None}
            group = 0
        else:
            if group:
                raise ValueError("a slot ends inside a group: its accounts were not read")
            yield {"kind": "block", "slot": event["slot"], "blockhash": event["blockhash"], "parent_slot": None, "previous_blockhash": None,
                   "transactions": block, "writes": writes}
            yield {"kind": "status", "slot": event["slot"], "blockhash": event["blockhash"], "status": "rooted"}
            block, writes = [], 0


def tokens(path: Path = TOKENS) -> Iterator[dict[str, Any]]:
    """Agave 4.3.2 with real SPL Token and Token-2022 accounts, from the crustDAS fixture.

    It has the slots and account bytes but neither the transactions nor the accounts at the start, so the blocks come without
    transactions and the coverage starts with a gap.
    """
    raw = path.read_bytes()
    fixture = json.loads(raw)
    events = [{k: v for k, v in e.items() if k != "step"} for e in fixture["events"]]
    yield {"kind": "session", "schema": JOURNAL_SCHEMA, "genesis": events[0]["genesis_hash"], "session_id": events[0]["session_id"],
           "commitment": "confirmed-local", "source_sha256": sha256_hex(raw), "scope": sorted({e["pubkey"] for e in events})}
    slots: dict[int, list[dict[str, Any]]] = {}
    for event in events:
        slots.setdefault(event["slot"], []).append(event)
    for slot, group in sorted(slots.items()):
        for e in sorted(group, key=lambda e: e["write_version"]):
            yield {"kind": "write", **{k: e[k] for k in ("pubkey", "owner", "lamports", "executable", "rent_epoch", "data_b64", "write_version", "slot")},
                   "transaction": e["tx_signature"]}
        yield {"kind": "block", "slot": slot, "blockhash": group[0]["blockhash"], "parent_slot": None, "previous_blockhash": None,
               "transactions": None, "writes": len(group)}
        yield {"kind": "status", "slot": slot, "blockhash": group[0]["blockhash"], "status": "rooted"}
