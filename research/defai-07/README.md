# DEFAI-07 · reBase public-claim evidence matrix

Slot `DEFAI-07` from [issue #820](https://github.com/Solizardking/Crust/issues/820). One slot,
0.25 SOL or USDC equivalent for accepted work; a commitment is not escrow and not a
payment. Independent, read-only documentary review: no affiliation, no safety
endorsement, no live testing, no wallet, no transaction.

Sources are two public documents trees, read on 2026-12-27 and pinned by revision and
SHA-256: `rebasedag/rebase-protocol` at `21067e0c5433e5dcde1573f72913d26c8b1112b8`
(the repository) and the pages under <https://rebase.ag/docs> where they restate the same
material. Nothing here was queried on a cluster.

## What the matrix answers

For each public claim about the release:

1. **What the source says** (quoted, with file and line);
2. **Which kind of evidence it is** — `DOCUMENTED` (a document states it),
   `MODEL_PROOF` (a machine-checked statement about a named model, under listed
   assumptions), `DEPLOYMENT_RECORD` (a recorded deployment identity: slot, signature,
   byte count, SHA-256), or `UNKNOWN` (no public evidence found);
3. **What it does not establish** — in particular the gap between a model proof,
   a deployment hash and the actual compiled program.

## Matrix

| Id | Claim (short) | Source | Class | Does not establish |
|---|---|---|---|---|
| M-01 | “Both reBase programs are immutable.” | README.md L21 | DOCUMENTED | That the authorities are null on-chain today; no cluster was queried |
| M-02 | Finalization tx removed both upgrade authorities at slot 484,348,360 | README.md L21; deployment.json `finalization` | DEPLOYMENT_RECORD | That the transaction is confirmed as described (document record only) |
| M-03 | Deployment record confirms unchanged payloads and null authorities at slot 484,348,367 | README.md L21; deployment.json | DEPLOYMENT_RECORD | That a later upgrade is impossible; payload sizes/hashes identify the bytes |
| M-04 | Program hashes match the reproducible build | README.md L21; docs/testing.md | DOCUMENTED | That the build was repeated here (not run in this lane) |
| M-05 | Four Lean Client model proofs: farm/LP handover, rebase rates, settlement/treasury, price observer | proofs/README.md L3–L10 | MODEL_PROOF | Equivalence to compiled code; see M-07 |
| M-06 | “A proof establishes its Lean statement under the listed assumptions.” | proofs/README.md L14 | DOCUMENTED | That the assumptions hold on mainnet |
| M-07 | “Equivalence between the model and the Rust or compiled program remains unproved.” | proofs/README.md L14 | DOCUMENTED | — (it is the gap itself; recorded here as the residual unknown of every proof) |
| M-08 | Checker flagged unmodelled Solana system calls in every preflight | proofs/README.md L14 | DOCUMENTED | Whether any flagged call changes a result |
| M-09 | Anyone can request a price observation, settle a rebase, or trigger an eligible treasury trade | README.md “What a keeper does” | DOCUMENTED | That the permissionless call succeeds today (no live test) |
| M-10 | “Settlement is permissionless after 120 seconds.” | docs/protocol.md L22 | DOCUMENTED | That the timing holds in the deployed program |
| M-11 | Anyone can request payment of both protocol positions' LP fees to `Ei5R9…`; that address has no authority over either LP | docs/protocol.md L49 | DOCUMENTED | Who controls the destination address, or that it is not an upgrade authority elsewhere |
| M-12 | “A withdrawal closes the earning position and collects principal and whole earned token units together.” | docs/protocol.md L80 | DOCUMENTED | That a withdrawal cannot be delayed or blocked in practice |
| M-13 | “The mint metadata remains mutable.” | README.md L29 | DOCUMENTED | What the current metadata says or who can change it (authority not stated there) |
| M-14 | “Meteora DAMM v2 is an external program with its own authority.” | README.md L29 | DOCUMENTED | That program's own behaviour or authority state |
| M-15 | Upgrade authority at deployment was `4Q48Sakf…` for both programs | deployment.json `upgrade_authority_at_deployment` | DEPLOYMENT_RECORD | Whether that key was used only for the recorded finalization |
| M-16 | Up-to-date on-chain state of both upgrade authorities and payloads | — | UNKNOWN | Nothing: no cluster query was made in this lane |
| M-17 | Whether the recorded handover/activation actually occurred on mainnet | — | UNKNOWN | Nothing: reported in a configuration file, not re-verified here |
| M-18 | Whether Mint authority sits where docs/“Activation” says after handover | docs/protocol.md “Activation” (L41) | DOCUMENTED / UNKNOWN on-chain | That it was executed as written |

No TVL or yield figure is used as safety evidence.

## Residual unknowns

- On-chain state of the upgrade authorities today (M-16) — no cluster was queried.
- Whether the recorded activation happened as described (M-17, M-18).
- The model-to-code gap (M-07): the proofs are statements about Lean models, not about the
  deployed bytecode; deployment hashes identify bytes, not correctness.
- Roles beyond what the documents state (who holds the mint authority at a given time).

## Files

| File | What it is |
|---|---|
| `README.md` | this matrix, the pins and the limits |
| `evidence-matrix.json` | the same rows in a machine-readable form |
| `validate_matrix.py` | stdlib check: required columns, known classes, ids unique, every row cites a pinned source or is UNKNOWN |

## Pinned sources

All at `rebasedag/rebase-protocol` @ `21067e0c5433e5dcde1573f72913d26c8b1112b8`, fetched 2026-12-27:

| Id | File | SHA-256 |
|---|---|---|
| S-01 | README.md | `1aada4e190f85ed72c8b9166250edb0beb7aacf991dbb519f14f58df553ae9e6` |
| S-02 | docs/protocol.md | `6984202f530037123312351fff868122a2ee087cefafe7f21374554b9e642aa1` |
| S-03 | proofs/README.md | `3750eb1f0789355e326a385bf5ce7359846758829199c667e59035799e698ed4` |
| S-04 | config/deployment.json | `c5a89843a805b9db9639de4dfd5d17efadab0786dbdfb5d4c0b25763c4df27b7` |
| S-05 | config/mainnet.json | `69ce93038fa08678837d39d045f68948c75ba9c02c8a6edfccc2dfea6de4f6be` |
| S-06 | docs/testing.md | `341d6cdf6916ace16d3d9d4ebc0f3dab51307138024bcca59387f8d136b92b40` |

Website docs page (<https://rebase.ag/docs>) is JavaScript-rendered and was not citable as
plain text; the repository documents above are the citable versions.

## Commands and versions

Python 3.12.3, standard library only, from the repository root:

```bash
python3 research/defai-07/validate_matrix.py research/defai-07/evidence-matrix.json
python3 research/defai-07/validate_matrix.py --self-test
```

## Limitations

- Read-only documentary scope: no target-specific vulnerability hunting, no live tests,
  no wallet, no transaction, no deployment.
- Absence of evidence is recorded as `UNKNOWN`, never as safe.
- Documents are snapshots from 2026-12-27; re-fetch and hash them to compare.
- Not affiliated with reBase; nothing here is a safety endorsement.

## AI assistance and sign-off

Drafted with an AI agent (FreeMilk); the contributor re-checked every quotation against
the pinned text. No upstream issues, PRs or comments were opened for this slot.

Signed-off-by: rayhanmaulana040519-source <rayhanmaulana040519-source@users.noreply.github.com>

License: same as this repository (Apache-2.0 for the language and tools).
