# Validator research: evidence and readiness

**Status: NO-GO for a devnet trial, devnet voting and mainnet.** There is no Crust validator. This page maps each milestone to what it shows, and lists what is missing.

## Milestones

"Linux" is a rerun on the integrated branch on 28 December 2026: x86-64, Python packages solders 0.29.0 and z3 5.5.0, rustc 1.97.0. "Owner Mac" is what the owner reported. Lean and Agave were not available for the Linux rerun.

| Milestone | PR and head | Kind of evidence | Receipt SHA-256 | Linux | Owner Mac |
| --- | --- | --- | --- | --- | --- |
| [CV-08](cv08/README.md) synthetic ledger, 100,000 transactions | [#1043](https://github.com/Solizardking/Crust/pull/1043) `e98cce18` | Execution in LiteSVM, forced exit and recovery | `d45d4399` | Same state and chain digests, with and without the exit. Lean step not run | Passed twice, with Lean, plus 100 Agave snapshots |
| [CV-09](cv09/README.md) balance observation | [#1056](https://github.com/Solizardking/Crust/pull/1056) `9bc2bbec` | Observed values and arithmetic | `29cbc31a`, [M1](cv09/m1/README.md) `7e53b91f` | Same receipts | Same receipts |
| [CV-10](cv10/README.md) stock lifecycle | [#1061](https://github.com/Solizardking/Crust/pull/1061) `5ff2def2` | Fictional state, rollback, clean reopen | `513fbc7a` | Same receipt | Same receipt |
| [CV-11](cv11/README.md) compiled program | [#1064](https://github.com/Solizardking/Crust/pull/1064) `a449e4be` | Program proof and execution in LiteSVM | `116f203f`, [M1](cv11/m1/README.md) `052db28e` | Same M0 receipt. M1 not run | Same receipts, plus 100 Agave snapshots |
| [CV-12](cv12/README.md) native arithmetic | [#1067](https://github.com/Solizardking/Crust/pull/1067) `8951bac9` | Native arithmetic, forced exit and recovery | `9ffeca17` | Same receipt | Same receipt |
| [CV-13](cv13/README.md) local Agave captures | [#1073](https://github.com/Solizardking/Crust/pull/1073) `6d7bbb89` | Observed blocks and balances | `bea9657c`, [M2](cv13/m2/README.md) `5ee8f769`, [M3](cv13/m3/README.md) `2665ffa7` | Same receipts | Same receipts |
| [CV-14 M0](cv14/README.md) account continuity | [#1077](https://github.com/Solizardking/Crust/pull/1077) `84a7ce52` | Two observed transfers, not consecutive | `fdd5a990` | Same receipt | Same receipt |
| [CV-14 M1](cv14/m1/README.md) local bank interface | This branch | Independent calculation of complete accounts, compared with LiteSVM | `3b25e1cb` | New | Not run yet |

The branch merges #1077 at its exact head. That head contains every commit of the other six, so each keeps its author and hash. No earlier receipt was changed.

A hash shows that two files are the same. It does not show who made them.

## What runs, and what is only observed

| | Calculated by Crust code | Run by LiteSVM or Agave | Only observed |
| --- | --- | --- | --- |
| Balances of transfers | CV-09, CV-13, CV-14 | CV-14 M1 comparison | Captures at slots 754 and 1857 |
| Complete accounts, fees, rollback, rent | CV-14 M1, System Program only | CV-14 M1 comparison | Not in the captures |
| Program execution | None | CV-08, CV-11 | |
| Blocks | Synthetic groups in CV-08, CV-10 to CV-12 | None | Envelopes in CV-13 |
| Consensus | None | None | None |

## Gaps before a devnet decision

| Area | Today | Needed |
| --- | --- | --- |
| State model | Complete accounts, except `rent_epoch` | Sysvars, builtin accounts, epochs, a real bank hash |
| Transactions | Legacy, two System instructions | All System instructions, versioned messages, compute budget, nonces, precompiles |
| Signatures and replay | Not checked | Verification, blockhash age, duplicate detection |
| Programs | LiteSVM runs them | An independent sBPF interpreter with syscalls and cross-program calls |
| Storage and recovery | SQLite for test data, CV-14 M1 snapshots in memory | Ledger and account storage tested against interruption |
| Fees and accounting | Fee charged | Fee distribution, rewards, inflation, stake |
| Network and consensus | None | Gossip, Turbine, repair, Tower or its successor, fork choice |
| Reference checks | LiteSVM, isolated Agave 4.5.2 snapshots, two transfers | The same ordered blocks in Agave with complete accounts compared |
| Review | None independent | Review by someone other than the authors |

A read-only devnet observer is a separate, later decision for the owner. It would not close any gap above by itself.

## Next milestone: CV-14 M2

Done when all of these hold:

1. The bank stores each block's complete state in SQLite.
2. A run stopped by a forced exit inside a block reaches the same digests as an uninterrupted one.
3. The 33 cases in the CV-14 M1 receipt also match the owner's Agave 4.5.2, comparing complete accounts.
4. Unsupported transactions still stop the run and never count as empty successes.

The third needs the owner's Mac.
