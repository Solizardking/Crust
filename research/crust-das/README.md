# crustDAS — Proof-Backed Solana Digital Asset Standard (DAS-0 + DAS-1 Slice)

Self-hosted, offline-first DAS-compatible asset data layer for Crust. Implements the
open Metaplex Digital Asset Standard (DAS-0 + DAS-1 vertical slice) for **SPL Token
legacy** and **SPL Token-2022** mints and token accounts with machine-checkable Merkle
receipts (`crust/das-query/v2`) and a Lean 4.36.0 formal model — **without calling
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
- `crust_das/` — Core Python package: `schema.py`, `decoders.py`, `merkle.py`, `projection.py`, `query.py`, `event_log.py`, `index_store.py`, `verifier.py`, `reference.py`, `rpc_server.py`, `sdk_client.py`.
- `lean/` — Lean 4.36.0 formal model (`CrustDas/Model.lean`, `CrustDas/TreeSize.lean`, `CrustDas/Consistency.lean`, `CrustDas/CheckAxioms.lean`, 19 kernel-checked theorems).
- `fixtures/` — Immutable local fixtures (`synthetic_lifecycle.json`, `local_agave_fixture.json` captured from local Agave 4.3.2, `openrpc_method_vectors.json`, `FIXTURE-MANIFEST.json`).
- `tests/` — Comprehensive offline test suite covering layouts, malicious TLVs, ordering/gaps/forks/tombstones/crash-injection vs reference, query negatives, fixture hash verification, Lean kernel check, JSON-RPC + SDK quotas and fallback badge policy.
- `replay.py` — Deterministic offline replay & receipt generator (`receipt-v3.json`; `receipt.json` and `receipt-v2.json` are from earlier versions, kept as they were).
- `spl-compare/` — The decoder against the published SPL crates on 400,000 generated accounts.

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

### The decoder against the SPL crates
```bash
cd research/crust-das/spl-compare
cargo build --release --locked
python3 compare.py target/release/crust-das-spl-compare --count 400000 --out receipt.json
```

## What the second version changed

An independent run of the first version reproduced its 17 tests, 14 theorems, fixture hashes and index
roots. The same roots still come out. It also found that receipts could be forged and that ordinary
accounts were refused:

| Found in the first version | Now |
|---|---|
| The verifier compared only ids (and mint and owner of token accounts). A server could change a supply, a balance or an amount, or drop the next page's cursor, and the answer still verified. | The verifier computes the whole answer again from the proved rows and compares every byte. |
| `getAssets` accepted `null` for an asset whose membership it had just proved. | The same; `asset_status` also says why an asset is null: absent, closed, unsupported layout, or no token account. |
| The decoded fields in a row were the indexer's word. | A receipt carries the account's bytes. The verifier checks their hash and decodes them itself. |
| An entry in the owner or mint index could disagree with the account. | Each returned entry is checked against the proved row. |
| The root does not commit to the number of leaves, and nobody checked the claimed number. A server could "prove" that the last keys of a tree are absent. | Paths that do not fit the claimed size are refused, and a range that ends at the end of the tree shows the last leaf. Proved in `lean/CrustDas/TreeSize.lean`. |
| Trust level and completeness came from the receipt. | They come from whoever supplies the checkpoint; without them a receipt is refused. |
| The client did not check that a receipt answers its own question. | It does. |
| An account whose mint authority, freeze authority or delegate had been removed was refused, because SPL leaves the old key's bytes there. Of 200,000 well-formed generated accounts the decoder refused 139,371. | It reads what the published crates `spl-token-interface` 3.0.0 and `spl-token-2022-interface` 4.0.0 read: 400,000 generated accounts, no difference. Layouts that SPL accepts and no SPL instruction writes are still refused, and counted by reason. |
| A multisig, an account not yet initialized, or a conflicting event was written to the journal and then refused, so that the journal could never be replayed again. | Such accounts are kept as `unsupported_layout`; a refused event never reaches the journal. |
| Two rooted blocks in one slot, a checkpoint slot older than its accounts or than the last checkpoint, and an index reopened under a higher trust level were accepted. | All refused. |
| An unknown mint showed supply 0 and 0 decimals. | `null`. |
| Every proof of a list held even if an account had no entry in the owner or mint index at all. Lean: `range_checks_do_not_see_a_missing_entry`. | Sealing compares both indexes with all the accounts and refuses. `crust_das/audit.py` does the same from the raw accounts, for anybody who has them. A list is accepted as complete only under a policy that says this was done (`checkpoint_indexes_checked`); otherwise `INDEX_NOT_CHECKED`. |

Still open: the captured local-Agave fixture repeats each block's own hash as its parent's
(`unlinked_slots` lists them), so nothing shows that its blocks are on one chain, and its
`complete_domain` covers only the accounts that were captured.

`replay_idempotent` in `Model.lean` says only that a value equals itself. `replay_again_changes_nothing` in
`Consistency.lean` is the statement one would expect from the name: after a journal was taken, all of it or any part
of it in any order changes nothing. It is about the Lean model of the fold; that the Python code does the same is
tested, not proved.

## AI Disclosure

This research slice was developed with AI assistance (Clawd / Grok Bot). No `Signed-off-by` trailer was added on the owner's behalf; owner review and human DCO sign-off are required before merging.
