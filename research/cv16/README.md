# CV-16: runtime coverage and qualification

Frozen starting point: CV-15 `f5a06ba4368aa49a00d510089b070dbb221f71d5`.
See the [manifest](../cv15/frozen-baseline.json). Keep it unchanged.

## Coverage accounting

| Capability | Current local research support | Qualification required |
|---|---|---|
| sBPF file handling | Single-code-segment v3 layout | Supported loader formats and platform/version matrix |
| Scalar execution | All 113 instructions the reference accepts in SBPF v3, but one of them only in part: 0x85 calls functions, not syscalls | Independent review, and the outcomes that are not modelled: division by zero, memory faults, calls nested too deep, running out of units |
| Memory | Represented input account data and the stack; not the heap or read-only data | Reviewed full VM memory behavior and ordinary program-call support |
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
| Calls | 2 | 0 | 2, functions only |
| **Total** | **113** | **32** | **113** |

This counts instructions, not programs. Instruction 0x85 calls a function of the same program or a syscall,
and only functions work here. Most real programs use syscalls and read-only data, so they still do not run.
The interpreter checks a whole program first and refuses it if the reference verifier would, or if it
contains a syscall.

Each function gets 4,096 bytes of stack. A call saves r6 to r9, the frame pointer r10 and where to return.
Up to 63 calls can be open inside each other. The stack is zero when a program starts.

Run from the repository root, with the Python packages from `sdk/python`:

```bash
cargo +1.99.1 build --release --locked --manifest-path research/cv14/m4/agave/Cargo.toml
cargo +1.99.1 build --release --locked --manifest-path research/cv16/verifier/Cargo.toml
export PYTHONPATH=.:sdk/python
python -m research.cv16.ordinary_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.calls_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
python -m research.cv16.verifier_reference --verifier research/cv16/verifier/target/release/crust-cv16-verifier
python -m unittest research.cv16.test_instructions research.cv16.test_calls     # needs neither program
```

[receipt.json](receipt.json) holds the results.

## Returned program errors and transaction rollback

CV-16 maps the Solana ABI's sentinel for `Custom(0)` to a failed instruction. A raw return value
of zero still means success. Other high-word return values and VM faults remain unsupported.

The local fixture includes one successful write and five failures. It checks custom error codes,
the failing instruction index, the payer fee, compute units, rollback of earlier writes, and
skipping instructions after a failure. The same fixtures run against the locked Agave Bank.

```bash
python -m unittest research.cv16.test_return_failures
python -m research.cv16.failure_reference --agave research/cv14/m4/agave/target/release/crust-cv14-m4-agave
```

See [the bounded failure receipt](failure-receipt.json).

## Operational boundary

This is a separate offline research branch. Public voting, network validator
deployment, credentials, funds and stake are not part of CV-16. The observer
can remain a separate read-only service. Devnet release is a separate decision
after the full runtime and reviewed private consensus gates; mainnet follows
its own review and operational approval.
