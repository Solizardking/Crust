# GOV-02 · Governance evidence taxonomy and portable report

Slot `GOV-02` from [issue #824](https://github.com/Solizardking/Crust/issues/824)
(track: `research/percolator-governance-track.md`). One slot, 0.25 SOL for accepted
work, deadline 2027-01-06. A commitment is not escrow and not a payment;
acceptance is not payment. Independent, offline, documentation-only research:
not an audit and not an official affiliation with Percolator, Squads or their authors.

This lane produces two things:

1. a plain-language **evidence taxonomy** for governance claims — in particular
the boundary between a community/advisory vote and a human-managed external
multisig review; and
2. a **portable report schema** (JSON) with a validator and one fictional example
record, so two people can describe the same claim the same way.

No live protocol, account, wallet or authority was inspected. No transactions,
keys, signing or deployment were used.

## The four labels

Pick the label by asking what somebody actually checked, not by how strong the
sentence sounds. A report may use several labels.

| Label | Plain meaning | One-line test | What it does **not** establish |
|---|---|---|---|
| `CLAIM` | A named document says something at a pinned revision | Can you quote it and point to source + revision + file/line? | That the statement is true, or that anything was checked |
| `SCOPED_PROOF` | A machine-checked result about a named model or artifact, inside stated assumptions | Is there a checker, a pinned artifact, and a stated scope you can re-run? | Anything outside that scope; that a deployed program implements the model; that the assumptions hold |
| `UNVERIFIED_ASSERTION` | A statement with no cited source and no reproducible check | Does no pinned source exist, and no checker can be named? | Anything beyond the fact that somebody said it |
| `UNKNOWN` | Evidence was looked for and not found, or not looked at | Can you say what was searched, when, and that it was not found? | Absence of the thing itself — only absence in the material searched |

### Pinned examples from the published material

- **CLAIM.** The compact-token lab README says the prototype is “not an SPL token
  replacement or deployable Solana program.” (`Solizardking/Crust` @ `e2af294a`, `tools/token-lab/README.md`, SHA-256 `e892ecb3…`.)
  Establishing that sentence gives no result for any build, run or deployment.
- **SCOPED_PROOF.** The same prototype reports six Lean obligations rechecked for
  PR #41, while its README states the boundary: “The model takes a trusted
  authorization verdict; Lean does not prove the cryptographic library, wire
  decoder or integration.” (PR #41 description; README lines above.) A theorem
  about that model says nothing about any deployed program.
- **UNVERIFIED_ASSERTION (fictional).** “The external multisig can act only after
  the community vote passes.” No pinned document and no checker: it is recorded,
  not relied on.
- **UNKNOWN (fictional).** “Who signed the external multisig.” Not found in the
  material searched on 2026-12-27; recorded as `UNKNOWN`, never as safe.

## Where a community vote ends and a human multisig begins

A vote is advice; the multisig is a separate human step that needs its own
documented approval and execution. Squads documents the mechanism as follows,
read as documents on 2026-12-27 (pins in the table below):

- “A transaction moves to Ready once it reaches the approval threshold.”
- “Any member with Executor permission can execute a Ready transaction onchain.”
- Permission types: Proposer — “Create transactions”; Voter — “Approve or reject
  transactions”; Executor — “Execute transactions once they reach Ready status”.
- “Set time locks to add a delay before Ready transactions can be executed, giving
  your team time to review and cancel suspicious transactions.”

What those sentences **do not** establish: that any particular Squad exists with
that configuration, that its threshold or permissions are set as described, or
that its on-chain program behaves exactly as the documentation says. Inspecting
a real account is out of scope for this lane.

## The portable report

`gov-evidence-report.schema.json` (JSON Schema 2020-12) describes a report:

- `schema_version` = `gov-evidence-report/1`, `report_id`, `subject`, `fictional: true`
- `sources[]`: `id` (`S-01`…), `kind` (`repository-file` | `documentation-page`),
  `locator`, `revision`, `accessed`, `sha256` of the pinned text
- `entries[]`: `claim_id` (`C-01`…), quoted `claim`, `category`, `source_refs`,
  `evidence_kind` (`document` | `local-run` | `theorem` | `none`), `checker`
  (`document-quote` | `local-script` | `lean` | `z3` | `none`), `status`
  (`passed` | `failed` | `not_run`), and a mandatory `does_not_establish` line
- `limitations[]`

Rules the schema cannot express are enforced by `validate_report.py`:

- `CLAIM` needs at least one source, `evidence_kind=document`, `checker=document-quote`
- `SCOPED_PROOF` needs a source, a real checker (`lean`/`z3`/`local-script`) and `evidence_kind != none`
- `UNVERIFIED_ASSERTION` and `UNKNOWN` carry no source refs and `checker=none`
- every `source_refs` entry must exist in `sources`; ids and claim ids are unique

`example-report.json` is one **fictional** governance record (a fictional advisory
vote feeding a fictional 2-of-3 external multisig) using the four labels, with
three real pinned sources and two Squads documentation pages.

## Files

| File | What it is |
|---|---|
| `README.md` | this taxonomy and the pins |
| `gov-evidence-report.schema.json` | portable report schema (JSON Schema 2020-12) |
| `example-report.json` | fictional example record in that schema |
| `validate_report.py` | stdlib validator, negative controls, optional local hash check |

## Pinned sources

| Id in the example | Source | Revision | SHA-256 of the text |
|---|---|---|---|
| S-01 | `Solizardking/Crust` `tools/token-lab/README.md` | `e2af294a9165f9ce19658b58afbaa452c26664f0` | `e892ecb315db2656fb11d53b90dd03acd45c3d3c4c6d75ef6bd142adbab14a14` |
| S-02 | `Solizardking/Crust` `chains/starter/compact_token.crust` | `e2af294a9165f9ce19658b58afbaa452c26664f0` | `1cfcf93f0735abbbca4a74e059f9982d9701e2fb0d1ab98efd2e489012bdb0cc` |
| S-03 | <https://docs.squads.xyz/app-guide/transactions/how-transactions-work> (`.md` form) | fetched 2026-12-27 | `76714a757e96e5f667bb24b04a862db536bbc973e6ac466c5e0a3abe5dc5754c` |
| S-04 | <https://docs.squads.xyz/app-guide/members/permissions> (`.md` form) | fetched 2026-12-27 | `4a09208342bf0dd1388fb4bad9f960da400633d21b61f39a20fa4e4417395c68` |

Research context (read as documents only): `Solizardking/Crust` PR #41
`Prototype 88-byte Crust token accounts with checked hybrid transfer`.
Upstream published pins from the track: `aeyakovenko/percolator-lean` @ `54c7ebe`
and `8504f03c9f`, `aeyakovenko/percolator-cli` @ `9aa6ff63b8`.

## Commands and versions

Python 3.12.3, standard library only (no third-party packages). Run from the
repository root:

```bash
python3 research/governance/validate_report.py --self-test
python3 research/governance/validate_report.py research/governance/example-report.json
python3 research/governance/validate_report.py --verify-local research/governance/example-report.json
```

## Results

- `--self-test`: the example passes; three negative controls are rejected
  (an `UNVERIFIED_ASSERTION` relabelled as `SCOPED_PROOF`, a dangling source id,
  a missing `does_not_establish`).
- `example-report.json`: 6 entries, 4 sources.
- `--verify-local`: the two repository-file SHA-256 values match this checkout
  at `e2af294a`; the two documentation-page hashes match the pages fetched on
  2026-12-27 (re-fetch and hash to compare).
- Stage status for this lane: build — not run; local validator — passed;
  runtime replay — not run; scoped proof — not run; Lean exact-ELF proof — not run;
  deployment — not run.

## Limitations

- Fictional advisory model only: no live Squads account, program or authority was inspected.
- For a `CLAIM`, status `passed` means the quote was found at the pinned source;
  it does not mean the statement is true.
- A `SCOPED_PROOF` recorded `not_run` states the scope it would have, not a result.
- Documentation pages are snapshots (fetched 2026-12-27); Squads may change them.
- `UNKNOWN` records absence in the material searched on 2026-12-27 only.

## AI assistance and sign-off

Drafted with an AI agent (FreeMilk). The contributor re-checked every quotation
and hash against the pinned text and ran the validator locally. No upstream
issues, PRs or comments were touched for this slot.

Signed-off-by: rayhanmaulana040519-source <rayhanmaulana040519-source@users.noreply.github.com>

License: same as this repository (Apache-2.0 for the language and tools).
