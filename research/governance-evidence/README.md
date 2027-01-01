# GOV-02 — Governance evidence taxonomy and portable report schema

Documentation-only, offline, fictional. Issue: Solizardking/Crust #824 (0.25 SOL, deadline 2027-01-06).
Research context named by the issue: the isolated Percolator x Crust PR #41 advisory model,
pinned below (draft, unmerged).
No real wallet or authority was inspected. No transaction, key, deployment, signing,
authority change, or live protocol inspection was performed.

## 1. Taxonomy

Every governance statement in a report must carry exactly one class. The class is a
statement about the evidence behind the sentence, not about how confident the author feels.

| Class | One-line test | Required evidence | Does NOT establish |
|---|---|---|---|
| `VERIFIED_CLAIM` | A named checker reproduced it from a pinned source with a recorded command and result. | Pinned source (repo + commit + file), command, expected, actual, checker, date. | Anything outside the pinned source or the exact command run. |
| `SCOPED_PROOF` | A proof/checker accepted it inside an explicitly stated model, input domain, and assumption set. | Model + assumptions + domain + checker output hash. | Behaviour of any deployed program, real account, or input outside the domain. |
| `DOCUMENTED` | Public official documentation states it, cited by URL and access date. | URL, access date, short paraphrase (no long quotation). | That any live account is configured that way, or that the fictional model matches it. |
| `UNVERIFIED_ASSERTION` | Someone asserts it, but no pinned reproduction or proof is attached. | Attribution of who asserts it. | Truth. It must never be upgraded by repetition. |
| `FICTIONAL_FIXTURE` | It is true by construction inside an invented example. | Fixture definition in the report itself. | Anything about a real system, person, or account. |
| `UNKNOWN` | The available evidence does not settle it. | What was checked and what is missing. | Either the claim or its negation. |

Upgrade rule: a statement may move to a stronger class only when the required evidence
for that class is added to the report. Downgrade rule: if a pin, hash, or command cannot
be re-checked, the statement drops to `UNVERIFIED_ASSERTION` or `UNKNOWN` immediately.

## 2. Advisory model vs human-managed multisig boundary

| Step | Advisory model (fictional) | Human-managed external multisig (documented) |
|---|---|---|
| Recommendation | Model emits a recommendation with its evidence class. | A human member decides whether to create a proposal. |
| Approval | No approval exists inside the model. | Members approve/reject; execution needs the configured threshold of approvals. |
| Execution | Nothing executes. | A separate execute step runs only after threshold (and any time lock) is satisfied. |
| Authority | The model holds no authority. | Authority sits with the multisig configuration, not with the model or this report. |

Public official Squads documentation describes signer permissions
(initiate / vote / execute), threshold rules (greater than zero, not exceeding the
number of voting signers), and time locks between approval and execution:
https://developers.squads.so/squads-api/api-reference/v1/policies (accessed 2026-12-27).
That is `DOCUMENTED` evidence about documented behaviour only. It does not verify any
live Squads account, member set, threshold, or authority, and none was inspected.

## 2a. Pinned advisory-model source (draft)

Source: https://github.com/Solizardking/percolator-crust/pull/41 — **draft /
unmerged** fictional advisory model. Pinned head, verified 2026-12-27 by
`git fetch origin pull/41/head` + `git rev-parse` + `sha256sum`:

- Head commit: `b52ebca693586ebba8f1c7ddb6f96cde0b59176f`
- `research/governance-lean/Governance.lean` — SHA-256 `35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764`
- `research/governance-lean/README.md` — SHA-256 `4c3c9955492aebfbf7ff208bc0d2e8f5b2f6820c9ce8a5fef0225d73cfa53eaa`
- `research/governance-lean/REPLAY.md` — SHA-256 `a587e125f6792fd7aa40303bd69166d0cb0753b3c33f0d08aa67ae88a353a54f`
- `research/governance-lean/Review.lean` — SHA-256 `5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a`

Pinning identifies the exact draft content; it does not establish that the
model is correct, safe, merged, deployed, or connected to any real multisig.
If the PR head moves, re-pin and re-hash before citing it again.

## 3. Portable report schema

`report.schema.json` (JSON Schema 2020-12) defines one report: metadata, pinned sources,
and entries. Each entry requires: `claim_id`, `statement`, `class`, `evidence`,
`does_not_establish`, and `status` (`passed` / `failed` / `not_run`).
`example-report.json` is a wholly fictional worked example.
`validate_report.py` is a stdlib-only validator (no network):

    python3 validate_report.py example-report.json
    python3 validate_report.py --self-test

The validator implements every check declared in `report.schema.json`:
required top-level and per-entry fields, the `GOV-02` slot const, date
formats, evidence class/kind and status enums, source kind/status enums,
source pin presence, and per-file SHA-256 metadata format — plus the taxonomy
rules (passed claims need evidence detail; `SCOPED_PROOF` needs assumptions).
It does not implement generic JSON Schema features beyond this schema
(no `$ref`; date is the only format checked).
The self-test runs fourteen negative controls that must be rejected, covering
unverified-passed, missing assumptions, empty `does_not_establish`, missing
entry field, bad class/status/evidence-kind, missing source pin, bad source
kind/status, malformed file SHA-256, bad date, and empty entries/limitations.

## 4. Limitations

- The PR #41 source is pinned at `b52ebca693586ebba8f1c7ddb6f96cde0b59176f`
  (section 2a) but remains a draft; no claim about that model is upgraded
  above `UNVERIFIED_ASSERTION` on pinning alone.
- Documentation citations describe documented behaviour at access date; docs change.
- This taxonomy classifies evidence; it does not audit, certify, or approve anything.

## 5. License and disclosure

Original documentation and code in this directory, offered under Apache-2.0.
AI assistance disclosed: drafted with AI assistance and human review; every command
output claimed here was reproduced locally. DCO sign-off is on the commit.
