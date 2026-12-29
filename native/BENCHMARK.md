# Crust native canary benchmark

Run `python3 -m native.benchmark_canary` from the repository root with
Solders 0.29.0. This only simulates transactions in process with ephemeral
test keys and no RPC or broadcast. Both variants run the same 136 cases
against the same no-account, 24-byte checked-debit ABI. CU is reported per
case class, directly from the runtime.

| Variant | ELF bytes | Valid CU | Overdraft CU | Wrong result CU | Bad length CU | Cases matched |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | 232 | 12 | 10 | 12 | 6 | 136/136 |
| Shared exit | 224 | 13 | 10 | 12 | 6 | 136/136 |

The shared-exit variant saves eight bytes but costs one extra compute unit
on the success path. The reference remains the default and the target of
the existing scoped Lean proof. The new variant has runtime checks only.
Neither variant is comparable to a Hello logger, a stateful Counter, or
an AMM swap.

For cross-toolchain comparisons, first identify and pin the exact baseline
sources, versions, build flags and runtime feature set. Match log bytes,
contract ABI, account layouts, both success and failure semantics, and
state effects. Compare whole ELF and executable text size separately.
Use identical valid and invalid transaction fixtures, and report the
proof coverage of each build independently from the measurements. Start
with a matching Hello workload, then the stateful Counter; an AMM needs
matching token CPIs, fee and rounding rules, account validation, and
slippage guards. Screenshot figures without these pins are targets, not
verified comparison results.
