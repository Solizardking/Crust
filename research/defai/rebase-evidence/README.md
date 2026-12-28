# DEFAI-07 — reBase public evidence and exit assurance

Independent documentary evidence review for [issue #820](https://github.com/Solizardking/Crust/issues/820)
(0.25 SOL, target January 6, 2027). No affiliation with or endorsement from
reBase, no safety claim, and no investment recommendation. TVL and yield
figures are excluded from safety evidence throughout.

**Scope honored:** public documents only. No target-specific vulnerability
discovery, exploit reproduction, live testing, funds, wallets, signing,
transaction construction, broadcasts, deployment, or trading. Nothing here is
a deposit instruction.

## What was reviewed

All citations are pinned to `rebasedag/rebase-protocol` commit
`b64a930710c4918caf6441d06aec89397a7c2de0` (2026-12-28), reviewed
2026-12-28 UTC (submission date; corrected from an earlier draft that
said 2026-12-29 UTC, which was the local calendar date at submission). Each cited file's SHA-256 is recorded in
[`matrix.json`](matrix.json), so a reader can verify they are reading the same
text. The `rebase.ag/docs` landing page named in the issue was not used as a
citation because its text could not be extracted during this review; every
claim traces to the pinned public repository instead.

Note on timing: the community LP program was finalized (upgrade authority
removed) on 2026-12-28, after the 2026-12-27 proposal review. Rows IMM-02,
EXIT-02 and PRF-04 cover it because it is part of the published proof scope
at the pinned commit.

## Deliverables

- [`matrix.json`](matrix.json) — the claim/evidence matrix: 24 rows across
  immutability, roles, withdrawal rights, mint controls, proof scope,
  deployment identity and independent review. Each row separates the claim,
  its evidence class (publisher statement, publisher record, model-proof
  receipt, independent reference), pinned sources, status
  (`SUPPORTED` / `EVIDENCE_LIMITED` / `UNKNOWN`), scope and limits, and —
  for every `UNKNOWN` — the specific evidence that would resolve it.
- [`validate_matrix.py`](validate_matrix.py) — offline validator enforcing
  the honesty rules (no supported row without a pinned source, no `UNKNOWN`
  without resolving evidence, proof rows scoped to models, TVL/yield never
  used as evidence, all required areas present).
- [`tests/test_validate_matrix.py`](tests/test_validate_matrix.py) — validator
  tests, including negative cases.

Run:

```sh
python3 research/defai/rebase-evidence/validate_matrix.py
python3 -m unittest discover -s research/defai/rebase-evidence/tests
```

## Assurance card (read-only summary)

| Question | Answer from public evidence |
| --- | --- |
| Are the router, observer and community LP programs upgradeable? | Publisher records say all three upgrade authorities were removed and payloads unchanged (**EVIDENCE_LIMITED** — consistent records, not independently reproduced on-chain in this review). |
| Does "no upgrade key" mean "no privileged role"? | No. That inference is explicitly rejected. The community LP spec enumerates no admin/pause/recovery instruction (**EVIDENCE_LIMITED**); the router/observer admin surface is **UNKNOWN** from the reviewed documents. |
| Who can mint? | By design, the router `mint` PDA after handover. Whether handover/activation has happened, and who currently holds mint/freeze authority, is **UNKNOWN** — the documents require separate evidence and identify no sale address. |
| Who can withdraw? | Farm: the depositor's wallet, full balance plus whole accrued units, after activation (**EVIDENCE_LIMITED**). Community LP: the provider, independently of the 300-second claim clock (**EVIDENCE_LIMITED**). |
| Is exit guaranteed? | **UNKNOWN / not claimed.** No source guarantees exit value or unconditional availability; removal can return less than holding, and both paths depend on Meteora DAMM v2, an external upgradeable program (**SUPPORTED** as a documented dependency). |
| What do the Lean proofs establish? | Five accepted model proofs (farm/handover, rates, settlement/treasury, observer, community LP) establish scoped mathematical properties under stated assumptions (**SUPPORTED** as model statements, with signed receipts). |
| Do the proofs cover the deployed code? | **UNKNOWN.** Every proof source states model-to-Rust/bytecode equivalence remains unproved; deployment hashes identify the executable, they do not establish correctness. |
| Independent audit? | **UNKNOWN** — none referenced in the reviewed sources; proof acceptance is not an audit. |
| Mint metadata | Remains mutable (**SUPPORTED**); identify the token by mint address. |

Status counts (24 rows): 6 `SUPPORTED`, 11 `EVIDENCE_LIMITED`, 7 `UNKNOWN`
(ROLE-02, ROLE-06, EXIT-03, PRF-05, DEP-02, AUD-01, AUD-02).

## Exit assurance in plain language

According to the documents, ownership controls withdrawal in both systems:
the farm stake is tied to the depositor's wallet (full withdrawal only, no
partial exit, fractional rewards stay behind), and each community LP
position belongs to its provider (principal removable at any time, fees
claimable after a 300-second clock, unclaimed fees persist). A model-level
exit property is proved for both (full exit returns net principal plus whole
units; claims never exceed cumulative net fees). What is **not** established:
that the deployed bytes implement those models, that the farm is activated,
that liquidity will be there at a given price, or that the external DAMM v2
venue will behave tomorrow as it does today. Those are the residual
unknowns, each with its resolving evidence named in the matrix.

## Open questions for the maintainers

1. Has the mint-authority handover and farm activation happened? If so, where
   is the public record (ROLE-01, DEP-02)?
2. Who currently holds mint and freeze authority (ROLE-02)?
3. Does the router/observer expose any pause, recovery or admin instruction
   (ROLE-06)?
4. Is there an independent audit or a model-to-bytecode correspondence
   effort to cite (PRF-05, AUD-01)?

## Human review and AI disclosure

AI assistance was used to draft this review under the account owner's
direction; the owner signs off the submission. Issue #820 requires a
separate human review of citations — that check is **open** (matrix row
AUD-02) until a maintainer or independent reviewer performs it. Approval is
by maintainer review, not by this document's confidence.

Licensing: this contribution is offered under the repository's licensing
terms (see `LICENSING.md`); quoted claim summaries are short paraphrases of
the pinned public documents with attribution via source IDs.
