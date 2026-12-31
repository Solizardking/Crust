# CV-16: runtime coverage and qualification

Frozen starting point: CV-15 `f5a06ba4368aa49a00d510089b070dbb221f71d5`.
See the [manifest](../cv15/frozen-baseline.json). Keep it unchanged.

## Coverage accounting

| Capability | Current local research support | Qualification required |
|---|---|---|
| sBPF file handling | v3 files with one code segment, with or without read-only data | Supported loader formats and platform/version matrix |
| Scalar execution | All 113 instructions the reference accepts in SBPF v3, but one of them only in part: 0x85 calls functions and 20 of 44 syscalls | Independent review |
| Memory | Input, account data with its reserve, stack, heap and read-only data | Independent review |
| Runtime integration | System transfers and account creation, and calls between programs | Other built-in programs, and independent review |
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

## Instructions

The denominator is every opcode that the verifier in solana-sbpf 0.27.0 accepts in a v3 file. That is the
version locked with Agave 4.5.2. Other file versions have other sets and are not covered.

| Family | Accepted | CV-14 | CV-16 |
|---|---:|---:|---:|
| Loads and stores | 12 | 12 | 12 |
| 64-bit constant | 1 | 1 | 1 |
| 32-bit arithmetic | 25 | 0 | 25 |
| 64-bit arithmetic | 25 | 5 | 25 |
| Byte order | 2 | 0 | 2 |
| 32-bit branches | 22 | 0 | 22 |
| 64-bit branches | 22 | 12 | 22 |
| Jump and exit | 2 | 2 | 2 |
| Calls | 2 | 0 | 2, with the syscalls below |
| **Total** | **113** | **32** | **113** |

This counts instructions, not programs. Instruction 0x85 calls a function of the same program or a syscall.
The interpreter checks a whole program first and refuses it if the reference verifier would, or if it
contains a syscall that is not in the next table.

Each function gets 4,096 bytes of stack. A call saves r6 to r9, the frame pointer r10 and where to return.
Up to 63 calls can be open inside each other. The stack is zero when a program starts.

## Syscalls and read-only data

solana-syscalls 4.5.2 can register 44 syscalls. 20 of them run here:

