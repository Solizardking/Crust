# CV-16 owner local replay evidence

## Linux ARM64 (Dec 28, 2026)

- `3465d46b1e2abced9830fb2fb3b4e661ccf9a14b`: existing bounded dispatch inventory emitted successfully. The reference ISA denominator remains unverified.
- `bce48e0850ac1830905fdb8c992d863ade3d15ec`: 768 ordinary scalar model comparisons with independent per-bit truth tables, covering AND, OR, XOR.
- `feade657e045d0771740ce8b2142af1a90185523`: 24 ordinary execution comparisons of six bitwise forms (immediate/register AND, OR, XOR) agreed with local Agave 4.5.2 on output account data, status, fee and consumed units. The candidate uses the separate CV-16 interpreter. Reference diagnostic SHA-256 `a41fd06d20ea314d6f07ecb22aeef058f7b675edca6ac11d304c2b5bd384b789` from the prior build.

These are narrow, ordinary positive fixtures only. The diagnostic is not a
production signature-ingress path. The extended interpreter is not wired into
the frozen bank and does not establish complete ISA, runtime, consensus or
voting qualification. Mac reproduction and external review remain pending.

### Integrated ordinary bank preview
Owner Linux ARM64 at `9287962777ae851e0ad3a09139774af5bc919ada`: six ordinary bitwise forms, 24 local execution comparisons, 48 represented named-account comparisons matched Agave 4.5.2; status, fee, units and data matched. The extended interpreter is used by a separate CV-16 research bank. No complete runtime or signature-ingress claim, and no voting.

Hosted CI: Preview checks run 52451870680 showed a failed Python 3.10 job and cancelled 3.12 job without accessible logs; retry requested. This is not a hosted CI pass, and the failure cause is unverified.

### macOS ARM64 reproduction
Owner Mac at `9287962777ae851e0ad3a09139774af5bc919ada`: same integrated ordinary bank receipt as Linux ARM64: 24 execution comparisons, 48 represented account comparisons, six forms, status/fee/units/data matched. Both platforms retain `reference_signature_enforcement: false`, `full_runtime_execution: false`, and `voting: false`.

The requested Preview checks retry also failed/cancelled with no recorded steps; hosted CI remains unqualified.

### Ordinary shift forms on both platforms
Owner Linux ARM64 and macOS at `fad385b43e8dcbca8f9fbacf8081f81fca3c1b7e`: 36 ordinary execution comparisons, 72 represented account comparisons, six shift forms (immediate/register logical left/right and arithmetic right) matched local Agave 4.5.2 on status, fee, consumed units and data. The tested shift operand is 15; the candidate explicitly limits the modeled count to 0..63. This adds ordinary fixture evidence, not exhaustive shift semantics. Combined with bitwise fixtures: 12 forms and 60 execution/120 named-account comparisons per platform, not complete runtime coverage. No voting.

### Audit and ordinary instructions on Linux x86-64 (Dec 29, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0.

The earlier results, repeated at `c8373e641a1f8db829e27362876f65a717ab92da` on a third platform:

- CV-16: 768 scalar model comparisons, 24 bitwise and 36 shift executions, all matching. The interpreter below gives the same three reference receipts, byte for byte.
- CV-15: 51 of 51 bank hashes, 16,776 represented account comparisons and 160 signed local transactions. Checkpoint roundtrips were not repeated.

What the audit found:

- The instruction inventory read the frozen CV-14 interpreter, so it left out the bitwise and shift forms. It also had no denominator. It now counts CV-16 against the 113 opcodes that the reference verifier accepts for v3.
- Every bitwise and shift fixture used 15 as its right operand. Negative immediates and other shift counts were untested.
- A register shift by 64 or more is ordinary in the reference: the count wraps around. The earlier interpreter refused it.
- The earlier interpreter did not check code that a program never reaches. The reference refuses such a program when any part of it is invalid.
- CV-15 needs its own reference program: the CV-14 M4 crate with `src/main.rs` replaced by `research/cv15/agave_bank_inputs.rs`. No document said so. The plain M4 program stops with `KeyError: 'reference_inputs'`.

