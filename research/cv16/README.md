# CV-16: runtime coverage and qualification

Frozen starting point: CV-15 `f5a06ba4368aa49a00d510089b070dbb221f71d5`.
See the [manifest](../cv15/frozen-baseline.json). Keep it unchanged.

## Coverage accounting

| Capability | Current local research support | Qualification required |
|---|---|---|
| sBPF file handling | Single-code-segment v3 layout | Supported loader formats and platform/version matrix |
| Scalar execution | Selected 64-bit arithmetic, moves, constants, comparisons and branches | Document supported instruction families and positive conformance for implemented semantics |
| Memory | Represented input account data | Reviewed full VM memory behavior and ordinary program-call support |
| Runtime integration | Narrow local System and compiled inventory execution | Reviewed built-in and cross-program compatibility |
| Transactions | Bounded signed legacy input | Supported message format, fees and compute accounting coverage |
| Bank state | Initial-reference-snapshot fixtures, no later state import | Independently initialized, complete runtime state and commitments |
| Storage | Clean-process checkpoint continuation | Durable storage and independently reviewed recovery behavior |
| Consensus | Not qualified | Independent protocol review and ordinary isolated-cluster agreement evidence |

Use the exact supported reference release and feature configuration. Each
family needs a documented denominator, ordinary positive reference comparisons,
and review. An absent feature is unsupported, not a pass. Do not use a reference
runtime as an undisclosed substitute for independent Crust execution.

## First implementation tranche

- Record the actual implemented scalar instruction families and their existing
  evidence, with an explicit unsupported category.
- Keep compatibility and VM changes in focused reviewed PRs. Start with
  ordinary arithmetic and data-processing coverage, preserving the previous
  receipts as a regression gate.
- Compare identical local fictional inputs, represented state and outcomes.
  Require independent review before extending the release claim.

## Operational boundary

This is a separate offline research branch. Public voting, network validator
deployment, credentials, funds and stake are not part of CV-16. The observer
can remain a separate read-only service. Devnet release is a separate decision
after the full runtime and reviewed private consensus gates; mainnet follows
its own review and operational approval.
