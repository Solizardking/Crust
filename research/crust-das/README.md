# crustDAS — Proof-Backed Solana Digital Asset Standard (DAS-0 + DAS-1 Slice)

Self-hosted, offline-first DAS-compatible asset data layer for Crust. Implements the
open Metaplex Digital Asset Standard (DAS-0 + DAS-1 vertical slice) for **SPL Token
legacy** and **SPL Token-2022** mints and token accounts with machine-checkable Merkle
receipts (`crust/das-query/v1`) and a Lean 4.36.0 formal model — **without calling
Helius RPC/API or any hosted provider as a source of truth**.

## Scope & Honest Limitations

- **Supported methods (DAS-1):** `getAsset`, `getAssets` (plus compat alias `getAssetBatch`), `getAssetsByOwner`, `getTokenAccounts`, and Crust extension `getCrustAssetEvidence`.
- **Unsupported methods (explicit `-32051` JSON-RPC error):** `getAssetProof`, `getAssetProofs`/`getAssetProofBatch`, `getAssetsByGroup`, `getAssetsByCreator`, `getAssetsByAuthority`, `searchAssets`, `getAssetSignatures`/`getSignaturesForAsset`, `getGrouping`, `getNftEditions`. See `SPEC-COVERAGE.json`.
- **Supported asset kinds:** SPL Token legacy mints (82B) & token accounts (165B); SPL Token-2022 mints & accounts with canonical TLV validation. Confidential transfer balances are never fabricated (`amount: null`).
- **Unsupported asset kinds:** Metaplex Token Metadata (DAS-2), Metaplex Core (DAS-2), Bubblegum v1/v2 compressed NFTs (DAS-3).
- **Root trust:** `index_root` is a **Crust index commitment**, not a Solana bank hash or consensus finality proof. See `TRUST-MODEL.md`.
- **Zero external dependencies:** Pure Python 3 standard library (`sqlite3`, `hashlib`, `struct`, `http.server`) + reuse of `research/lib-02-solana-spl-types/solana_spl_types.py` + Lean 4.36.0.

## Directory Layout

- `SPEC-COVERAGE.json` — Machine-readable method, parameter, asset-kind, extension, and upstream-pin manifest.
- `TRUST-MODEL.md` — Separated inclusion, completeness, source-authenticity, and finality guarantees.
- `crust_das/` — Core Python package: `schema.py`, `decoders.py`, `merkle.py`, `event_log.py`, `index_store.py`, `verifier.py`, `reference.py`, `rpc_server.py`, `sdk_client.py`.
- `lean/` — Lean 4.36.0 formal model (`CrustDas/Model.lean`, `CrustDas/CheckAxioms.lean`, 14 kernel-checked theorems).
- `fixtures/` — Immutable local fixtures (`synthetic_lifecycle.json`, `local_agave_fixture.json` captured from local Agave 4.3.2, `openrpc_method_vectors.json`, `FIXTURE-MANIFEST.json`).
- `tests/` — Comprehensive offline test suite covering layouts, malicious TLVs, ordering/gaps/forks/tombstones/crash-injection vs reference, query negatives, fixture hash verification, Lean kernel check, JSON-RPC + SDK quotas and fallback badge policy.
- `replay.py` — Deterministic offline replay & receipt generator (`receipt.json`).

## Quickstart & Independent Replay

### Linux x86-64 (reproduced in this PR)
```bash
cd research/crust-das
python3 -m unittest discover -s tests -v
cd lean && lake build && lake env lean CrustDas/CheckAxioms.lean
cd .. && python3 replay.py
```

### Mac ARM64 (owner-only — NOT RUN in this PR)
```bash
git checkout research/crust-das-m0
cd research/crust-das
python3 -m unittest discover -s tests -v
(cd lean && lake build && lake env lean CrustDas/CheckAxioms.lean)
python3 replay.py
```
*(Optional: to regenerate `fixtures/local_agave_fixture.json` on Agave 4.5.2 on Mac ARM64, point `AGAVE_BIN` at your local 4.5.2 install and run the local-only capture script; never fund or use public wallets.)*

## AI Disclosure

This research slice was developed with AI assistance (Clawd / Grok Bot). No `Signed-off-by` trailer was added on the owner's behalf; owner review and human DCO sign-off are required before merging.
