# Crust versus Fang: signed swap replay challenge

**M0 is a real offline baseline, not a head-to-head win or network benchmark.** This folder gives the first reproducible Crust workload, a pinned upstream corpus verifier, and precise promotion gates. Do not put any M0 speed on the same leaderboard as Fang.

## Public reference

[BastianMIllan/rattlesnake, research/nasdaq-day](https://github.com/BastianMIllan/rattlesnake/tree/1e53a939a419572d0c8eb5ca5b59030195f664b6/research/nasdaq-day) at commit `1e53a939a419572d0c8eb5ca5b59030195f664b6`. The primary author report describes synthetic trades calibrated to Nasdaq's December 28, 2026 count, not actual Nasdaq transactions: 5,785 independent pools and 23,140 traders. The first 60 blocks contain 1,050,000 transactions (17,500 each); the full 2,516-block day contains 44,018,916. In this benchmark, an engine compares per-block state hashes and total CUs against stock Agave 4.5.1, and 57,850 pool/trader/vault/wallet accounts against a separate formula ledger.

| Reported upstream full-day result | Time (s) | Scope |
|---|---:|---|
| Fang CPU-only | 54.86 | All signatures on CPU; no GPU lane |
| Fang GPU-assisted median | 40.11 | GPU signature verification; CPU handles rest |
| Fang GPU-assisted median incl. cleanup | 41.30 | Same workload, includes background cleanup |
| Agave 4.5.1 | 174.71 | CPU signatures; tuned thread settings |

These are the upstream team's measurements, not independently reproduced here. They used AMD Ryzen 9 7950X3D (16 cores, 32 threads), RTX 4070 SUPER, and Ubuntu 24.04 under WSL2. Their replay excludes generating the blocks, initial state loading, networking, actual votes/consensus, leader production, disk ledger writes and ordinary transaction logs. They disclose eight negative-control failures (one known duplicate-footer fault) and a missing compiler protection. Respect those boundaries; don't silently weaken Crust security to improve performance.

The published input artifact hashes and Git blob identities for the reference material are frozen in `upstream.json`. We reference their Apache-2.0 repository and its NOTICE. No upstream program, patch, dataset, images, source code or prose has been vendored; the JSON contains factual identifiers and hash values only. All code in this folder is independently written.

## M0: signed local smoke lane

`replay_m0.py` compiles Crust's existing 24-byte draft AMM and constructs signed legacy Solana transactions with explicit fixture-only keys. It uses `solders==0.29.0` local LiteSVM, never RPC. Inputs are pre-generated using the existing pure-Python arithmetic reference. Replay decodes wire bytes, verifies every signature independently and again inside LiteSVM, executes every program, checks each swap's complete modeled 24-byte pool value and owner/lamports, reconciles payer balances/fees at each batch boundary, and measures transaction CU. It tests invalid signatures and duplicate transactions through the actual local VM and requires refusal without account changes.

**Not covered:** token CPI/trader accounting, actual ledger block processing, blockhash history, vote state, bank hashing, Agave runtime comparison, live market or consensus. `--blocks` names batches only and its output hashes are explicitly labeled modeled-state hashes. The replay uses one deterministic funded test payer and one stable fixture blockhash; this is not the upstream transaction structure. No production-use keys or broadcasts. Generation and setup are excluded; wire decoding, both signature checks, swap execution and modeled-state comparisons are included. No parallel CPU optimization in M0.

From the repository root, with the existing replay dependencies and Python 3.12+:

```sh
python -m pip install solders==0.29.0
PYTHONPATH=. python -B benchmarks/fang-challenge/replay_m0.py --blocks 4 --per-block 32 --pools 8
PYTHONPATH=. python -B benchmarks/fang-challenge/replay_m0.py --blocks 16 --per-block 128 --pools 64
PYTHONPATH=. python -B benchmarks/fang-challenge/replay_m0.py --blocks 4 --per-block 32 --pools 1
PYTHONPATH=. python -B -m unittest discover -s benchmarks/fang-challenge -p 'test_*.py'
```

Use the repo's pinned toolchain environment; do not execute this test with a real signing key. No generated benchmark artifacts are automatically written or uploaded. Record complete receipts externally from stdout if desired. Timing varies; only deterministic semantic counters and SHA-256 digests should be equal on replay.

M0 development run on Linux x86_64/Python 3.12.16/solders 0.29.0 and unchanged compiler/native trees from `0b15f3b9ca80030b63015c71ed477c0dd6a65350`:

- 128/128 signed swaps, 4/4 modeled batches, 9 modeled accounts; program compiled to 4,744 bytes (SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`).
- 9,336 CU, 640,000 test lamports paid in fees. Invalid signature and duplicate rejected without account changes.
- Deterministic corpus digest `1e447dac254fb37cd109c5f65bc64ff15abe7c4e621ea899d8e3337d8da712b5`; final modeled-state digest `4fd023f365f20cdd050305126d1d166068d1b4d0602f624d853c6d8901006c0e`.
- Expanded M0: 2,048/2,048 signed swaps, 16 batches, 65 modeled accounts, 149,532 CU and 10,240,000 test lamports, all state checks and negative controls passed. Corpus digest `8f475ddb06f0fb56a90b945155cf66c257bd91f5af89367af112409564bce4c8`; final modeled-state digest `7369a8b8cdbce4c0e9a013bd2a7b0505e060f2a637e78e8fb24f420903b9a215`. Measured serial replay 345.3 ms (~5,930 swaps/s) on this cloud VM, excluding generation/setup, **not comparable to Fang**.
- Nine focused tests passed in the same environment by executing these files in memory (workspace denied file creation). Full upstream corpus, ARM64, hosted CI, independent reviewer and current-main test replay not performed.

## M1: exact upstream small corpus

Obtain a **separate** trusted checkout of the pinned Rattlesnake repo and independently review its upstream build scripts before running them. The upstream README lists required Linux x86_64 hardware/software; use a CPU-only lane. Do not use source from an unpinned branch. Upstream provides `day.sh small make agave fill` after building its required binaries (the `make` step generates the synthetic dataset, Agave computes expected hashes and `fill` writes them). Follow their documented setup and transfer the seven resulting files to a local read-only corpus directory. No full-day build is launched by this folder.

Our verification adapter never executes the external code nor downloads artifacts:

```sh
PYTHONPATH=. python -B benchmarks/fang-challenge/verify_upstream.py \
  --upstream /path/to/pinned/rattlesnake \
  --corpus /path/to/prepared/small \
  --candidate-rows /path/to/our-physical-replay-hashes.txt \
  --profile small
```

The candidate text format is exactly `slot base58_hash total_CU`, one line per actual replayed block. The adapter verifies all fifteen upstream Git blob identities and all seven generated artifact SHA-256 hashes, rejects missing/tampered files, requires the 60 (small) or 2,516 (day) rows in order, compares every hash and CU, and sums 852,864,580 CU (small) or 35,781,674,146 (day). A supplied matching file could be copied; this is **not a physical replay verifier** and its receipt always labels signature, execution, account and speed evidence as false. It cannot by itself qualify a race.

### Implementation sequence and exit gates

1. **M1 actual reference replay:** extend CV-17 native runtime integration with the pinned Agave 4.5.1 replay boundary rather than treating modeled Python as bank parity. Decode packed blocks and ordered transactions, keep immutable committed frame/fixture identifiers, initial account state and limits; reproduce all 60 state hashes and CU totals with every signature genuinely verified, 1,050,000 executed swaps and all 57,850 expected final account balances. Expose explicit failures, unsupported cases, misses and false rejects rather than skipping. Preserve version split: CV-17's Agave 4.5.2 qualification cannot count for the 4.5.1 race.
2. **M2 same-work scheduler:** build CPU-only parallel scheduling respecting account read/write conflicts, ordered updates and rollback; add serial versus parallel byte-identical per-block receipts, all-signature verification, fee and duplicate checks, same-block dependencies, hot single-pool baseline, mixed pools and no-lookahead lane. Toolchain versions and hash identity included. Reject wrong signature, altered transaction, inconsistent block/entry hash, reordered entry, wrong vote certificate, wrong state hash, extra lamport and duplicate footer. Do not disable a safety check to make the result faster.
3. **M3 exact machine-code lane:** preserve normal engine protections; compile to CPU native code only with exact program identity and independently checked lowering correspondence (or report unverified execution and disqualify the verified-engine lane). Measure verifier/compilation cost on clock. Crust reference execution must be independently checked; do not substitute a proof for runtime verification.
4. **M4 full day:** run `--profile day` only when the small baseline has passed and the isolated host has enough memory/disk. Run at least three rounds with fixed versions, CPU affinity and same host for all competitors; publish median + spread, CPU count, peak RSS, host OS, CPU/GPU status, generation/setup/teardown separately, per-block p50/p95/worst, all CU and state roots. Report full wall-clock including cleanup as well as upstream clock. Never compare GPU acceleration to CPU-only as an architectural win. Track memory and throughput together.
5. **M5 adversarial lane:** hold out independent data, competing workloads and negative controls; demonstrate the same answers on a fresh independent host. Then compare real recorded blocks separately, with clear runtime limits; separate offline replay from Devnet shadow, voting and mainnet.

Winning criterion: exact same signed corpus, pinned versions, comparable hardware and clock boundaries, all agreed state/CU and ledger checks plus independent validation. Target <54.86s CPU-only for the full day on comparable reference hardware and <40.11s only in a separately labeled equivalent GPU-assisted lane; these are research goals, not a promise or a current result. Report all losses and configuration differences. No live trading, transaction submission, voting or deployment.
