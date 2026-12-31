# Crust Lean Indexer (I0–I2)

Independent proof-oriented offline block & transaction vertical slice (`crust/chain-index/v1`).
Reconciled with #1378 (`research/lean-indexer-m0`) and #1370 (`research/crust-das`).

## Scope & Honest Boundaries
- **CV-STATE-01 pinned local capture**: 68 blocks (slots 5..72), 162 included transactions, 6 excluded simulation refusals. Capture used `confirmed` commitment and omitted `previousBlockhash` (labeled `confirmed-local`, never finalized).
- **Synthetic finalized-reported fixture**: exercises strict `parentSlot` and `previousBlockhash` verification against an explicit anchor.
- **SQLite WAL storage**: single-writer `BEGIN IMMEDIATE`, `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=FULL`, atomic block+tx insert, rollback on conflict, durable monotonic checkpoints, deterministic Merkle inclusion witnesses.
- **Lean 4.36.0 proofs (`lean/CrustIndexer/Model.lean`)**: 16 theorems (12 axiom-free, 4 using only `propext`; zero `sorry`/`admit`/`native_decide`). Abstract model proofs only — NOT executable SQLite/Python refinement and NOT Solana consensus.

## Reproducible Commands
```bash
cd research/crust-indexer
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean CrustIndexer/CheckAxioms.lean)
python3 replay.py
shasum -a 256 -c SHA256SUMS
```
