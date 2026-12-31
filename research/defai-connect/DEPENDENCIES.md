# CONNECT C0 — Mapped Dependency Inventory

Verified against `github.com/Solizardking/Crust` on December 31, 2026 (`main` at `a29d065e5a0bc01d59aac9da5b3140abcb6e2c10`).
Contributor-reported figures are kept strictly separate from independently reproduced checks. No contributor PRs, ledger entries, assignments, or bounty terms were modified.

## 1. DeFAI Tracks (DEFAI-01 .. DEFAI-07)

| Track | PR / Issue | Verified GitHub State (Dec 31, 2026) | Pinned Head / Merge SHA | Contributor-Reported vs Independently Reproduced | C0/C1 Integration Role |
|---|---|---|---|---|---|
| **DEFAI-01** | PR [#817](https://github.com/Solizardking/Crust/pull/817) | OPEN (accepted on ledger) | `5c317bd73a` | Brief notes 15 tests independently reproduced against pinned official stake reference | Read-only native stake lifecycle classification & authority/lockup rules (consumed via pinned interface; PR untouched) |
| **DEFAI-02** | PR [#865](https://github.com/Solizardking/Crust/pull/865) | OPEN | `a3f49902ec` | Author reports 85 exact-ELF rules, 6,600 B, 12 Lean theorems, 10 sequences, 18 refusals (not re-executed from #865 here) | Checked integer stake accounting conservation & monotonic epoch replay rules (modeled + independently verified in Python & Lean) |
| **DEFAI-03** | Issue [#813](https://github.com/Solizardking/Crust/issues/813) | OPEN (active) | N/A (issue) | Active bounty; no merged PR yet | Deferred to C2 (Raydium/Orca provenance-aware farm discovery) |
| **DEFAI-04** | PR [#971](https://github.com/Solizardking/Crust/pull/971) | **MERGED** (accepted) | merge `47bde00455` (head `b4117b932e`) | Author reported 12 fictional epochs, 13 tests; code present on `main` under `research/defai/lp-accounting/` | Floor-rounding reward-share & dust remainder reference; global position-sum gap from #777 remains open for C2 |
| **DEFAI-05** | PR [#1000](https://github.com/Solizardking/Crust/pull/1000) | **MERGED** (accepted) | merge `76ff76c2a2` (head `c6b08258ea`) | Author reported 48 proof obligations, 18 replay cases, 30 tests; code present on `main` under `evidence/defai05-offline-devnet-studio/` | Reused `crust/defai05-human-controlled-plan/v1` unsigned preview schema & non-signing invariants |
| **DEFAI-06** | PR [#925](https://github.com/Solizardking/Crust/pull/925) | OPEN | `9ec8cfd1f3` | Brief notes 12/12 stdio checks and 4/4 control servers refused on fixture metadata | Referenced for C3 provenance-aware read-only MCP schema extension |
| **DEFAI-07** | PR [#990](https://github.com/Solizardking/Crust/pull/990) | OPEN (active) | `fbf8b1668c` | Author reports 24 documentary evidence rows (#836 at `bd8f50f3b5` is competing historical submission) | Documentary provenance & unresolved exit-assurance risks only (C2); no live integration or yield claim |

## 2. Core Stacked & Sibling Draft PRs

| Component | PR / Branch | Verified State | Pinned SHA | Stacking / Reuse in C0/C1 |
|---|---|---|---|---|
| **crustDAS** | PR [#1370](https://github.com/Solizardking/Crust/pull/1370) (`research/crust-das-m0` -> `main`) | OPEN / DRAFT | `b1cfba5b2a2977e31908e99c020035eca6b97666` | Directly imported (`DasIndexStore`, `CrustDasClient`, `TrustedCheckpointPolicy`, `verify_receipt`) + real `local_agave_fixture.json` replayed in C1 |
| **crust-privacy (R0–R3)** | PR [#1371](https://github.com/Solizardking/Crust/pull/1371) (`research/crust-privacy-r0-r3` -> `research/crust-das-m0`) | OPEN / DRAFT | `5c551abc539297548418d2888c0538a62ef1b44c` | **Base branch for this PR.** Directly imported (`prove_scoped_asset_membership`, `verify_privacy_receipt`, `TrustedPolicySpec`); zero duplication |
| **Percolator M29–M33** | PRs [#1350](https://github.com/Solizardking/Crust/pull/1350) (`724cc49b08`), [#1351](https://github.com/Solizardking/Crust/pull/1351) (`17ee57231a`), [#1352](https://github.com/Solizardking/Crust/pull/1352) (`194c099ced`), [#1353](https://github.com/Solizardking/Crust/pull/1353) (`8490f7fd17`), [#1355](https://github.com/Solizardking/Crust/pull/1355) (`cd7f3afaeb`), [#1361](https://github.com/Solizardking/Crust/pull/1361) (`177ec23211`) | OPEN / DRAFT | See column | M30 (#1351) freshness/identity/confidence/quorum rules integrated as optional `REFERENCE_ONLY` price adapter |
| **Agent Kit** | `main:research/agent-kit/` | MERGED on `main` | `a29d065e5a` | SQLite WAL `BEGIN IMMEDIATE` + hash-chain journal and one-time owner approval binding pattern reused in `defai_connect/journal.py` |

## 3. Supporting PRs Verified

- **#546** (MERGED, `fec9d60322`): Crust Stake native foundation (10 scoped rules, 1,704 B ELF).
- **#599** (OPEN/DRAFT, `466d31770f`): Stake money rules (author-reported 50 rules, 10,000 ops; independent qualification pending).
- **#904** (`1d7861e4e8`) -> **#913** (`21554d9cda`) (OPEN): Stacked `reward_share` arithmetic (caller domain enforced in candidate; no complete formal proof or stake equivalence).
- **#777** (MERGED, `8b7c9bc3f3`): Crust LP compiled-byte research (74 scoped Z3 rules; global position-sum and multi-call pool authenticity gap remains open for C2).
- **#343** (MERGED, `dcde35c9c3`): Read-only farm MCP tools (offline education/evidence preview).
- **#959** (OPEN/DRAFT, `cd8aeefb6e`) & **#965** (OPEN/DRAFT, `3ae42ab514`): Read-only Devnet deposit-preview gate & pinned fictional lifecycle observations (no custody/signing).
- **#944** (OPEN/DRAFT, `1220c614db`): Original elastic-unit bookkeeping (reBase-inspired, not affiliated).
- **#1299** (MERGED, `d2282581f2`) & **#1310** (OPEN/DRAFT, `76c867cf8a`): Crust AMM pool & hardening guards (Devnet wallet writes remain disabled pending #1310 requalification).

## 4. Dependencies, Licenses, and Approval Blockers

- **Runtime dependencies:** Python 3.13 standard library only (zero third-party pip packages); Lean 4.36.0 standard library only (zero Mathlib or external Lake packages).
- **Approval blockers before merge or Devnet advancement:**
  1. Genuine human DCO sign-off and maintainer review on #1370, #1371, and this PR.
  2. Owner Mac ARM64 reproduction with pinned Agave 4.5.2 (this box ran Linux x86_64).
  3. Separate owner approval before any Devnet rehearsal wallet, funding, or live broadcast.
  4. Commercial oracle licensing decision (Pyth Pro / Chainlink Data Streams) before removing `REFERENCE_ONLY` labels.
