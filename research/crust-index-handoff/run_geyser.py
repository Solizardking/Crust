#!/usr/bin/env python3
"""Index what a real Agave 4.5.2 node told the plugin in three runs, and compute the node's bank hash of every slot from the journal alone.

    PYTHONPATH=.:sdk/python python -B research/crust-index-handoff/run_geyser.py            # check geyser-receipt.json
    PYTHONPATH=.:sdk/python python -B research/crust-index-handoff/run_geyser.py --write

The bank hash is over the bank hash before it, the number of signatures, the blockhash and a sum over all accounts of the chain. So one byte
wrong or one account missing anywhere gives another hash. What the node logged itself is only used to compare.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from blake3 import blake3  # noqa: E402
import zstandard  # noqa: E402

from geyser_source import Source, lines  # noqa: E402
from handoff import Handoff, asset_policy, check_block  # noqa: E402
from run_captures import need, restart  # noqa: E402
from crust_das.audit import audit_checkpoint  # noqa: E402
from crust_das.rpc_server import DasRpcHandler  # noqa: E402
from crust_das.schema import base58_decode, base58_encode  # noqa: E402
from crust_das.sdk_client import CrustDasClient  # noqa: E402
from research.observer.wire import parse  # noqa: E402

CAPTURE = HERE / "captures" / "agave-4.5.2"
RUNS = ("first", "second", "third")
WORDS = struct.Struct("<1024H")


def load(folder: Path = CAPTURE) -> tuple[dict[str, Any], dict[str, bytes]]:
    manifest, files = json.loads((folder / "manifest.json").read_text()), {}
    for name, pin in manifest["files"].items():
        raw = zstandard.ZstdDecompressor().decompress((folder / f"{name}.zst").read_bytes(), max_output_size=64 << 20)
        need(f"{name} is the pinned file", (hashlib.sha256(raw).hexdigest(), len(raw)) == (pin["sha256"], pin["bytes"]))
        files[name] = raw
    return manifest, files


def feed(handoff: Handoff, manifest: dict[str, Any], files: dict[str, bytes], run: str, **options: Any) -> Source:
    source = Source(handoff, manifest["genesis"], manifest["files"][f"{run}.jsonl"]["sha256"], **options)
    for line in lines(files[f"{run}.jsonl"].splitlines(keepends=True)):
        source.take(line)
    return source


class Bank:
    """Agave's hash of a slot, from the records in the journal."""

    def __init__(self) -> None:
        self.accounts: dict[str, bytes] = {}
        self.total = [0] * 1024

    def put(self, record: dict[str, Any]) -> None:
        def add(raw: bytes, sign: int) -> None:
            self.total = [a + sign * b & 65535 for a, b in zip(self.total, WORDS.unpack(blake3(raw).digest(2048)))]
        old = self.accounts.pop(record["pubkey"], None)
        if old:
            add(old, -1)
        if record["lamports"]:
            new = (struct.pack("<Q", record["lamports"]) + base64.b64decode(record["data_b64"]) + bytes([record["executable"]])
                   + base58_decode(record["owner"]) + base58_decode(record["pubkey"]))
            self.accounts[record["pubkey"]] = new
            add(new, 1)

    def hashes(self, parent: bytes, signatures: int, blockhash: str) -> tuple[bytes, str]:
        total = WORDS.pack(*self.total)
        own = hashlib.sha256(hashlib.sha256(parent + struct.pack("<Q", signatures) + base58_decode(blockhash)).digest() + total).digest()
        return own, base58_encode(blake3(total).digest())


def bank_hashes(handoff: Handoff, signatures: dict[str, int], first_parent: bytes) -> dict[int, tuple[str, str]]:
    """For each rooted slot of the index: the bank hash and the hash of the sum over all accounts. `first_parent` is the hash before the start."""
    bank, out, parent, held, blocks = Bank(), {}, first_parent, {}, {}
    for record in handoff._read():
        kind = record["kind"]
        if kind == "startup_account":
            bank.put(record)
        elif kind == "startup_complete":
            parent, accounts = bank.hashes(parent, 0, record["blockhash"])
            out[record["slot"]] = base58_encode(parent), accounts
        elif kind == "write":
            held.setdefault(record["slot"], []).append(record)
        elif kind == "block":
            blocks[record["slot"]] = record
        elif kind == "status" and record["status"] == "rooted":
            for write in held.pop(record["slot"], []):
                bank.put(write)
            block = blocks[record["slot"]]
            parent, accounts = bank.hashes(parent, sum(signatures[t["signature"]] for t in block["transactions"]), block["blockhash"])
            out[record["slot"]] = base58_encode(parent), accounts
    return out


