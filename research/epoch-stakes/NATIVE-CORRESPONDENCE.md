# S5 — Native SBF Correspondence & Disassembly Review

**Status:** Bounded correspondence established (Z3 bytecode+rule proof + Lean 4.36.0 step-machine refinement + 10,000-seed LiteSVM ELF differential execution). Full mechanized SBF-ISA semantics in Lean and variable-length raw wire parsing inside SBF remain explicitly marked open.

## 1. Reproducible SBF ELF Build & Tool Versions

- **Source:** `research/epoch-stakes/epoch_stakes_sbf.crust` (paired with pure scalar helper module `research/epoch-stakes/epoch_stakes.crust`)
- **Compiled ELF:** `research/epoch-stakes/sbf/epoch_stakes_verifier.so`
- **ELF Size:** `4,128` bytes
- **Reproducible ELF SHA-256:** `2d39a703b53b4f4937a52c463db5d6c8687a86d50fc63d30fe6c6cadc3c57262` (verified byte-for-byte identical across repeated `crust_sdk.build` invocations)
- **Z3 Proof Receipt:** `research/epoch-stakes/sbf/epoch_stakes_verifier.proof.json` — **33/33 rules proved** (`status: "proved"`, `z3 5.5.0`)
- **Tools:** `Python 3.13.5`, `solders 0.29.0` (LiteSVM), `z3-solver 5.5.0`, `Lean 4.36.0`, `llvm-objdump` (Solana `platform-tools v1.53`)

## 2. Disassembly & Instruction-Level Review (`llvm-objdump -d`)

Total disassembly: `501` lines (`sbf/epoch_stakes_verifier.so`). Every critical verification check maps directly to explicit SBF instructions:

| Check | Instruction / Function | Verified SBF Bytecode Addresses | Key SBF Instructions |
|---|---|---|---|
| **Count bounds (`1..=65535`)** | `open_snapshot` | `0x100000198..0x1000001b0` | `jlt r2, 0x1`, `jgt r2, 0xffff` |
| **Positive `total_stake >= 1`** | `open_snapshot` | `0x1000001b8..0x1000001c0` | `jlt r2, 0x1` |
| **Checked wire length (`24 + 40*n <= raw_len`)** | `open_snapshot` | `0x1000001c8..0x100000238` | `mov64 r3, 0x18`, `mov64 r4, 0x28`, `mul64 r4, r5`, overflow guard `div64 r6, r5; jne r6, r0`, `add64 r3, r4; jlt r3, r4`, `jlt r2, r3` |
| **Canonical zero padding** | `open_snapshot` | `0x100000240..0x100000248` | `ldxdw r2, [r1 + 0x2930]`, `jne r2, 0x0` |
| **128-bit `muldiv` threshold targets** | `open_snapshot` | `0x100000338`, `0x1000003c8`, `0x100000468` -> helper `0x100000b48+` | Overflow-free `total - muldiv(total, 2, 5)`, `muldiv(total, 2, 3) + 1`, `total - muldiv(total, 1, 5)` across full `[1, u64::MAX]` |
| **Account writable, owner & discriminator** | `check_entry` / `finalize_snapshot` | `0x100000580..0x100000608`, `0x1000008a0..0x100000928` | `ldxb r2, [r1 + 0xa]; jne r2, 0x1`, 4x 8-byte owner compare, 8-byte discriminator `-0x634d31ab6756496b` |
| **Positive stake & strict `(stake desc, key asc)`** | `check_entry` | `0x100000638..0x1000006a0` | `jle r2, 0x0`, `jgt r2, 0x1`, `jeq seen, 0`, `jlt stake, last_stake`, `jne stake, last_stake`, `jne key_lt_prev, 0x1` |
| **Checked cumulative sum (`no u64 overflow`)** | `check_entry` | `0x1000006a8..0x100000700` | `sub64 r3, r4; jgt r2, r3`, `add64 r2, r3; jlt r2, r3` |
| **Latch-once threshold crossing indices** | `check_entry` | `0x100000730..0x100000838` | Guard `jne *_set, 0x0`, compare `jlt next_cum, target`, store `idx` and set `*_set = 1` |
| **Exact sum & all 3 threshold indices** | `finalize_snapshot` | `0x100000930..0x1000009f0` | `seen == expected_count`, `cum_stake == total_stake`, all 3 `*_set == 1`, exact match on `claimed_slow/super/fast_idx`, then `finalized = 1` |

## 3. What Is Proved vs. Differentially Tested vs. Still Open

| Property | Status | Evidence |
|---|---|---|
| SBF bytecode satisfies all 33 program invariants & postconditions | **Proved (Z3)** | `sbf/epoch_stakes_verifier.proof.json` (`z3 5.5.0`, `33/33` rules proved on exact ELF `2d39a703...`) |
| `muldiv` target formulas == `Model.lean` targets for all `total >= 1` | **Proved (Lean 4.36.0)** | `sbf_agSlowTarget_eq`, `sbf_superTarget_eq`, `sbf_agFastTarget_eq` |
| Accepted `open -> check_entry* -> finalize` trace implies `StrictlyCanonical`, exact `sumStakes == total`, wire bounds & zero padding | **Proved (Lean 4.36.0)** | `sbfRunEntries_invariants`, `sbf_accepted_refines_model` (`28/28` total theorems, zero `sorry`, standard axioms only) |
| Compiled SBF ELF execution agrees with Python adapter & naive reference on 10,000 seeds + 224 truncations + boundary cases | **Differentially tested (LiteSVM)** | `tests/test_s5_native_correspondence.py` executing `sbf/epoch_stakes_verifier.so` in `solders 0.29.0` LiteSVM |
| End-to-end mechanized SBF ISA semantics in Lean (without trusting Z3 backend) | **Open** | Requires formal SBF instruction semantics + ELF loader model in Lean |
| Variable-length raw `[u64; n] + [Pubkey; n]` byte-slice parsing inside SBF (without host-supplied `key_lt_prev` / `padding_nonzero`) | **Open** | Crust's `program` language currently models fixed-size accounts and scalar instruction args; raw slice loop & 32-byte memcmp inside SBF remain open |
| On-chain `sol_get_epoch_stake` syscall authenticity & consensus finality | **Open** | Separate runtime/consensus gate; never claimed here |
