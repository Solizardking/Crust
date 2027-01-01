# Crust Track G — matched benchmark gate

Status: standalone local prototype, not integrated into Crust. No real benchmark was executed in this workspace. The supplied BEAT-ROOTBIT.md describes a different workspace; its original source, rewritten binaries and raw case observations are not present here. Do not substitute a fixed-ABI model for real SPL Token CPI.

## Priorities

1. Restore the actual Track G source checkout, runner, fixture corpus, expected states and raw receipts from the original agent. Preserve SHA-256 of baseline and candidate ELFs; capture source revisions and toolchains. Record the exact compatibility profile and logging policy. Keep the existing measurements unchanged as historical author-reported data.
2. SPL CPI: target <= 1178 mean accepted CU against the reported Rootbit 1179. Maintain the actual token CPI and all validation, semantics and refusal behavior. Move legitimate optimizations into compiler source, not manual binary patches. Compare independently with the original pinned corpus and add general-purpose boundary fixtures. No claims about programs on a live cluster.
3. LP: target <= 5215 bytes against the reported 5216 B Rootbit baseline, preserving all instructions and full state semantics. Prefer generic compiler size improvements, common-code sharing and measured code-size passes. If the source functionality differs, make a separate lane and do not rank it as equivalent.
4. Obtain new scoped proof receipts for **exact new ELF digests**. Previous baseline proofs do not carry over. Report proof coverage and any unsupported instructions accurately. Independent local replay and reviewer sign-off before presenting as a verified record.
5. Run Track G on pinned LiteSVM, preserving the distinction between the 0.29.0 Python binding lanes and AMM's 0.18.4 runtime. Capture both successful and rejected calls, including full canonical state and expected outcomes. Compare each competitor on genuinely equivalent workload/ABI/validation/logging; mark unsupported cases unranked. No funds, live transactions or deployments.

## Historical, author-reported local results (not rerun here)

| Lane | Crust candidate mean CU | Candidate bytes | Rootbit mean CU | Rootbit bytes |
|---|---:|---:|---:|---:|
| SPL CPI | 1181 | 1528 | 1179 | 1584 |
| Vesting | 101.43 | 2776 | 111 | 2880 |
| Staking | 133.67 | 2352 | 143 | 2872 |
| LP | 225.29 | 8616 | 239.43 | 5216 |

Reported 59/59 local test cases include escrow, which is unranked against Rootbit. AMM is separately measured. Compiler source improvements and verification of rewritten ELF proofs remain pending.

## Gate usage

`python3 -m unittest -v test_gate.py` (eight synthetic receipt-checker tests).

`python3 trackg_gate.py baseline/receipt.json candidate/receipt.json`

Receipts contain schema `crust/track-g/v1`, `offline: true`, a `lane` (`spl-cpi`, `vesting`, `staking`, `lp`, `escrow`, `amm`), `compiler_revision`, runtime/version string, exact lowercase hex SHA-256 strings for `workload_sha256`, `oracle_sha256`, `runtime_features_sha256`, `abi_sha256`, plus `logging_policy` and `validation_policy` identifying matched semantics. Provide `elf_file` relative to receipt directory, `elf_bytes`, `elf_sha256` and an array `cases`. Each case contains unique `id`, booleans `accepted`, `expected_accepted`, hex SHA-256 of canonical complete state in `state_before_sha256`, `state_after_sha256`, `expected_state_after_sha256`, integer `total_cu`, integer `error_code`, integer `expected_error_code`, and for successful SPL transfers `observed_token_cpi: true`. Cases and expected outcomes must match, including error codes. Use separate policy-normalized receipts only when raw native errors are also retained and mapping is reviewed; do not conceal ABI differences.

The gate independently verifies the presented ELF bytes and receipt internal consistency, not actual execution, source/workload/oracle hash provenance, CPI traces, proof verification, or the authenticity of any asserted observations. Connect a trusted runner and independently recompute source, corpus, oracle and trace provenance before using it in a public benchmark. The tests use dummy ELF bytes and invented receipt rows solely to test the checker. It never executes an ELF, signs, deploys or contacts a network. No claim of improvement follows from passing the tests.