New comparisons:

- `verifier_reference.py`: 163,718 short programs, accepted or refused exactly as the reference verifier does. What a call reaches is not compared.
- `ordinary_reference.py`: 96 arithmetic, byte-order and branch instructions on 23,208 operand pairs, then 200 random programs that mix them, 3 runs each. 1,752 transactions and 1,770 accounts agree with Agave's bank on status, fee, compute units and account contents. Shift immediates cover every valid count.
- All 340 blocks of CV-14 M4 still lead to the hash of Agave's answers with this interpreter in place of the frozen one.
- 14 altered rules, one at a time, are all noticed.

Not covered: calls, syscalls, stack, heap, read-only data, other file versions, and programs that fail with a division by zero, a memory fault or no units left. Those stop with `Unsupported`. Operands are samples, not all values. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Function calls and the stack on Linux x86-64 (Dec 29, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0.

- `calls_reference.py`: 18 programs that each show one rule, 2 runs each, then 300 random programs of five functions, 3 runs each. 936 transactions and 946 accounts agree with Agave's bank on status, fee, compute units and account contents.
- The rules: every load and store width on the stack, saved registers, frame pointers, 1 to 63 nested calls, calls through a register, a pointer into the caller's frame, and a stack that is zero at the start of each run.
- 12 altered rules, one at a time, are all noticed.
- The earlier results have not changed: the ordinary and verifier receipts are the same, and so is the hash of the 340 blocks of CV-14 M4.

The 64th nested call and a call to outside the code fail in Agave with `ProgramFailedToComplete`. Here they stop with `Unsupported`.

Not covered: syscalls, calls between programs, heap, read-only data, other file versions, and programs that fail as above. Programs are samples. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Syscalls and read-only data on Linux x86-64 (Dec 29, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0, solana-syscalls 4.5.2.

- `syscalls_reference.py`: 49 programs that each show one rule and the Hello program that `compiler/sbpf_hello.py` compiles, 2 runs each, then 300 random programs of 24 steps, 3 runs each. 1,000 transactions and 1,010 accounts agree with Agave's bank on status, fee, compute units and account contents.
- The rules: 12 syscalls with their units on both sides of each limit, ranges that overlap, empty ranges, the registers after a syscall, syscalls inside nested functions, read-only data at every load width, and a program that uses exactly 200,000 units.
- 29 more programs fail in Agave, and all of them stop here with `Unsupported`. They cover bad addresses, alignment, text that is not UTF-8, unknown syscalls, one unit too many, and files with a wrong segment.
- 23 altered rules, one at a time, are all noticed.
- The earlier results have not changed: the ordinary, calls and verifier receipts are the same, and so is the hash of the 340 blocks of CV-14 M4.

One earlier gap is closed: this loader ignored a segment's physical address. Agave refuses a file where it differs from the virtual address, and now this loader does too. The frozen CV-14 loader still ignores it.

The CV-16 bank loads its own files, because the frozen bank refuses a file with read-only data.

Not covered: the other 32 syscalls, calls between programs, heap, the text of log messages, other file versions, and the error and units of a program that fails. Programs are samples. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Faults of the virtual machine on Linux x86-64 (Dec 30, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0.

- `fault_reference.py`: 32 titled transactions, then 200 random programs that can divide by zero, 3 runs each. 632 transactions, 162 of them failed, and 757 accounts agree with Agave's bank on the exact error, fee, compute units, account contents and total lamports.
- Division by zero: all four instructions, each alone in a transaction and after a write to the account. The write is undone and the fee stays.
- Units: both sides of each limit, a loop that never ends, a syscall that costs too much, what one instruction leaves for the next, and the cap of 1,400,000.
- 14 altered rules, one at a time, are all noticed. A snapshot after each titled transaction changes nothing.
- The results of returned errors, ordinary instructions, calls and syscalls have not changed.

Until now the CV-16 bank gave every instruction its own 200,000 units. Agave shares them across the transaction, and now this bank does too.

Not covered: memory faults, other failing syscalls, calls nested too deep, calls to outside the code, Compute Budget instructions, and everything listed above for syscalls. Programs are samples. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Memory faults on Linux x86-64 (Dec 30, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0, solana-syscalls 4.5.2.

- `memory_reference.py`: 946 transactions, 721 of them failed, and 4,809 accounts agree with Agave's bank on the exact error, fee, compute units, account contents and total lamports. 26 of them have an answer written by hand.
- Places: both sides of every edge of five kinds of accounts, their reserve, the read-only data, the stack, the heap and the input, each with a load, a store, a copy from it and a fill, of 1 and 8 bytes. Then 250 random programs of up to 8 accesses, 2 runs each.
- 162 more transactions stop here with `Unsupported`, because they write to the input around the account data. They were not compared.
- 23 altered rules, one at a time, are all noticed. An unaltered copy changes nothing.
- The results of faults, returned errors, ordinary instructions, calls and syscalls have not changed.

The comparison found one gap: Agave puts the address of each account after the program's address in the input, and this interpreter did not. Now it does. The frozen CV-14 interpreter still does not.

Not covered: changes of lamports, owner or length by a program, Compute Budget instructions, and everything listed above for syscalls. Programs are samples. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Changes of lamports, owner and length on Linux x86-64 (Dec 30, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0.

- `account_reference.py`: 666 transactions, 301 of them failed, and 5,295 accounts agree with Agave's bank on the exact error, fee, compute units, account contents and total lamports.
- 57 of them have an answer written by hand. 600 are random, with one to three instructions of two programs. Every second one only does what a program may do. 9 run `box.crust`, whose rules Crust proves.
- 25 altered rules, one at a time, are all noticed. An unaltered copy changes nothing.
- `memory_reference.py`: the 162 transactions that stopped before now run and agree too. That makes 1,108 transactions, 830 of them failed, and 5,627 accounts. The error, fee and units of the 946 earlier transactions are the same as before, compared one by one. `memory-receipt.json` holds the new run.
- The results of faults, returned errors, ordinary instructions, calls and syscalls have not changed.

This part also corrects one rule for System: accounts that it creates count toward the 20 MiB that a transaction can add. The frozen CV-14 bank does not count them.

Not covered: Compute Budget instructions, calls between programs, sysvars, and everything listed above for syscalls. Programs are samples. The proof of `box.crust` says nothing about this bank. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.

### Calls between programs on Linux x86-64 (Dec 30, 2026)
Author's run, not independently reviewed. Rust 1.99.1, Agave 4.5.2, solana-sbpf 0.27.0, solana-syscalls 4.5.2.

- `invoke_reference.py`: 938 transactions, 370 of them failed, and 7,812 accounts agree with Agave's bank on the exact error, fee, compute units, account contents and total lamports. The accounts of the programs and of System are compared too.
- 238 of them have an error or a success written by hand, most of them once with a C list and once with a Rust list. 700 are random: up to 9 calls, up to 5 programs open at once, with changes of data, lamports, length and owner before, inside and after the calls.
- 70 altered rules, one at a time, are all noticed. An unaltered copy changes nothing.
- The receipts of account changes, memory faults, faults, returned errors, ordinary instructions, calls inside a program and syscalls have not changed. The inventory in `receipt.json` now counts 16 syscalls.

The comparison found one mistake while this part was written: System's account holds `solana_system_program` in Agave 4.5.2, and this bank had a shorter text.

Not covered: the other 28 syscalls, Compute Budget instructions, built-in programs other than System, programs as writable accounts, and calls made by the Rust or C SDK itself: the programs here are made by the test. Programs are samples. No signatures, consensus or voting. ARM64 has not run this part. Hosted CI has not run.
