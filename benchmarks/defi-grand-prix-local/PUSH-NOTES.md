# Local Grand Prix snapshot

This bundle is the local DeFi Primitive Grand Prix work, including:

- baseline report `defi-grand-prix/REPORT.md`
- compression report `defi-grand-prix/BEAT-ROOTBIT.md`
- rewritten ELFs in `defi-grand-prix/beat-rootbit/`
- Track G matched benchmark gate in `defi-grand-prix/grand-prix-gate/`
- harness, programs, proofs, competitors, and AMM Arena receipts
- later experiment files in `experiments/`

The smaller ELFs are local sBPF rewrites of compiled bytes, not compiler source changes.

Latest local report at snapshot time says:
- SPL CPI transfer: 1178 CU / 1504 B vs Rootbit 1179 CU / 1584 B
- Staking: 133.67 CU / 2352 B vs Rootbit 143 CU / 2872 B
- Vesting: 101.43 CU / 2776 B vs Rootbit 111 CU / 2880 B
- LP: 218.43 CU / 6856 B vs Rootbit 239.43 CU / 5216 B

These are local LiteSVM results, not an independent replay and not a proof.
Z3 compiled-byte proofs were not rerun on the rewritten bytes.
Lean 4.36.0 exact-ELF and deployment were not run.
LP swap refusals can return a different error code while still refusing and leaving state unchanged.
Rootbit escrow and Rootbit AMM were not scored.
