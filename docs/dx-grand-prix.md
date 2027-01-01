# Crust Developer Experience Grand Prix

Tracking: #895. Replay target: #891. Status: specification only; no new measured results.

## Qualification

Use pinned source revisions, compiler versions, lockfiles, runtime and feature set. Compare identical account layouts, signer/owner/writable checks, instruction encoding, logging, rounding and rejection behavior. If an implementation cannot match these requirements, mark it non-comparable rather than rank it.

| Workload | Positive cases | Negative controls |
| --- | --- | --- |
| Escrow | initialize, release, refund | wrong authority, insufficient balance, duplicate release |
| AMM | both swap directions, rounding boundaries | zero input, overflow, slippage rejection |
| Fictional lending | deposit, borrow, repay | insufficient collateral, overflow, invalid price |

All fixtures use synthetic accounts and local execution only. No live lending or funds.

## Evidence contract

For each workload and implementation publish source revision, compiler and runtime versions, build and replay commands, fixture hash, ELF SHA-256 and byte length, raw per-case CU, expected and actual outputs, logs, and pre/post state. Rejections must leave modeled state unchanged. Report mean, median, maximum CU only for matching case sets; distinguish success and rejection. Keep setup and transaction overhead separate. Preserve the existing native/receipts/draft-amm-same-vm.json historical receipt.

Independent replay requires a clean checkout and a reviewer distinct from the original implementation author. Record any discrepancies, not just successes. No result is independently reproduced until this occurs.

## Developer experience

Use identical task briefs, starting environments and documentation access. Measure setup time separately from time to first passing program; record assistance, experience level, participant count and failures. Do not invent human timing from CI duration.

## SDK and compiler gates

PDA: canonical derivation and seed limits; CPI: typed account ordering and privileges; SPL: matching token semantics and rejection fixtures. Offline Pyth: synthetic fixtures, expected feed identity, timestamp bounds, positive price, confidence threshold and checked exponent conversion. This is not live oracle authentication.

Blood-hosted compiler: enumerate supported syntax; require differential output and rejection parity for each added feature. Unsupported syntax fails explicitly.

## Proof scope

Record theorem names, assumptions, kernel version and artifact binding. Model-level proofs, tests and exact-ELF refinement are distinct. Do not claim a proof for an unverified binary.

## Publication

No ranking until all qualification gates pass. No deployment, signing, broadcasting, spending or automatic merging. Draft changes only.
