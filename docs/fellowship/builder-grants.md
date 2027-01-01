# Crust Fellowship — builder grants (PROPOSAL)

**Status: PROPOSAL dated 26 December 2026. Not funded. Not live.**
Every amount on this page is **PROPOSED**. Owner approval is required
before any issue, ledger row, activation, or payout.

Crust is an independent community project. It is not affiliated with
Toly, Solana, Imperial, or any third party. A prior Percolator bounty
inspired paying the work forward. That history is not an endorsement.

This draft does not change existing accepted rewards, terms, or due
dates. Canonical unpaid commitments remain the 126 slots / 31.50 SOL
recorded in [`bounties/ledger.json`](../../bounties/ledger.json). See
[board-reconciliation.md](board-reconciliation.md).

Keep **one active paid slot per contributor**. Stars and forks are
voluntary. They are not technical evidence and must not retroactively
change terms.

Do not duplicate `BUILD-01`..`BUILD-10` (issues #725–#734) or any
existing acceptance. Those BUILD issues and unmerged PR
[#736](https://github.com/Solizardking/Crust/pull/736) are a separate
owner decision. They are not fellowship slots.

## Scope that stays offline first

First-stage work is an offline model, bounded inputs, and fictional
balances. Reuse existing Crust models where they already cover the
primitive. A model proof is not a live-system security audit. Never claim
full formal verification where only scoped properties are proved.

Required evidence for a proposed grant:

- plain-language semantics
- specified invariants
- reference oracle on synthetic data
- fresh build receipt
- deterministic fixtures
- documentation
- Apache 2.0 license and DCO `Signed-off-by`
- AI usage disclosure
- independent review
- honest limitations

No mainnet deploy, signing, broadcast, custody, transfer, or treasury
movement is part of this proposal. No keys are requested or stored.

## Core primitive microgrants — PROPOSED

**PROPOSED:** 1–3 SOL each, milestone-based.
**PROPOSED pilot:** four grants at 2 SOL = **8 SOL**.

Prioritize:

- escrow
- vesting
- staking bookkeeping
- constant-product AMM arithmetic
- account lifecycle
- permissioned registries
- useful nonfinancial starter programs

These amounts are larger than the current 0.25 SOL board slots. They
stay **PROPOSED** until the owner approves a combined budget and a
ledger change. They are not added to `bounties/ledger.json` in this
draft.

## Compiler quality and evidence bounties — PROPOSED

**PROPOSED pilot:** five awards at **0.25–1 SOL** each. Exact budgets
are subject to owner approval. A planning range for five awards is
**1.25–5.00 SOL PROPOSED**.

Eligible work, using benign synthetic programs only:

- ordinary compiler correctness
- diagnostics
- deterministic builds
- proof-statement fidelity
- scoped mathematical counterexamples over standalone toy expressions
- independent blind performance replication

This track does not include exploit research or security-challenge work.
Security-sensitive findings stay in private responsible disclosure
([SECURITY.md](../../SECURITY.md)).

Overlap check: current compiler and benchmark lanes already exist.
Proposed awards must not reopen accepted slots or invent a second ID for
work already funded.

## Biweekly Crust Build Sprint — PROPOSED

**PROPOSED:** 5 SOL pool every two weeks. **Not recurring** until
treasury approval.
**PROPOSED:** one pilot sprint.
**PROPOSED split:** 2.5 / 1.5 / 1 SOL.

Scoring, published with the harness **before** any contest:

| Weight | Criterion |
| ---: | --- |
| 40% | Correctness and evidence |
| 25% | Compute units on the same workload |
| 20% | Binary size |
| 15% | Developer experience and docs |

The sprint is a proposal. No contest is open. No prize is announced as
funded.

## Relationship to deployment sponsorship

The **1.50 SOL** DEP research-bounty proposal in
[deployment-sponsorship.md](deployment-sponsorship.md) is separate from
the **PROPOSED 50 SOL** deployment sponsorship pool unless the owner
expressly includes it in an approved combined budget.

## Proposed budget table (all amounts PROPOSED)

Existing board commitments are listed only so they are not mixed into
new proposal totals.

| Track | Amount | Status |
| --- | ---: | --- |
| Existing unpaid board commitments (canonical ledger) | 31.50 SOL | Already recorded; unpaid; unchanged |
| Core primitive microgrants pilot (4 × 2 SOL) | 8.00 SOL | PROPOSED |
| Compiler quality and evidence pilot (5 × 0.25–1 SOL) | 1.25–5.00 SOL | PROPOSED |
| One Build Sprint pilot | 5.00 SOL | PROPOSED; not recurring |
| DEP-01..DEP-06 research bounties (6 × 0.25 SOL) | 1.50 SOL | PROPOSED; separate from the 50 SOL pool |
| Deployment sponsorship pool | 50.00 SOL | PROPOSED; not a verified balance |

Do not add these PROPOSED rows to funded slot counts.

## Open owner decisions

1. Whether BUILD-01..10 issue text and unmerged PR #736 become ledger slots.
2. Whether PL-06..11 issue text becomes ledger slots.
3. Whether any fellowship track is approved, and at what exact amounts.
4. Whether the 1.50 SOL DEP research proposal is inside or outside a combined budget with the 50 SOL sponsorship pool.
5. Treasury source, reserve policy, and whether a segregated vault is warranted. No multisig or vault address is named in current project records reviewed for this draft. If a later record names one, treat it as unverified until the owner confirms it.
