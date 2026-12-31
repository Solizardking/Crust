#!/usr/bin/env python3
"""Build both indexes from the two captures, hold them against everything else that is known about these chains, and write receipt.json.

    PYTHONPATH=.:sdk/python python -B research/crust-index-handoff/run_captures.py            # check receipt.json
    PYTHONPATH=.:sdk/python python -B research/crust-index-handoff/run_captures.py --write    # write it again
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from handoff import TRUST, Handoff, asset_policy, check_block  # noqa: E402
import sources  # noqa: E402
from crust_das.index_store import DasIndexStore  # noqa: E402
from crust_das.reference import reference_fold  # noqa: E402
from crust_das.rpc_server import DasRpcHandler  # noqa: E402
from crust_das.schema import AccountChangeEvent  # noqa: E402
from crust_das.sdk_client import CrustDasClient  # noqa: E402
from indexer import load_cv_state_01  # noqa: E402
from research.cv_state_01.pilot import Evidence  # noqa: E402

# #1378 (`research/lean-indexer`, head 28ecff37) publishes this for the same capture in its local-replay-receipt.json. That code is not
# on main and not copied here: `as_1378` writes our blocks in the form that its README and receipt describe.
INDEX_1378 = "f3b1b410ed46c2128a01ad80cc969a55f4c5207c17407b044e1491e356dc82fb"
SOURCE_1378 = "dd081a40ffb8eba89a307ac7defb8c276dea1e437b7e4d82d2c878772af93deb"


def need(what: str, good: bool) -> None:
    if not good:
        raise SystemExit(f"FAILED: {what}")


def build(folder: Path, records: Any) -> Handoff:
    handoff = Handoff(folder)
    for record in records:
        need("a new record", handoff.accept(record))
    return handoff


def as_1378(handoff: Handoff) -> str:
    blocks = [handoff.chain.get_block_with_proof(slot) for slot in sorted(handoff.state.rooted)]
    scope = {"genesis": handoff.state.session["genesis"], "commitment": "confirmed-local", "slots": [b["slot"] for b in blocks],
             "counts": [len(b["transactions"]) for b in blocks], "source_sha256": SOURCE_1378, "anchor_slot": None, "anchor_hash": None}
    rows = [{"slot": b["slot"], "blockhash": b["blockhash"], "parent_slot": None, "previous_blockhash": None, "transactions": [
        {"signature": t["signature"], "wire_sha256": t["wire_sha256"], "version": "0" if t["version"] == "v0" else t["version"]}
        for t in b["transactions"]]} for b in blocks]
    return hashlib.sha256(json.dumps({"scope": scope, "blocks": rows}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def restart(folder: Path, handoff: Handoff) -> None:
    """From the journal alone, with the two indexes deleted, and with them still there."""
    before = handoff.envelopes
    handoff.close()
    again = Handoff(folder)
    need("the same envelopes after a restart", again.envelopes == before)
    again.close()
    for name in ("chain.sqlite", "assets.sqlite", "assets.jsonl"):
        for path in folder.glob(name + "*"):
            path.unlink()
    again = Handoff(folder)
    need("the same envelopes from the journal alone", again.envelopes == before)
    again.close()


def state(folder: Path) -> dict[str, Any]:
    evidence = Evidence()
    handoff = build(folder, sources.cv_state_01(evidence))
    envelope = handoff.envelope()
    merged = load_cv_state_01()
    need("the block index of research/crust-indexer", merged.dataset_root_and_leaves()[0] == envelope["chain"]["dataset_root"])
    merged.close()
    need("the block index of #1378", as_1378(handoff) == INDEX_1378)
    for slot in handoff.state.rooted:
        check_block(envelope, envelope["checkpoint_id"], handoff.chain.get_block_with_proof(slot))

    # The accounts at the end, against the node's own snapshot, whose bank hash is checked by its reader
    after, compared, tombstones = evidence.snapshot("after"), 0, 0
    for key in handoff.state.session["scope"]:
        row, real = handoff.assets.get_account_row(key), after.accounts.get(key)
        if real is None:
            need(f"{key} is gone", row is None or bool(row["is_tombstone"]))
            tombstones += row is not None
            continue
        need(f"{key} as in the snapshot", row is not None and (row["lamports"], row["owner"], bool(row["executable"]), row["data_sha256"]) == (
            real.lamports, real.owner, real.executable, hashlib.sha256(real.data).hexdigest()))
        compared += 1
    epochs = [k for k in handoff.state.session["scope"] if k in after.accounts
              and handoff.assets.get_account_row(k)["rent_epoch"] != after.accounts[k].rent_epoch]
    reference = reference_fold(handoff.assets.event_log.iter_records(), genesis_hash=envelope["genesis"], checkpoint_slot=envelope["slot"],
                               prev_checkpoint_root=envelope["assets"]["prev_checkpoint_root"])
    need("the second way to compute the account index", reference["index_root"] == envelope["assets"]["index_root"])
    writes = [record for record in sources.cv_state_01(evidence) if record["kind"] == "write"]
    client, policy = CrustDasClient(handler=DasRpcHandler(handoff.assets)), asset_policy(envelope, envelope["checkpoint_id"], whole_chain=False)
    for key in handoff.state.session["scope"]:
        answer = client.query_verified("getAsset", {"id": key}, policy)
        need(f"a proved answer for {key}: {answer.verification_reason}", answer.verified)
    out = {
        "envelope": envelope, "envelopes": len(handoff.envelopes),
        "accounts_at_the_start": envelope["source"]["startup"]["accounts"], "account_writes": len(writes),
        "writes_with_their_transaction": sum(w["transaction"] is not None for w in writes),
        "accounts_equal_to_the_snapshot_of_slot_72": compared, "accounts_gone_there_too": tombstones,
        "rent_epochs_that_differ_from_that_snapshot": epochs,
        "equal_block_index_in_research_crust_indexer": True, "equal_block_index_in_pull_request_1378": True,
    }
    restart(folder, handoff)
    return out


def tokens(folder: Path) -> dict[str, Any]:
    handoff = build(folder, sources.tokens())
    envelope, fixture = handoff.envelope(), json.loads(sources.TOKENS.read_text())
    alone = DasIndexStore(folder / "alone.sqlite", folder / "alone.jsonl", genesis_hash=envelope["genesis"], trust_level=TRUST)
    for event in fixture["events"]:
        alone.ingest_event(AccountChangeEvent.from_dict(event))
    sealed = alone.seal_checkpoint()
    alone.close()
    for name in ("primary_root", "owner_index_root", "mint_index_root"):
        need(f"the {name} that crustDAS gets from the same fixture", getattr(sealed, name) == envelope["assets"][name])
    # crustDAS takes the fixture's word that it is complete. Its slots have holes that nothing explains, so here it is not.
    client = CrustDasClient(handler=DasRpcHandler(handoff.assets))
    answer = client.query_verified("getAsset", {"id": fixture["accounts"]["legacy_mint"]},
                                   asset_policy(envelope, envelope["checkpoint_id"], whole_chain=False))
    need("no answer from an index with gaps", not answer.verified and "INCOMPLETE_COVERAGE" in answer.verification_reason)
    restart(folder, handoff)
    return {"envelope": envelope, "same_account_index_as_crustdas_alone": True, "answers": "refused: INCOMPLETE_COVERAGE"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    with tempfile.TemporaryDirectory(prefix="crust-index-") as tmp:
        receipt = {"schema": "crust/index-handoff-receipt/v1", "agave_4_5_2_state": state(Path(tmp) / "state"),
                   "agave_4_3_2_tokens": tokens(Path(tmp) / "tokens")}
    text, path = json.dumps(receipt, indent=1, sort_keys=True) + "\n", HERE / "receipt.json"
    if write:
        path.write_text(text)
    need("receipt.json is what this makes", path.read_text() == text)
    print(json.dumps({k: v["envelope"]["checkpoint_id"] for k, v in receipt.items() if k != "schema"}, indent=1))


if __name__ == "__main__":
    main()
