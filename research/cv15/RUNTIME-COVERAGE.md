# Runtime and consensus qualification matrix

Reference: Agave 4.5.2, locked CV-14 diagnostic. This matrix tracks engineering
qualification, not a release authorization. "Bounded" means verified only for
the indicated local research fixture. An unqualified row blocks a public
validator readiness claim. No live votes or stake.

| Area | Evidence now | Qualification still needed |
|---|---|---|
| Legacy ordinary signed transfers | 80 transfers, 16 blocks, 17 hash matches from initial supplied snapshot | Complete instruction semantics and production ingress integration |
| System account lifecycle | 24 ordinary signed creations/transfers, 102 named account comparisons | Full instruction family and complete-state evidence |
| Compiled Crust execution | 80 signed compiled calls in 16 blocks, 17 bank hashes from initial supplied snapshot | Broader interpreter and instruction coverage |
| VM execution and memory | CV-14 M3 bounded arithmetic/load/store/control flow | Complete supported instruction, memory and loader coverage |
| Runtime calls and built-ins | Not qualified | Reviewed syscall, CPI and built-in compatibility |
| Transaction formats and accounting | Bounded legacy transactions, named-account fee comparisons | Versioned transactions, lookup tables, compute budgets, rent and fee semantics |
| Runtime state | Four changing data records, initial-snapshot empty, transfer and compiled-program replay | Independent initialization, all runtime account fields, epoch transitions and reward accounting |
| Bank commitment | 51/51 across three bounded starting snapshots | Independent complete state across supported workload and configurations |
| Recovery | CV-14 bounded restart evidence | Complete storage and recovery qualification |
| Consensus protocol | Not qualified | Independent protocol review and ordinary private multi-node agreement evidence |
| Public devnet/mainnet voting | Not qualified, disabled | Separate release review, operations readiness and explicit owner decision |

## Acceptance discipline

- Pin source, reference binaries, feature configuration and inputs.
- Report the implemented and tested coverage denominator, rather than a claim
  based on the number of repeated transactions.
- Preserve reference and candidate state separately; compare at each checkpoint.
- Stop on divergence and retain receipts for independent review.
- Keep read-only observer and program proof evidence separate from consensus.
- Keep all consensus rehearsal private and use disposable local identities only.
  Do not enable public voting as a consequence of a passing fixture.

## Current evidence

See [STATE-SCOPE.md](STATE-SCOPE.md) for exact owner Mac revisions and results.
Run the three bounded fixtures together using `python -B -m research.cv15.bounded_qualification --agave PATH` with the existing pinned local environment and diagnostic. A successful suite must retain all scope flags. The runtime and consensus gates remain
open under [#1087](https://github.com/Solizardking/Crust/issues/1087).
