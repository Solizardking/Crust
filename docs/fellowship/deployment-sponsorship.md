# Crust Fellowship — deployment sponsorship (PROPOSAL)

**Status: PROPOSAL dated 26 December 2026. Not funded. Not live.**
Every amount on this page is **PROPOSED**. This work deploys nothing.

Crust is an independent community project. It is not affiliated with
Toly, Solana, Imperial, or any third party.

Public references used for planning (read-only; no deploy):

- [Deploying programs](https://solana.com/developers/docs/programs/deploying)
- [getMinimumBalanceForRentExemption](https://solana.com/developers/docs/rpc/http/getminimumbalanceforrentexemption)
- [Program deployment](https://solana.com/developers/docs/core/programs/program-deployment)
- [Squads docs](https://docs.squads.so/)

The deploying guide currently illustrates a mainnet rent quote of
**5,080 lamports per byte** as of October 2026, and notes that local
test networks can use a different rate. Live rates are
network-dependent. Local fixtures pin a labeled constant and do not
call RPC.

## DEP research track — PROPOSED

Each row is **PROPOSED 0.25 SOL**. Total **1.50 SOL PROPOSED**.
These IDs are unused in the canonical ledger. They are not funded
slots in this draft.

| ID | Proposed work | Amount |
| --- | --- | --- |
| DEP-01 | Deployment quote calculator: pinned binary sizes, program / programdata / buffer rent, fees and recoverable deposits | **0.25 SOL PROPOSED** |
| DEP-02 | Reproducible build manifest and artifact identity checker for benign starter programs | **0.25 SOL PROPOSED** |
| DEP-03 | Local and devnet lifecycle demonstration for a no-funds counter or registry; clean rebuild, repeat, documented authority setup | **0.25 SOL PROPOSED** |
| DEP-04 | Independent rehearsal / evidence review for a starter template, including reproducible receipts and limitations | **0.25 SOL PROPOSED** |
| DEP-05 | Studio-facing deployment preparation UI: read-only status and cost estimate; no signing or secret collection | **0.25 SOL PROPOSED** |
| DEP-06 | Public program directory and provenance cards: source, compiler pin, ELF hash, evidence scope, network status | **0.25 SOL PROPOSED** |

DEP-03, if later approved, may rehearse on local or documented devnet
fixtures only after a separate owner decision. This first-session draft
includes a local quote fixture and a provenance manifest. It does not
deploy, sign, or collect secrets.

The 1.50 SOL DEP research proposal is separate from the 50 SOL
sponsorship pool unless the owner expressly includes it in an approved
combined budget.

A first-session local calculator and fictitious fixtures are in
[`tools/fellowship_quote.py`](../../tools/fellowship_quote.py) and
[`fixtures/fellowship/`](../../fixtures/fellowship/). They are design
artifacts for DEP-01 / DEP-02 / DEP-06. They are not an accepted bounty
delivery and not a live quote service.

## Deployment sponsorship pool — PROPOSED

**50 SOL is a proposal, not a verified balance.**

Small binaries may require around **0.04 SOL** in storage deposits.
That figure is not a universal deployment price. Using the planning
heuristic only:

- 50 / 0.04 = **1,250** permanent-deposit equivalents, before fees,
  buffers, other accounts, and reserves.

Aim at hundreds of deployments. Do not promise a fixed count.

Storage deposits are recoverable under the relevant account and
authority rules. They are not necessarily fees. Closing an upgradeable
program can reclaim allocated SOL when the authority rules allow it.
Making a program immutable, or losing authority, changes recoverability.

**Planning example, not a guarantee:**

- Reserve **10 SOL** for contingency and fees.
- Leave **40 SOL** available for capped deployment grants.
- At an average all-in **0.10 SOL**, that is **400** grants.
- At an average all-in **0.20 SOL**, that is **200** grants.

**PROPOSED pilot:** up to **10** eligible deployments, each with an
individually approved cost cap.

Track separately:

- peak working capital, including temporary buffers
- unrecovered deposits
- recovered deposits
- fees
- outstanding commitments

Do not count expected fee inflow or refundable deposits as available
cash.

## Mainnet readiness gate (mandatory)

This proposal deploys nothing. Any later mainnet deployment would still
need all of the following, and a separate owner approval for each
financial action:

1. Source commit
2. Compiler and build environment
3. Binary digest
4. Byte size
5. Proof scope
6. Independent rebuild and replay
7. Release / CI gates and an isolated rehearsal
8. Independent security review
9. Upgrade authority and recovery plan
10. Read-only deployment quote that distinguishes locked capital from fees
11. Owner approval of each mainnet deployment and each financial action
12. Verification of the finalized program ID before any live display

Never claim full formal verification where only scoped properties are
proved.

GitHub Actions on this repository is currently blocked by an account
billing lock. Local verification is the available check. A job that
never started is not a passed gate.

## Squads treasury notes — proposed source only

Squads documents multisig accounts, sub-accounts, spending limits, and
proposal approval on Solana ([docs.squads.so](https://docs.squads.so/)).
This draft treats Squads as a **proposed source** for later owner
review. It does not create a Squad, change a signer, threshold, or
upgrade authority, or name a vault.

Current project records reviewed for this draft do **not** name a
multisig or vault address. Do not guess one. If a later record names
one, report it as unverified and ask the owner to confirm.

Proposed budget register, in lamports (and separate USDC units where
applicable):

- existing unpaid commitments
- approved available reserves
- proposed funding by track
- deployment working capital
- recoveries
- fees
- actual finalized payouts

Agents may assemble non-executing payout records and read-only
reconciliation reports. They may not authorize or execute transfers.
No payout is recorded as paid until a finalized receipt matches the
approved record.

A dedicated sub-budget or segregated vault is a recommendation **only
after owner review**.

Read-only drafts:

- treasury dashboard fixture: [`fixtures/fellowship/treasury-reconciliation.example.json`](../../fixtures/fellowship/treasury-reconciliation.example.json)
- proposed reserve policy and exception process: below

### Proposed reserve policy (PROPOSED)

- Keep existing unpaid board commitments (31.50 SOL recorded) in a
  separate bucket from any new PROPOSED fellowship amounts.
- Keep the 50 SOL sponsorship figure unverified until the owner confirms
  a balance.
- Hold the 10 SOL contingency/fee reserve outside grant caps.
- Record temporary buffer deposits as working capital until recovered.
- Count a payout only after a finalized receipt matches the approved
  record.

### Exception process (PROPOSED)

| Case | Proposed handling |
| --- | --- |
| Failed payout | Leave status unpaid. Record the failure. Do not retry as a new obligation. |
| Duplicate payout attempt | Reject the second record. Keep the first approved record. |
| Disputed payout | Freeze the slot in review. Do not mark paid. Owner decides. |
| Receipt mismatch | Treat as unpaid. Reconcile lamports, recipient, and slot ID. |

## Feature-flagged status schema

Canonical ledger statuses remain `open`, `active`, `accepted`, `paid`.
A separate example schema with `proposed`, `approved`, `reserved`,
`accepted`, and `paid`, plus sponsor-cost records, lives in
[`fixtures/fellowship/status-schema.example.json`](../../fixtures/fellowship/status-schema.example.json).
It loads only when `CRUST_FELLOWSHIP_PROPOSAL_PREVIEW=1`. It does not
change generated board counts.

## What this page does not do

- It does not announce funding.
- It does not create paid GitHub issues.
- It does not add slots to `bounties/ledger.json`.
- It does not deploy, sign, or move treasury funds.
