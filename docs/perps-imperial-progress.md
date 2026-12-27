# Crust Perps × Imperial: research progress and next milestones

**Snapshot: 2026-12-27, 14:58 ET.** Independent research, not an Imperial partnership, integration announcement, trading service or deployed-code proof. All current execution evidence concerns fictional offline fixtures. The objective is to help Solana perpetuals users benefit from less compute, lower execution overhead, faster transactions and, above all, hardened, formally verifiable software. Actual user fee or latency savings are not yet measured.

## Shared architecture and receipts

The merged foundations [#723](https://github.com/Solizardking/Crust/pull/723), [#724](https://github.com/Solizardking/Crust/pull/724) and [#769](https://github.com/Solizardking/Crust/pull/769) provide a common fixed-point accounting record schema, explicit units and provenance, checked numeric arithmetic, ABI exports, deterministic replay and read-only schema/evidence discovery in Crust MCP.

The [local LiteSVM receipt](../research/crust-perps/receipts/litesvm.json), using solders 0.29.0, records these isolated arithmetic-kernel observations:

| Kernel | ELF bytes | Observed CU |
| --- | ---: | ---: |
| Imperial wide fee | 1,544 | 31–36 |
| Crust Perps fee floor | 1,560 | 37–70 |
| Crust Perps funding floor | 1,656 | 48–81 |

Ten cases across three kernels matched their interpreter checks; full multi-function accounting/event models are not yet supported by this sBPF lowering path. No production fees, network latency, venue performance or full-program proof are established by these observations.

## Bounty progress

The [canonical ledger](../bounties/ledger.json) is authoritative; this dated snapshot is not a live board. Ten slots are committed at 0.25 SOL each (2.50 SOL); five accepted (1.25 SOL), three active (0.75 SOL), two open (0.50 SOL), zero paid. Deadline: January 6, 2027, under original published terms. Acceptance does not mean payment or escrow.

| Lane | Status | Evidence / next step |
| --- | --- | --- |
| [PERPS-01 #759](https://github.com/Solizardking/Crust/issues/759) | Active | Mamco1ntrg: [#839](https://github.com/Solizardking/Crust/pull/839), recreated exact-head review pending; author reports 25/25 schema checks and 12 tests. |
| [PERPS-02 #760](https://github.com/Solizardking/Crust/issues/760) | Active | gkoike-mainu: synthetic accounting parity submission pending. |
| [PERPS-03 #761](https://github.com/Solizardking/Crust/issues/761) | Accepted | GalleylaCryptoCurrancy: [#778](https://github.com/Solizardking/Crust/pull/778), 21/21 independent replay checks, twice, byte-identical. |
| [PERPS-04 #762](https://github.com/Solizardking/Crust/issues/762) | Open | Host performance, many applications; choose one eligible contributor and separate cold-load and replay timings. |
| [PERPS-05 #763](https://github.com/Solizardking/Crust/issues/763) | Accepted | webski101: [acceptance receipt](https://github.com/Solizardking/Crust/issues/763#issuecomment-8099851558), 633/633 parity, 6/6 negative replay, identical LiteSVM receipt. |
| [IMP-01 #764](https://github.com/Solizardking/Crust/issues/764) | Active | bebek22-jpg: [#785](https://github.com/Solizardking/Crust/pull/785), refreshed branch now mergeable; prior independent 17/17 documentation pins, new head 41/41 manifest and 11 tests author-reported. Exact-head review remains. |
| [IMP-02 #765](https://github.com/Solizardking/Crust/issues/765) | Open | Checked market-record normalization; multiple new-contributor applications awaiting selection. |
| [IMP-03 #766](https://github.com/Solizardking/Crust/issues/766) | Accepted with notes | eliviafiaa-ai: [#789](https://github.com/Solizardking/Crust/pull/789), 13/13 tests, 2,280 fictional arithmetic comparisons; PR remains open and has a merge conflict. |
| [IMP-04 #767](https://github.com/Solizardking/Crust/issues/767) | Accepted | deveshreddyp: [#784](https://github.com/Solizardking/Crust/pull/784), 39/39 independent file hashes and 11/11 tests. |
| [IMP-05 #768](https://github.com/Solizardking/Crust/issues/768) | Accepted | franklin52448-max: [#796](https://github.com/Solizardking/Crust/pull/796), 41 independent file hashes and 11/11 tests. |

## Next engineering milestones (proposed, not funded or assigned)

1. Resolve the existing review queue: exact-head review of #785 and #839, preserve all existing manifest pins, and reconcile #789's already accepted scoped evidence with its unmerged change through a clean contributor refresh. Hosted CI failures remain distinct from local checks.
2. Complete PERPS-02, select one eligible developer per open lane, and keep original eligibility and reward terms. PERPS-04 should compare identical synthetic workload and outcomes with separate cold load, parse, arithmetic, replay and serialization measurements. IMP-02 should preserve absent, null and explicit zero as distinct states and document units.
3. Extend reviewed Crust accounting models into compiler-produced, locally replayable native programs. Publish independently reproducible CU, ELF size, toolchain, input/output hashes, and checked scope. Compare an equivalent pinned baseline before making any speedup or cost claim.
4. Develop scoped mathematical specifications for conservation, rounding, authorization boundaries and state-transition correctness using independent references and formal checking. Keep proof assumptions, source and emitted-byte correspondence, and unproved portions explicit. A passing fixture or model proof is not a proof of an entire deployed protocol.
5. Prepare an independent review package and read-only demo in Studio/MCP using fictional records only. Collaborate with interested ecosystem teams on public documentation, reproducible evidence and a separately scoped, authorized evaluation before any deployment or live integration is considered.

No live APIs, order execution, signing, wallets, funds, exploitation or production changes are in this update. No automatic bounty activations, accepted-slot changes, or payouts. Claims only through [crust.trade/claim](https://crust.trade/claim) according to the original terms; no DMs. Public research discovery: [crust.trade](https://crust.trade). AI-assisted progress documentation; no new runtime testing or proofs run for this update.
