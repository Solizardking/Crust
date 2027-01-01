# Local DeFi Primitive Grand Prix snapshot

This directory is a copy of local Grand Prix work. It is not a compiler change and it is not a proof.

The smaller ELFs under `defi-grand-prix/beat-rootbit/` are local sBPF rewrites of compiled bytes.

Latest local report at snapshot time, solders LiteSVM 0.29.0:

| Lane | Local rewrite | Rootbit |
|---|---|---|
| SPL CPI transfer | 1178 CU / 1504 B | 1179 CU / 1584 B |
| Staking | 133.67 CU / 2352 B | 143 CU / 2872 B |
| Vesting | 101.43 CU / 2776 B | 111 CU / 2880 B |
| LP deposits and withdrawals | 218.43 CU / 6856 B | 239.43 CU / 5216 B |

LP is still 1640 B larger than Rootbit.

These are local LiteSVM results, not an independent replay.

- Z3 compiled-byte proofs were not rerun on the rewritten bytes.
- Lean 4.36.0 exact-ELF verification was not run.
- Deployment was not run.
- LP swap refusals can return a different error code while still refusing and leaving state unchanged.
- Rootbit escrow and Rootbit AMM were not scored.

`defi-grand-prix/src/` was in the local snapshot, but it is omitted here. It is a copy of the compiler checkout with git history removed, and `diff -rq` against commit `70fd5bed31f9faa9b7d02841d9aa6c6352d3132b` found no differences. `SOURCE_REVISION.txt` records that revision.

Replay logs are included even though `*.log` is gitignored, because they are part of the local receipts.

Snapshot archive SHA-256: `5ac4cfae1a2108c42930be13f01a64f998efa76fd03a64428b2984556b3d0669`.
