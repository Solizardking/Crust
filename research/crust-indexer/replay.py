"""Deterministic offline replay of CV-STATE-01 (68 blocks, 162 txs, 6 excluded simulations)
and a strict synthetic finalized-reported fixture with explicit parent hash chain."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from indexer import ChainIndexStore, IndexedBlock, IndexedTx, load_cv_state_01  # noqa: E402


def build_synthetic_finalized(db_path: str | Path) -> dict:
    genesis = "4GQYoiRybvtYxREf95GzeJiVRWZBVViWxg2WMVmkmBjM"
    anchor_hash = "11111111111111111111111111111111"
    store = ChainIndexStore(
        db_path,
        genesis=genesis,
        commitment="finalized-reported-fixture",
        source_sha256="a" * 64,
        anchor_slot=99,
        anchor_blockhash=anchor_hash,
    )
    bh100 = "22222222222222222222222222222222"
    bh101 = "33333333333333333333333333333333"
    store.ingest_block(IndexedBlock(
        genesis=genesis,
        slot=100,
        blockhash=bh100,
        parent_slot=99,
        previous_blockhash=anchor_hash,
        transactions=(
            IndexedTx(signature="11" * 64, ordinal=0, wire_sha256="aa" * 32, version="legacy", program_ids=("11111111111111111111111111111111",)),
        ),
    ))
    store.ingest_block(IndexedBlock(
        genesis=genesis,
        slot=101,
        blockhash=bh101,
        parent_slot=100,
        previous_blockhash=bh100,
        transactions=(
            IndexedTx(signature="22" * 64, ordinal=0, wire_sha256="bb" * 32, version="v0", program_ids=("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",)),
        ),
    ))
    store.write_checkpoint()
    receipt = store.status_receipt()
    store.close()
    return receipt


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        cv_db = Path(tmp) / "cv_state_01.sqlite"
        store = load_cv_state_01(cv_db)
        cv_receipt = store.status_receipt()
        b72 = store.get_block_with_proof(72)
        store.close()
        syn_receipt = build_synthetic_finalized(Path(tmp) / "synthetic_finalized.sqlite")
    out = {
        "cv_state_01": cv_receipt,
        "cv_state_01_block_72_witness_ok": b72["inclusion_witness"]["verified_locally"],
        "synthetic_finalized_fixture": syn_receipt,
    }
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
