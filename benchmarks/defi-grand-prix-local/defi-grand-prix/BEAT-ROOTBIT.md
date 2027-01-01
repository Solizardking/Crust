# Beat Rootbit — local ELF compression

Local only. No push, PR, merge, post, deploy, sign, or spend.

Revision: `70fd5bed31f9faa9b7d02841d9aa6c6352d3132b` (Merge pull request #804). Working tree clean.

The smaller ELFs are local sBPF rewrites of compiled bytes, not compiler source changes. No compiler change was used for these results.

Runtime for the five new lanes: solders LiteSVM 0.29.0. AMM Arena stays on LiteSVM 0.18.4 and is not mixed into these CU numbers.

## Before / after

"Before" is the previous local rewrite. Primary CU is the mean of successful actions: SPL successful transfers; staking successful stake, unstake, and claim; LP successful initial deposit, deposit, and redeem; vesting successful withdrawals.

| Lane | Crust before CU / ELF | Crust after CU / ELF | Rootbit CU / ELF | After vs Rootbit |
|---|---|---|---|---|
| SPL CPI transfer (separate lane, CPI kept) | 1181 / 1528 B | 1178 / 1504 B | 1179 / 1584 B | wins both: CU by 1, ELF by 80 B |
| Vesting withdrawal | 101.43 / 2776 B | unchanged, 101.43 / 2776 B | 111 / 2880 B | wins both |
| Staking reward accounting | 133.67 / 2352 B | unchanged, 133.67 / 2352 B | 143 / 2872 B | wins both |
| LP deposits and withdrawals | 225.29 / 8616 B | 218.43 / 6856 B | 239.43 / 5216 B | CU wins by 21.00; ELF loses by 1640 B |
| Escrow settlement | 133 / 4656 B | unchanged | not scored | Rootbit cannot split a release |
| AMM Arena (LiteSVM 0.18.4) | 295.50 logged / 3288 B | not rebuilt | not in receipt | not a Rootbit comparison |

LP primary calls after this rewrite: initial deposit 173, deposits 229 / 229 / 229, redeems 223 / 223 / 223. Mean 1529 / 7 = 218.43.

## What changed in the binary

SPL CPI transfer, 1528 B to 1504 B, success CU 1181 to 1178:
- Entry now does `add64 r1, 0x5218`, and r1-based loads use offsets adjusted by -0x5218. That reaches the instruction data with signed 16-bit offsets, so the cursor setup (`mov r4, r1`, `add r4, 0xa300`, and the later cursor adds) is gone.
- The token-program pointer is rebuilt as `mov r4, r1; add r4, 0x2868`.
- The `mov r0, 0` after `sol_invoke_signed` is gone. On success r0 is already 0. If the CPI fails, the program now returns the CPI error instead of overwriting it with 0.
- The real `sol_invoke_signed` remains. Balance, owner, mint, and overflow checks remain. All four refusals still refuse: transfer 0 code 6000, non-owner code 1, different mint code 6001, more than balance code 4.

LP, 8616 B to 6856 B:
- `swap_a_to_b` and `swap_b_to_a` now share one swap body. On the `swap_b_to_a` discriminator the program swaps reserve_a/reserve_b and bucket_a/bucket_b, sets a stack flag, and runs the shared body. Success and error exits go through a restore routine that swaps those four fields back when the flag is set. The flag is initialized to 0 at entry, so this does not depend on the stack starting at zero.
- Both swap discriminators remain: `3905539dadec7e60` and `abc94a68668024a2`.
- Dead zero stores in `create_pool` and `open_position` that were overwritten before any read were removed. The later zeroing of new-account fields was kept.
- Call-argument spills that only moved values into r6/r7/r8 before muldiv calls were replaced by direct loads or a register move.
- Two ceiling-division sequences no longer spill the product and divisor through the stack; the divisor stays in r5.
- Sixteen `lddw r3, 0xffffffff` loads were replaced by `ldxdw r3, [r10 - 0x70]`, after one store of that constant at entry.
- Eight unreferenced error stubs were removed.
- The 128-bit muldiv helper was kept.

Staking and vesting bytes were not changed.

## Correctness

Final replay, solders LiteSVM 0.29.0:
- SPL 7/7
- vesting 12/12
- staking 13/13
- LP 18/18

Escrow was not rerun in this pass and was not changed.

LP swap differential against the previous 8616 B LP ELF: 44 cases, 36 matched, 8 differed. The 8 differences are `swap_b_to_a` refusals that still refuse and leave state unchanged, but return the shared-body `swap_a_to_b` error code. Examples: b2a input 1 returns 6031 instead of 6037; b2a input 0 returns 6028 instead of 6034; unfunded b2a returns 6026 instead of 6032. Successful swaps, chained swaps, and `swap_a_to_b` refusals matched, including state. The harness scores success/refusal and state, not the error code. Swap instructions were not removed.

## Status separation

- Build: local binary rewrites succeeded. These are rewritten compiled bytes, not a compiler change.
- Runtime replay: passed on solders LiteSVM 0.29.0, counts above.
- Z3 compiled-byte proof: not rerun on the rewritten bytes. `crust program` proves the ELF it compiles from source, and it uses divider metadata from that compilation. The earlier baseline proofs do not cover these rewritten bytes.
- Lean 4.36.0 exact-ELF: not run.
- Deployment: not run.

## Remaining gaps

- LP ELF: 6856 vs Rootbit 5216, gap 1640 B. CU already wins, 218.43 vs 239.43.
- Rootbit LP has no swap instructions. The shared swap body is about 984 B, plus about 104 B for the `swap_b_to_a` check and field swap, and about 88 B for restore. Removing swaps would change behavior and is not allowed. Even without the swap body and the `swap_b_to_a` glue, the remaining code would still be above Rootbit's 5096 B of code.
- Exact repeated instruction sequences left in this LP ELF are about 616 B if outlined through calls, and that outlining was not applied. Collapsing the distinct error stubs would change error codes and save at most about 528 B. Those two together would still leave a gap.
- SPL, staking, and vesting now beat Rootbit on both primary CU and ELF size, on this local LiteSVM replay only.

## Artifacts

- `/workspace/defi-grand-prix/beat-rootbit/spl_transfer.so` 1504 B sha256 `10294359c015676a512c39b7de47cb2eab838998c1563c7cbd78dcd1886cfb92`
- `/workspace/defi-grand-prix/beat-rootbit/staking.so` 2352 B sha256 `83e41f9db4ffbcf348fc3b4bfa8d4565adac05c12e63988b998a2abc241443c0`
- `/workspace/defi-grand-prix/beat-rootbit/lp.so` 6856 B sha256 `1aed35508bc735662e43bee3b33c715d8098b06250da6bffeaa9bd108b4b16c5`
- `/workspace/defi-grand-prix/beat-rootbit/vesting.so` 2776 B sha256 `691504565eb9a22fbe91e7ad7484958b3d35e8da9dfafdbcca703226288075de`
- `/workspace/defi-grand-prix/beat-rootbit/replay.log` sha256 `70cc9d66c8970caf104773fc6207323fc921db51cdea9d9e48b0c827329faf50`
- `/workspace/defi-grand-prix/beat-rootbit/lp-swap-diff.log` sha256 `43034efb5d99d7bf294b79a9567e3d3ebd2b95f576d65cd27d7ea72d922f24dc`
