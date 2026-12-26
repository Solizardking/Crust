# Board reconciliation — 26 December 2026

**Status: read-only snapshot of current `main` at `4eb7e4fb8`. This page
does not change `bounties/ledger.json`, `BOUNTIES.md`, or any funded slot.**

Canonical source: [`bounties/ledger.json`](../../bounties/ledger.json).
Generated board: [`BOUNTIES.md`](../../BOUNTIES.md). Both ledger copies
(`bounties/ledger.json` and `bounty-site/data/ledger.json`) are
byte-identical. SHA-256:
`2db2097804024b87e266f6a78b32769909d267536913b7824172991b7a37308f`.

Ledger `updated_at`: `2026-12-26T18:10:55Z`.
Ledger / board `synced_at`: `2026-12-26T04:45:27Z`. The GitHub activity
section of `BOUNTIES.md` is older than later ledger status edits. Slot
counts on the generated board currently match the ledger.

## Canonical counts

| Metric | Slots | Amount |
| --- | ---: | ---: |
| Total funded slots | 126 | 31.50 SOL committed |
| Accepted, awaiting payout | 90 | 22.50 SOL |
| Active (in progress or awaiting review) | 31 | 7.75 SOL |
| Open, unclaimed | 5 | 1.25 SOL |
| Paid | 0 | 0.00 SOL |

Every funded slot is 0.25 SOL. No slot has `status: paid`, a
`tx_signature`, or a `paid_at` value. Accepted is not paid.

The last reviewed plan snapshot already listed 126 / 90 / 31 / 5 / 31.50
SOL / zero paid. Later merges, including PR
[#750](https://github.com/Solizardking/Crust/pull/750) (fund PERPS-01..05
and IMP-01..05) and PR
[#770](https://github.com/Solizardking/Crust/pull/770) (link those slots
to issues #759–#768), are already reflected in this 126-slot ledger.
Subsequent acceptances (PERPS-03, PERPS-05, R17 tracks) kept the same
totals: 90 accepted, 31 active, 5 open.

Open funded slots: `BOT-04` (#667), `BOT-05` (#668), `PERPS-02` (#760),
`PERPS-04` (#762), `IMP-02` (#765).

## BUILD-01 through BUILD-10

Dedicated issues exist and are open:

| Slot | Issue | Title |
| --- | --- | --- |
| BUILD-01 | [#725](https://github.com/Solizardking/Crust/issues/725) | Bounded inventory counter |
| BUILD-02 | [#726](https://github.com/Solizardking/Crust/issues/726) | Points and rewards calculator |
| BUILD-03 | [#727](https://github.com/Solizardking/Crust/issues/727) | Task status state machine |
| BUILD-04 | [#728](https://github.com/Solizardking/Crust/issues/728) | Subscription usage ledger |
| BUILD-05 | [#729](https://github.com/Solizardking/Crust/issues/729) | Fixed-point unit and percentage library |
| BUILD-06 | [#730](https://github.com/Solizardking/Crust/issues/730) | Ticket reservation allocation |
| BUILD-07 | [#731](https://github.com/Solizardking/Crust/issues/731) | Bounded byte-record parser |
| BUILD-08 | [#732](https://github.com/Solizardking/Crust/issues/732) | Two-asset pool accounting teaching model |
| BUILD-09 | [#733](https://github.com/Solizardking/Crust/issues/733) | Deterministic batch accounting |
| BUILD-10 | [#734](https://github.com/Solizardking/Crust/issues/734) | Reusable stdlib contribution or builder template |

Each issue body says **Owner-approved commitment, not escrowed or paid**,
0.25 SOL, deadline 6 January 2027. The canonical ledger contains **no**
`BUILD-*` slot. PR
[#736](https://github.com/Solizardking/Crust/pull/736) (*Bounty board:
Native Crust Builder Challenge*) is **open and unmerged**. Its body
proposed a 126-slot ledger at an earlier snapshot (83 accepted / 25
active / 18 open). Current `main` already has 126 slots from other
funded families, without BUILD-01..10.

This proposal does **not** add BUILD slots, does **not** treat issue text
as a ledger acceptance, and does **not** duplicate BUILD IDs.

BUILD-01 (#725) already has public activation and queue comments. Those
comments are requests. They are not ledger activations.

## Other issue / ledger gaps

PL-06 through PL-11 issues [#752](https://github.com/Solizardking/Crust/issues/752)–[#757](https://github.com/Solizardking/Crust/issues/757)
are open and describe 0.25 SOL owner-approved commitments in issue text.
The ledger currently funds only `PL-01`..`PL-05` on #471. This proposal
does not add PL-06..11.

## Overlapping issues

Several funded slots share one GitHub issue by design (multi-slot
rounds). That overlap is recorded, not a duplicate ID:

- #108: `crust-108-t1`, `crust-108-t3`
- #235: `crust-235-1`..`3`
- #243: `crust-243-1`, `crust-243-2`
- #254: `crust-254-1`, `crust-254-2` (same contributor, two accepted slots)
- #259: `crust-259-1`, `crust-259-2`
- #305: `crust-305-1` active, `crust-305-2` accepted, `crust-305-3` active
- #321: `R3-01`..`R3-05`
- #339: `PQ-01`, `PQ-02`
- #444: `RERUN-01`..`03`
- #471: `PL-01` active, `PL-02`..`PL-05` accepted

No duplicate `slot_id` values exist in the ledger.

## One active slot and stale claims

No contributor currently holds two `active` ledger slots.

Several contributors hold accepted (payout-pending) slots **and** one
active slot. The recorded rule is one **active** assignment at a time.
Accepted work remains accepted until claimed.

`WINDOWS-01` (#485) is active and has `deadline: null`. Other slots use
`2026-12-30`, `2026-12-31`, or `2027-01-06`.

Ten active slots are still `activation_requested` rather than
`activated_pr_pending`: `CC-04`, `PL-01`, `CA-03`, `STK-01`, `STK-04`,
`BTC-R2`, `BTC-R3`, `CL-03`, `RAY-01`, `RAY-02`.

The fellowship preview must keep **one active paid slot per contributor**.
Queue comments on BUILD issues do not create a second active ledger slot.

## Compiler and benchmark lanes (unfunded by this proposal)

Current work already lives in `compiler/`, `research/crust-client/bench/`,
`benchmarks/`, and native receipts. Those lanes stay under their existing
docs and any already funded slots (for example PERPS host-performance
`PERPS-04`, still open). Proposed compiler-quality awards in
[builder-grants.md](builder-grants.md) are separate **PROPOSED** tracks.
They are not added to the ledger here.

## What this reconciliation does not do

- It does not add BUILD, PL-06..11, DEP, or fellowship slots to the ledger.
- It does not change accepted rewards, terms, or due dates.
- It does not treat GitHub issue text as a paid or funded board row.
- It does not count this fellowship proposal as funded slots.
