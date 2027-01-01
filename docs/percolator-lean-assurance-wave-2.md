# Percolator × Crust: upstream assurance and reproducibility wave 2

Status: three owner-approved bounty slots opened, awaiting contributor activation. No payouts made. Independent collaboration; no upstream endorsement. No changes to deployed programs.

## Source baseline (2026-12-28 UTC)

- [Upstream Percolator Lean](https://github.com/aeyakovenko/percolator-lean/tree/26b0e06d26e6dd5a732229a7dab22d486603645c), exact commit `26b0e06d26e6dd5a732229a7dab22d486603645c`, pins lean-svm `dea58dfc7b09bc3f39b1624c7b47a2e7fb626cc5`.
- [Our Lean fork](https://github.com/Solizardking/percolator-lean/tree/94ea245b6ca28b074512984b4f02ab97d70f58c2), older base; do not silently treat it as current upstream.
- [Percolator × Crust](https://github.com/Solizardking/percolator-crust) remains an independent research companion.
- The pinned upstream README explicitly distinguishes Lean promise proofs, compiler certification, and the unproved link between promises and compiled bytes. Preserve that distinction.

## Priorities

1. Reproducible build and certificate manifests: exact pins, deterministic hashes, environment information and clearly reported skipped/failed steps.
2. Human-readable timing documentation: slot counts are protocol quantities; elapsed-time estimates depend on an explicitly labeled slot-duration assumption.
3. Promise-driven development documentation and neutral Crust model receipts: keep implementation and promises easy to review, with machine-checked proof outputs separated from human-facing summaries. Do not treat model checks as proof of deployed code.
4. Existing work first: PL-06 through PL-11 (#752–#757), Round 17 (#710), governance (#822–#826) and ABI replay (#244). No overlapping award or reassignment.

## First documentation receipt

[Upstream issue #491](https://github.com/aeyakovenko/percolator-lean/issues/491) reports a historical sample of 0.216 seconds/slot versus a 0.400 seconds/slot assumption. This is a source-reported observation, not an independent live measurement. The following arithmetic is deterministic and only illustrative; elapsed time is not guaranteed.

| Slots | Hours at 0.400 s/slot | Hours at 0.216 s/slot |
|---:|---:|---:|
| 72,000 | 8.000 | 4.320 |
| 1,512,000 | 168.000 | 90.720 |
| 216,000 | 24.000 | 12.960 |
| 10,000,000 | 1111.111 | 600.000 |

Formula: hours = slots × assumed seconds per slot / 3600. Retain exact slot counts; label wall-clock conversions as estimates and give the date/source of any measurement. Do not change timing constants based on this table.

## Owner-approved contributor slots

- **[PL-12 (#931)](https://github.com/Solizardking/Crust/issues/931) — Timing documentation and arithmetic receipt.** Produce a documentation-only PR with explicit units, example conversions, source references, and independent arithmetic confirmation. Start with the table above; no changes to protocol constants.
- **[PL-13 (#932)](https://github.com/Solizardking/Crust/issues/932) — Reproducible evidence manifest.** Define a portable manifest for existing benign build and proof artifacts with exact commits, toolchain versions, artifact sizes and digests. Independently verify a small local synthetic artifact fixture, and document failed/skipped checks. No live program interaction.
- **[PL-14 (#933)](https://github.com/Solizardking/Crust/issues/933) — Promise catalog and Crust evidence boundary.** Produce a concise cross-reference, with an original fictional bounded integer example in Crust illustrating the difference between implementation, stated property, model check, and compiled-byte evidence. Document unsupported claims. No real protocol state, transaction or vulnerability tests.

Owner approved 0.25 SOL per slot (0.75 SOL total) on December 27 ET; deadline January 6, 2027. Ledger reconciliation pending; no escrow or payment. Contributors should star and fork Crust before requesting activation; one active funded slot per person. Preserve existing award terms. Submit signed-off PRs with provenance, licensing, AI disclosure, limitations and independently reproducible evidence. No private keys, live target testing, exploit reproduction, signing, broadcasting, deployment or automatic payouts. Claims only through the official portal when opened by the owner.

## Review gates

- Independent human review of statements, assumptions and source pins.
- Separate local proof/build verification and accurate receipt counts; never report a skipped check as passing.
- Upstream maintainer review before any upstream integration; do not promise upstream adoption.
