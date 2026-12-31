# Crust Proof-First Bounty Standard v1

**Proposal for maintainer review. Applies prospectively only after adoption.**
Show me the proof. Reward technical merit and reproducible evidence, not promises, popularity, or the identity of the author.

## Reward scale (0–1 SOL)

| Tier | Proposed reward | Technical acceptance gate |
| --- | ---: | --- |
| Volunteer | 0 SOL | Optional feedback, minor documentation, ordinary participation, or duplicate work. No payment commitment. |
| T1 | 0.10 SOL | Original, focused bug fix or useful regression coverage; minimal reproducer, exact commit and passing tests. |
| T2 | 0.25 SOL | Substantial native .crust implementation, library integration, tooling or equivalent agreed deliverable; deterministic conformance and negative tests. |
| T3 | 0.50 SOL | Measurable compiler, runtime, SDK, oracle or protocol improvement; controlled baseline and independently reproduced results. |
| T4 | 0.75 SOL | Meaningful kernel-checked theorem or exact-executable verification milestone; explicit specification, assumptions, source and artifact binding appropriate to the agreed scope; independent review. |
| T5 | 1.00 SOL | Exceptional, independently validated technical breakthrough with a material and measured stack-wide impact; exact artifact correspondence where applicable, adversarial tests and reviewed integration. |

These are proposed fixed tier amounts, not automatic awards. A task may be scoped differently by written agreement before activation. Select the tier according to the actual deliverable, not lines of code, raw theorem count, stars or forks, or marketing claims. A focused independent review can qualify if its technical scope is agreed. Do not require native compilation for an expressly accepted model-only or independent-review task. No payment for duplicate claims of the same result.

## Funding and activation

- Maintainer approves the scope, exact reward in integer lamports (or an expressly agreed alternative payment asset/conversion rule), rubric, evidence requirements, review and payment terms before work starts.
- Reserve funding for accepted commitments first. Do not activate new funded slots until funding and payout reconciliation establish capacity. A proposal or tier listing creates no new obligation, does not imply escrow, and is not authorization to spend.
- Maintain one canonical versioned ledger and unique slot ID. A slot distinguishes proposed, funded/open, activated, submitted, accepted, claim-eligible, and paid. A payment receipt is needed before marking paid. No double counting. Record approved slot-specific exceptions explicitly.
- Preserve all existing accepted awards, payout schedules and historical terms. Active/open slots with prior terms cannot be repriced silently. No retrospective evidence or eligibility rules. Claim inquiries, good-faith criticism, and decision to stop volunteering do not diminish accepted awards or alter payout order.
- Use objective, disclosed ordering for claims; apply the same published criteria to everyone, with a correction/appeal route. GitHub participation remains open and voluntary. Technical merit governs future funded selection, not whether an accepted debt is honored.

## Show the proof

Every funded submission includes:
1. Issue and approved acceptance criteria; exact source commit, compiler/checker/runtime versions and build commands.
2. Reproducible evidence manifest: artifact hashes, receipt hashes, inputs/expected outputs, test counts, pass/fail/skip/not-run, resource and network scope, and license/provenance.
3. A minimal negative control and independent comparison appropriate to the task. For speed or size claims use like-for-like workloads and versions, report every case and regressions, and preserve raw receipts.
4. Formal verification claims name the exact theorem, axioms/trusted assumptions, kernel version, modeled scope, and any executable correspondence. Count authored theorems separately from generated declarations. Do not equate model proofs and compiled bytes, receipt integrity and fresh execution, RPC data and consensus, or author replay and independent reproduction.
5. Review records link the exact source and receipt hashes. Reviewers disclose conflicts; no self-attested independent label. Genuine DCO sign-off and AI-use disclosure required. Sensitive defects follow SECURITY.md, with no public exploitation or secrets.

Review outcomes: pending / needs changes / accepted under stated scope / rejected with actionable reason. Review score (future selection only) may distinguish impact, correctness, completeness, reproducibility and independently demonstrated improvement, never payment inquiries. Publish a narrow reason and allow documented corrections. No unverifiable personal judgments.

## Proof Passport and tooling

Link each accepted evidence bundle to an existing Proof Passport where eligible. An NFT, badge, star, fork, or wallet address is not proof, payment, identity verification or a prerequisite for an already accepted award. Use exact proof labels, including unknown and not-run. Expose the same versioned public scale and criteria in the bounty board and read-only MCP, once reviewed and adopted. Update the ledger schema and generated UI only through a separate tested change; support mixed historical and new reward values, integer arithmetic and migration tests. Never edit generated totals by hand. Do not publish private wallet details.

For payout status, follow [@crustlanguage](https://x.com/crustlanguage) and [the private claims portal](https://crust.trade/claim). Use the existing tracking issue for questions and corrections. No DMs, public payout addresses, new payment promises, or automatic transfers.

**One Claw. One Stack. One Solana.**