def run(folder: Path) -> dict[str, Any]:
    manifest, files = load()
    logged: dict[int, set[tuple[str, str]]] = {}                  # by all runs that went through the slot
    for name in RUNS:
        for row in json.loads(files[f"{name}-banks.json"]):
            logged.setdefault(int(row["slot"]), set()).add((row["bank_hash"], row["accounts_hash"]))
    repeated = Counter(int(row["slot"]) for name in RUNS for row in json.loads(files[f"{name}-banks.json"]))
    signatures = {}
    for name in RUNS:
        for line in lines(files[f"{name}.jsonl"].splitlines(keepends=True)):
            if line["e"] == "transaction":
                signatures[line["signature"]] = len(parse(base64.b64decode(line["wire"])).signatures)

    handoff, compared = Handoff(folder / "all"), {}
    for name in RUNS:
        compared[name] = feed(handoff, manifest, files, name).compared
    envelope, mine = handoff.envelope(), bank_hashes(handoff, signatures, bytes(32))
    need("no gap", envelope["coverage"]["complete_for_its_scope"] and envelope["claims"]["parents_verified"])
    for slot, own in mine.items():
        need(f"the bank hash of slot {slot}", logged[slot] == {own})
    need("each rooted slot has its hash", set(mine) == {0, *handoff.state.rooted})

    # Another index that begins at the snapshot which the third run began with
    late = Handoff(folder / "late")
    feed(late, manifest, files, "third", replayed_slots=True)
    start = late.state.snapshot["slot"]
    here, there = ({row["pubkey"]: (row["owner"], row["lamports"], row["executable"], row["data_sha256"]) for row, _ in one.assets.primary_rows()
                    if not row["is_tombstone"]} for one in (handoff, late))
    need("the index from the snapshot has the same accounts", here == there and late.envelope()["slot"] == envelope["slot"])
    late.close()

    rows, policy = handoff.assets.primary_rows(), asset_policy(envelope, envelope["checkpoint_id"], whole_chain=True)
    audit = audit_checkpoint(rows, handoff.assets.checkpoints()[-1])
    client, answers = CrustDasClient(handler=DasRpcHandler(handoff.assets)), Counter()
    asked = [("getAsset", {"id": row["pubkey"]}) for row, _ in rows]
    for name in ("owner", "mint"):
        asked += [("getTokenAccounts", {f"{name}Address": key}) for key in sorted({row["decoded"][name] for row, _ in rows if row["asset_kind"] == "spl_token_account"})]
    for method, params in asked:
        answer = client.query_verified(method, params, policy)
        need(f"{method} {params}: {answer.verification_reason}", answer.verified and answer.verification_reason == "ok")
        answers[method] += 1
    for slot in handoff.state.rooted:
        check_block(envelope, envelope["checkpoint_id"], handoff.chain.get_block_with_proof(slot))
    records = Counter(record["kind"] for record in handoff._read())
    parents = {record["slot"]: record["parent_slot"] for record in handoff._read() if record["kind"] == "block"}
    kinds = Counter(row["asset_kind"] for row, _ in rows)
    restart(folder / "all", handoff)
    return {
        "schema": "crust/geyser-handoff-receipt/v1", "source": manifest["source"], "envelope": envelope, "records": dict(records),
        "bank_hashes_equal_to_the_node": len(mine), "of_them_in_the_logs_of_two_or_three_runs": sum(repeated.get(slot, 0) > 1 for slot in mine), "accounts_compared_after_a_restart": compared,
        "slots_without_a_block": sorted(set(range(1, envelope["slot"])) - set(parents)),
        "same_accounts_from_the_snapshot_and_the_slots_after_it": {"index_starts_after_slot": start, "accounts": len(there)},
        "accounts_by_kind": dict(kinds), "index_audit": {"accounts": audit.accounts, "entries": audit.entries}, "verified_answers": dict(answers),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    with tempfile.TemporaryDirectory(prefix="crust-geyser-") as tmp:
        receipt = run(Path(tmp))
    text, path = json.dumps(receipt, indent=1, sort_keys=True) + "\n", HERE / "geyser-receipt.json"
    if write:
        path.write_text(text)
    need("geyser-receipt.json is what this makes", path.read_text() == text)
    print(json.dumps({k: v for k, v in receipt.items() if k != "envelope"}, indent=1))


if __name__ == "__main__":
    main()
