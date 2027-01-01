# Validator research: evidence and readiness

**Status: NO-GO for a devnet trial, devnet voting and mainnet.** There is no Crust validator. This page maps each milestone to what it shows, and lists what is missing.

## Milestones

"Linux" is a rerun on the integrated branch on 28 December 2026: x86-64, Python packages solders 0.29.0 and z3 5.5.0, rustc 1.97.0. "Owner Mac" is what the owner reported. Lean was not available for the Linux rerun. Agave 4.5.2 was used there for CV-14 M2 to M4 only.

| Milestone | PR and head | Kind of evidence | Receipt SHA-256 | Linux | Owner Mac |
| --- | --- | --- | --- | --- | --- |
| [CV-08](cv08/README.md) synthetic ledger, 100,000 transactions | [#1043](https://github.com/Solizardking/Crust/pull/1043) `e98cce18` | Execution in LiteSVM, forced exit and recovery | `d45d4399` | Same state and chain digests, with and without the exit. Lean step not run | Passed twice, with Lean, plus 100 Agave snapshots |
| [CV-09](cv09/README.md) balance observation | [#1056](https://github.com/Solizardking/Crust/pull/1056) `9bc2bbec` | Observed values and arithmetic | `29cbc31a`, [M1](cv09/m1/README.md) `7e53b91f` | Same receipts | Same receipts |
| [CV-10](cv10/README.md) stock lifecycle | [#1061](https://github.com/Solizardking/Crust/pull/1061) `5ff2def2` | Fictional state, rollback, clean reopen | `513fbc7a` | Same receipt | Same receipt |
| [CV-11](cv11/README.md) compiled program | [#1064](https://github.com/Solizardking/Crust/pull/1064) `a449e4be` | Program proof and execution in LiteSVM | `116f203f`, [M1](cv11/m1/README.md) `052db28e` | Same M0 receipt. M1 not run | Same receipts, plus 100 Agave snapshots |
| [CV-12](cv12/README.md) native arithmetic | [#1067](https://github.com/Solizardking/Crust/pull/1067) `8951bac9` | Native arithmetic, forced exit and recovery | `9ffeca17` | Same receipt | Same receipt |
| [CV-13](cv13/README.md) local Agave captures | [#1073](https://github.com/Solizardking/Crust/pull/1073) `6d7bbb89` | Observed blocks and balances | `bea9657c`, [M2](cv13/m2/README.md) `5ee8f769`, [M3](cv13/m3/README.md) `2665ffa7` | Same receipts | Same receipts |
| [CV-14 M0](cv14/README.md) account continuity | [#1077](https://github.com/Solizardking/Crust/pull/1077) `84a7ce52` | Two observed transfers, not consecutive | `fdd5a990` | Same receipt | Same receipt |
| [CV-14 M1](cv14/m1/README.md) local bank interface | This branch | Independent calculation of complete accounts, compared with LiteSVM | `b22dd22c` | New | Not run yet |
| [CV-14 M2](cv14/m2/README.md) blocks and recovery | This branch | Storage, forced exit and recovery. Comparison with Agave 4.5.2 | `bee4ecd8`, Agave `703e2663` | New | Not run yet |
| [CV-14 M3](cv14/m3/README.md) programs in the bank | This branch | Independent execution of one Crust program. Comparison with LiteSVM and Agave 4.5.2 | `a749af2b`, Agave `74a3e8d9` | New | Same LiteSVM receipt. Agave receipt equal except for the validator file's hash |
| [CV-14 M4](cv14/m4/README.md) consecutive blocks | This branch | Independent replay of 340 blocks. Comparison with the bank of Agave 4.5.2 | `7eb0ab97` | New | Not run yet |

The branch merges #1077 at its exact head. That head contains every commit of the other six, so each keeps its author and hash. No earlier receipt was changed.

The table stops at CV-14. Later work is in [CV-15](cv15/QUALIFICATION.md), [CV-16](cv16/README.md) and [CV-17](cv17/README.md), which replays 68 blocks of a private test chain. The status above still holds.

A hash shows that two files are the same. It does not show who made them.

## What runs, and what is only observed

| | Calculated by Crust code | Run by LiteSVM or Agave | Only observed |
| --- | --- | --- | --- |
| Balances of transfers | CV-09, CV-13, CV-14 | CV-14 M1 comparison | Captures at slots 754 and 1857 |
| Complete accounts, fees, rollback, rent | CV-14 M1 and M2, System Program only | LiteSVM for M1, Agave 4.5.2 for M2 | Not in the captures |
| Program execution | CV-14 M3 and M4, one Crust program and random test programs | CV-08, CV-11, and CV-14 M3 and M4 for comparison | |
| Blocks | Synthetic groups in CV-08, CV-10 to CV-12, and CV-14 M2. Consecutive blocks in CV-14 M4 | Agave 4.5.2 for CV-14 M4 | Envelopes in CV-13 |
| Consensus | None | None | None |

## Gaps before a devnet decision

| Area | Today | Needed |
| --- | --- | --- |
| State model | Complete accounts, except `rent_epoch` | Sysvars, builtin accounts, epochs, a real bank hash |
| Transactions | Legacy, two System instructions | All System instructions, versioned messages, compute budget, nonces, precompiles |
| Signatures and replay | Blockhash age and duplicates in CV-14 M4. Signatures not checked | Signature verification |
| Programs | An own interpreter for a small part of sBPF, without syscalls | All of sBPF, syscalls, cross-program calls, the program loaders |
| Storage and recovery | SQLite for test data, CV-14 M2 blocks after SIGKILL | Ledger and account storage tested against interruption |
| Fees and accounting | Fee charged, half to the leader in CV-14 M4 | Priority fees, rewards, inflation, stake |
| Network and consensus | None | Gossip, Turbine, repair, Tower or its successor, fork choice |
| Reference checks | The same ordered blocks in Agave 4.5.2 with complete accounts, within the scope of CV-14 M4 | The same for the full runtime, and real blocks |
| Review | None independent | Review by someone other than the authors |

## Path to a validator

The owner set this order on 29 December 2026. A step starts when the one before it has passed. There are no dates. [#1087](https://github.com/Solizardking/Crust/issues/1087) lists the gates, CV-14 M4 to CV-19.

1. Qualify and merge the validator research and the read-only devnet observer, with an independent review.
2. Complete independent bank execution and ledger replay.
3. Validate consensus, fork choice and vote safety in an isolated local cluster.
4. Run a non-voting devnet node and show that it stays synchronized.
5. Rehearse voting on devnet, only after an independent review and with the owner's approval.

Two shortcuts do not count. A block is not final here because an RPC server says so: the node has to work that out itself. And an Agave node that votes for us is not a Crust validator. The [observer](https://github.com/Solizardking/Crust/pull/1083), which is merged, trusts an RPC server for finality, so it closes none of the gaps above.

## CV-14 M2 results

| Criterion | Result |
| --- | --- |
| Each block's complete state is stored in SQLite | Met |
| A forced exit inside a block leads to the same digests | Met, at 12 points |
| The 33 M1 cases match Agave 4.5.2 on complete accounts | Met with the M2 rules. After a failed transaction Agave returns balances only, so data and owner are compared after successful ones |
| Unsupported transactions stop the run | Met |

Agave ran in a Linux container from the official 4.5.2 release, not on the owner's Mac. The comparison showed that M1 and LiteSVM follow an older rent rule than Agave 4.5.2.

## CV-14 M3 results

| Criterion | Result |
| --- | --- |
| One `.crust` program runs in an independent interpreter inside the bank, with its compute units | Met |
| Its outcomes and complete accounts match Agave 4.5.2 | Met for 462 transactions. After a failed transaction Agave returns balances only; LiteSVM covers the complete accounts there |
| An unknown syscall or instruction stops the run | Met |

"Independent" means that the interpreter shares no code with the reference. Nobody but its author has reviewed it.

## CV-14 M4 results

| Criterion from [#1087](https://github.com/Solizardking/Crust/issues/1087) | Result |
| --- | --- |
| Local replay of consecutive blocks agrees with pinned Agave | Met for 340 blocks and 930 transactions, with complete accounts after every block |
| The state is deterministic | Met. Repeated, restarted and killed replays reach the same state |
| Unsupported functions and discrepancies are recorded | Met, in the [README](cv14/m4/README.md) |
| Independent reproduction | Open. Nobody but the author has run it |

An earlier version of this page also asked for signature checks in M4. #1087 does not, and they are **not done**. They need test transactions signed with throwaway keys, which the owner has to approve first.

## Next milestone: CV-15

Complete runtime, account storage, bank-state commitments and recovery. The first gaps to close are signature verification and Agave's real bank hash.
