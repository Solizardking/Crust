# Crust Quantum Olympics — research inventory (v0.1 proposal)

Tracking: [#453](https://github.com/Solizardking/Crust/issues/453).
Source: [Solana Quantum Readiness Challenges](https://solana.com/quantum/readiness-challenges/), reviewed December 24, 2026.
This is an independent community research companion, not an official contest or endorsement.

| Challenge | Research topic | Evidence status |
|---|---|---|
| 01 — Harvest Now, Decrypt Later | Transaction envelope and provenance | Historical PQai snapshot indexed; independent replay pending |
| 02 — First Vector | Falcon wallet and transfer | Historical PQai snapshot indexed; independent replay pending |
| 03 — One-Time Vault | Hash-based signature authorization model | Historical PQai snapshot indexed; independent replay pending |
| 04 — Falcon Gate | Signature verification | Historical PQai snapshot indexed; independent replay pending |
| 05 — The Heavy Key | ML-DSA verification | Historical PQai snapshot indexed; independent replay pending |
| 06 — Quantum Swap | Authorization semantics, research scope only | Historical PQai snapshot indexed; independent replay pending |
| 07 — Airlock | Multi-scheme authorization model | Historical PQai snapshot indexed; independent replay pending |
| 08 — Crypto Agility | Key rotation model | Historical PQai snapshot indexed; independent replay pending |
| 09 — SPHINCS+ the Hard Way | SLH-DSA verification and evidence scope | Historical PQai snapshot indexed; independent replay pending |
| 10 — Q-Day Audit | Authority inventory and migration assumptions | Historical PQai snapshot indexed; independent replay pending |

## Historical evidence index

[inventory.json](inventory.json) is derived from the pinned [PQai v2 snapshot](https://github.com/Solizardking/pqai/blob/35b60b9e524e06b27a2f38c90e108c3ad4d39299/challenges/quantum-readiness/results-2026-12-22-v2.json). That record reports 10/10 official passes as observed on December 22, along with eight scored board metrics and seven retained transaction receipts. The official profile was not accessible during this review; live placement and receipt replay were not independently verified. The index deliberately preserves this distinction.

The inventory is a proposed input to the shared evidence catalog, not yet an entry in the published catalog or MCP. The existing catalog's versioning, checks and publication rules remain in effect.

## Benchmark track

Start with a benign offline arithmetic/hash workload and valid public vectors; measure size, local execution cost and build reproducibility using pinned compiler versions and identical inputs. Record source and artifact SHA-256, host, workload, time, outcome, reviewer and limitations. Separate official judge evidence from author-reported tests, local measurements and formal model results. Never convert a local CU figure into network throughput.

## Evidence and discovery

Reuse the existing evidence catalog and read-only research MCP. Publish only public research records with provenance, scope and an explicit review status. Link [PQai](https://github.com/Solizardking/pqai) and [Bunker Mode](https://github.com/Solizardking/bunker-mode) for relevant research after evidence review. A key commitment does not enforce a signature scheme.

## Boundaries

No execution, signing, deployment, wallet access, new funding, accounts, or contributor appointments. No private keys, cryptographic attacks, live target testing or real funds. The official challenge suite is devnet only and its verifier components are unaudited. No mainnet or quantum-security claims. This inventory establishes challenge names only; it does not assert completion, ranking, proof or independent reproduction. Any later benchmark or release requires separately reviewed evidence.

Related: #339, #351, #442, #453.
