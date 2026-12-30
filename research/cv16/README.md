# CV-16: runtime coverage and qualification

Frozen starting point: CV-15 `f5a06ba4368aa49a00d510089b070dbb221f71d5`.
See the [manifest](../cv15/frozen-baseline.json). Keep it unchanged.

## Coverage accounting

| Capability | Current local research support | Qualification required |
|---|---|---|
| sBPF file handling | v3 files with one code segment, with or without read-only data | Supported loader formats and platform/version matrix |
| Scalar execution | All 113 instructions the reference accepts in SBPF v3, but one of them only in part: 0x85 calls functions and 12 of 44 syscalls | Independent review, and the outcomes that are not modelled: memory faults, failing syscalls, calls nested too deep |
| Memory | Represented input account data, the stack and read-only data; not the heap | Reviewed full VM memory behavior and ordinary program-call support |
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

solana-syscalls 4.5.2 can register 44 syscalls. 12 of them run here:

| Syscalls | Units |
|---|---|
| `sol_memcpy_`, `sol_memmove_`, `sol_memset_`, `sol_memcmp_` | 1 for each 250 bytes, at least 10 |
| `sol_log_` | 1 for each byte, at least 100 |
| `sol_log_64_`, `sol_log_pubkey`, `sol_log_compute_units_` | 100 |
| `sol_log_data` | 100, 100 for each piece, and 1 for each byte |
| `sol_sha256` | 85, and for each piece 1 for 2 bytes, at least 10 |
| `sol_get_stack_height`, `sol_remaining_compute_units` | 100 |

The other 32 are refused before the program starts. They include calls between programs, program addresses,
sysvars, return data and the other hash functions, so many real programs still do not run. Log messages are
checked and paid for, but not kept or compared. A syscall that costs more than is left fails the transaction, as in
Agave. One that fails in another way stops the run here.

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

- **Each of them costs every unit the transaction has left**, not only those used so far.
- All instructions of a transaction share one budget: 200,000 units for each program instruction and 3,000 for each
  System instruction, at most 1,400,000. So one program can use more than 200,000 if others use less.
- The payer pays the fee. Every other change of the transaction is undone, also the writes before the fault.

Requests for another budget (Compute Budget instructions) are not supported. Memory faults, other failing syscalls,
calls nested too deep and calls to outside the code still stop the run with `Unsupported`.

```bash
python -m unittest research.cv16.test_faults
python -m research.cv16.fault_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

[fault-receipt.json](fault-receipt.json) holds the results.

## Operational boundary

This is a separate offline research branch. Public voting, network validator
deployment, credentials, funds and stake are not part of CV-16. The observer
can remain a separate read-only service. Devnet release is a separate decision
after the full runtime and reviewed private consensus gates; mainnet follows
its own review and operational approval.