| Syscalls | Units |
|---|---|
| `sol_memcpy_`, `sol_memmove_`, `sol_memset_`, `sol_memcmp_` | 1 for each 250 bytes, at least 10 |
| `sol_log_` | 1 for each byte, at least 100 |
| `sol_log_64_`, `sol_log_pubkey`, `sol_log_compute_units_` | 100 |
| `sol_log_data` | 100, 100 for each piece, and 1 for each byte |
| `sol_sha256` | 85, and for each piece 1 for 2 bytes, at least 10 |
| `sol_get_stack_height`, `sol_remaining_compute_units` | 100 |
| `sol_get_clock_sysvar`, `sol_get_rent_sysvar` ([CV-17](../cv17/README.md)) | 140 and 124 |
| `abort`, `sol_panic_` ([CV-17](../cv17/README.md)) | nothing, and 1 for each byte of the message |
| `sol_create_program_address`, `sol_try_find_program_address` | 1,500 for each try |
| `sol_invoke_signed_c`, `sol_invoke_signed_rust` | See [calls between programs](#calls-between-programs) |

The other 24 are refused before the program starts. They include other sysvars, return data and the other hash
functions, so many real programs still do not run. Log messages are
checked and paid for, but not kept or compared. A syscall that fails also fails the transaction, as in Agave.

A v3 file can hold a segment of read-only data before its code. Programs see it at address 0. This is the
layout of the Hello program that Crust compiles, which now runs. Files with more segments are refused.

Run from the repository root, with the Python packages from `sdk/python`:

```bash
cargo +1.99.1 build --release --locked --manifest-path research/cv14/m4/agave/Cargo.toml
cargo +1.99.1 build --release --locked --manifest-path research/cv16/verifier/Cargo.toml
export PYTHONPATH=.:sdk/python
python -m research.cv16.ordinary_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.calls_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.syscalls_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.verifier_reference --verifier research/cv16/verifier/target/release/crust-cv16-verifier
python -m unittest research.cv16.test_instructions research.cv16.test_calls research.cv16.test_syscalls     # needs neither program
```

[receipt.json](receipt.json) holds the results.

## Returned program errors and transaction rollback

CV-16 maps the Solana ABI's sentinel for `Custom(0)` to a failed instruction. A raw return value
of zero still means success. Other high-word return values remain unsupported.

The local fixture includes one successful write and five failures. It checks custom error codes,
the failing instruction index, the payer fee, compute units, rollback of earlier writes, and
skipping instructions after a failure. The same fixtures run against the locked Agave Bank.

```bash
python -m unittest research.cv16.test_return_failures
python -m research.cv16.failure_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

See [the bounded failure receipt](failure-receipt.json).

## When the virtual machine stops a program

| What happens | Error in Agave and here |
|---|---|
| Division or remainder by zero, 32-bit and 64-bit | `ProgramFailedToComplete` |
| No units left for the next instruction | `ProgramFailedToComplete` |
| A syscall or a System instruction costs more than is left | `ComputationalBudgetExceeded` |
| Calls nested deeper than 63, or a call to outside the code | `ProgramFailedToComplete` |
| A write to a read-only account's data, or up to 10,240 bytes after it | `ReadonlyDataModified` |
| The same for a writable account of another program | `ExternalAccountDataModified` |
| A read up to 10,240 bytes after the data of either | `AccountDataTooSmall` |
| The same for an account the program can change | `InvalidRealloc` |
| Any other address outside the memory | `ProgramFailedToComplete` |
| A syscall with overlapping, odd or too long ranges, or text that is not UTF-8 | `ProgramFailedToComplete` |

- **Each of them costs every unit the transaction has left**, not only those used so far. A syscall that fails is the
  exception: it costs only what was used. If it fails because it costs too much, nothing is left.
- A program can write up to 10,240 bytes after the data of its own account, up to 10 MiB in all. It can read them until
  it ends. They are kept only if it also makes the account longer.
- All instructions of a transaction share one budget: 200,000 units for each program instruction and 3,000 for each
  System instruction, at most 1,400,000. So one program can use more than 200,000 if others use less.
- The payer pays the fee. Every other change of the transaction is undone, also the writes before the fault.

Requests for another budget (Compute Budget instructions) are not supported.

```bash
python -m unittest research.cv16.test_faults research.cv16.test_memory
python -m research.cv16.fault_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.memory_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

[fault-receipt.json](fault-receipt.json) and [memory-receipt.json](memory-receipt.json) hold the results.

## When a program changes its accounts

A program changes the lamports, owner and length of an account by writing to its input, around the account's data. It can
write anything there. After it returns 0, the bank checks the accounts in their order, and each one in this order:

| Change | Error in Agave and here |
|---|---|
| Fewer lamports in an account of another program | `ExternalAccountLamportSpend` |
| Other lamports in a read-only account | `ReadonlyLamportChange` |
| More than 10,240 bytes longer than before the instruction, or longer than 10 MiB | `InvalidRealloc` |
| All accounts of the transaction together more than 20 MiB longer, also if System creates them | `MaxAccountsDataAllocationsExceeded` |
| Another length of a read-only account | `ReadonlyDataModified` |
| Another length of an account of another program | `ExternalAccountDataModified` |
| Another owner, if the account is read-only, belongs to another program or has data that is not zero | `ModifiedProgramId` |
| The lamports of all accounts together are not the same as before | `UnbalancedInstruction` |

- These errors cost only the units that were used.
- After the last instruction, an account may not have less than the rent asks for: `InsufficientFundsForRent`. It may stay
  below if its lamports did not fall, its data did not grow and its owner is the same. An account without lamports is gone.
- Everything else in the input is ignored, for example the address or the signer flag.
- The incinerator address is refused with `Unsupported`.

[box.crust](box.crust) is a small Crust program that pays from its account and closes it. Crust proves its rules, and the
compiled file runs in both banks.

```bash
python -m unittest research.cv16.test_accounts
python -m research.cv16.account_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

[account-receipt.json](account-receipt.json) holds the results.

## Calls between programs

A program can call another one, with the account list of a C or of a Rust program. [invoke.py](invoke.py) holds the rules.

| What the caller does | Error in Agave and here |
|---|---|
| Gives an account more rights than it has itself, apart from an address derived from its own seeds | `PrivilegeEscalation` |
| Names an account or a program that it does not have, or leaves an account out of its list | `MissingAccount` |
| Calls an account that is not a program | `UnsupportedProgramId` |
| Calls a loader or a signature check, or lists an account with a wrong pointer | `ProgramFailedToComplete` |
| More than 255 accounts, 10,240 bytes of data, or 16 derived signers | `ProgramFailedToComplete` |
| More than 16 seeds for one signer | `MaxSeedLengthExceeded` |
| Calls a program that is open further up. A program may call itself | `ReentrancyNotAllowed` |
| More than 9 programs open inside each other | `CallDepth` |
| More than 64 instructions in a transaction, with those that programs call | `MaxInstructionTraceLengthExceeded` |
| Moves lamports, and passes on only one of the two accounts | `UnbalancedInstruction` |

- **Units:** 946 for a call. Then 1 for each 250 bytes, counted apart for the data of the call, its accounts (34 bytes each),
  the list (80 bytes each) and the data of each account. Both programs use the units of the transaction.
- Before the call, the bank checks what the caller changed in the accounts of the call, by the rules above. The callee sees it.
  After the call, the caller sees what the callee changed.
- If the callee fails, the transaction fails. The caller cannot catch the error.
- The callee can make an account up to 10,240 bytes longer than it was when the caller started, not more.
- Programs can be accounts of an instruction, but only read-only ones. They hold what the upgradeable loader stores for them.
  The account of System holds the text `solana_system_program`, as in a new Agave 4.5.2 chain. An older chain can hold another text.
- These are refused with `Unsupported`: sysvars and other built-in programs as accounts, calls to the upgradeable loader,
  and the syscall `sol_invoke_signed_v2`.

```bash
python -m unittest research.cv16.test_invoke
python -m research.cv16.invoke_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

[invoke-receipt.json](invoke-receipt.json) holds the results.

## Operational boundary

This is a separate offline research branch. Public voting, network validator
deployment, credentials, funds and stake are not part of CV-16. The observer
can remain a separate read-only service. Devnet release is a separate decision
after the full runtime and reviewed private consensus gates; mainnet follows
its own review and operational approval.
