# SolanaBench · Independent Track C replay

Submitted by 0sumTX (0tx) for [#793 Track C](https://github.com/Solizardking/Crust/issues/793) using **[Mycelium SolanaBench v0.1.0](https://github.com/useMycelium/mycelium-benchmarks/releases/tag/v0.1.0)**, frozen December 26, 2026. Mycelium designed the benchmark and published the Rootbit, Rattlec and Anza Rust programs. We wrote Crust and Lean 4 versions with coding agents, then audited how the source expressions matched.

**Crust won 47 of the 48 synthetic workloads. Rootbit won the other by one compute unit.** All six configurations passed the measured cases. This evidence contribution uses independent implementations. It does not verify the author’s 35.4691 CU run or attempt the sub-35 target.

[Results and the one-CU difference](RESULTS.md) · [48-workload comparison](receipts/track-c.csv) · [Method and proof limits](METHODOLOGY.md) · [Toolchain pins](checksums/UPSTREAM_PINS.json)

## Reproduce the matched study

From the repository root, enter `benchmarks/solanabench-track-c/` in a fresh checkout. Use Bash, Git, curl, Python 3, Node and npm. The full run also needs Lean and Lake on PATH. We used Python 3.13.8, Node 24.24.0, Lean 4.36.0 and macOS arm64. The Lean projects pin the toolchain. Allow time for a native build, two Lean profiles and 48 kernel checks.

```sh
shasum -a 256 -c checksums/KIT.sha256
./reproduce.sh --suite matched --samples 10000 --with-proofs --with-kernel-proofs --jobs 5
```

The first run downloads pinned upstream inputs into `.deps/` and builds local programs. Review third-party code before running it. Simulations use LiteSVM locally. No wallet, RPC, signing, live transactions or paid compute service is needed. A new extraction with an empty npm cache and no `LOCAL_*` overrides avoids reusing builds.

For a quick check of the download, Crust compiler and three baselines without Lean, run `./reproduce.sh --suite matched --samples 10 --skip-lean`. This covers ten valid inputs and all 14 refusals per workload. It cannot establish the published means or any Lean result.

## What to report back

Only accept a successful **full** command with 48 kernel passes, the formula pass and **both** receipt comparisons marked `PASS`. On failure, keep the log and identify the first differing workload, profile and field. Files left by a failed run can be incomplete.

- The full run compares the results with [certify](receipts/matched_five_48_certify.json) and [default](receipts/matched_five_48_default.json). It checks all metrics and 192 CSV hashes, one observation file and one refusal file per workload in each profile.
- Inspect `.work/receipt-five-matched-{certify,default}.json` and `.work/five-matched-{certify,default}/w*-{observations,refusals}.csv`. The two runs share four implementations. Count each shared implementation once.
- Inspect `.work/lean-matched/formulas.log` and `.work/lean-matched/kernel-proofs/*.log`. Match each PASS to the SHA-256 of the corresponding `--certify` binary. [Recorded excerpts](receipts/lean-checks.txt) include the low12 result. Logs summarize what was checked. Run the proofs to verify the theorems yourself.
- Compare per-program byte counts and hashes with the [build manifests](receipts/builds/). `--jobs` controls concurrent replay workers. Reduce it if memory is tight.

For the earlier comparison use `--suite oracle`. Its two known build failures and one proof failure are confined to [that historical track](RESULTS.md#historical-track). `--suite both` runs each separately. The published leaderboard uses only `matched`.

## Credit and provenance

[Mycelium](https://github.com/useMycelium/mycelium-benchmarks/tree/d02fb48c52324bcb1117da4df01ad3aaf433ea6c) supplied the workload definitions, generator, reference values, test vectors, 144 baseline binaries and published Anza 10K data. We replay those binaries. We independently implemented the runner and new programs. Our Crust sources differ in provenance from the author's [reported run](https://github.com/Solizardking/Crust/pull/773#issuecomment-8100352464).

| Implementation | Revision or build |
|---|---|
| [Rootbit](https://github.com/SrMessiSOL/rootbit/tree/8092811ec5bd1f22700fc9d43f4455c65f3aeee0) | Mycelium ELF · `8092811e` |
| [Rattlec](https://github.com/RattleSolana/rattlec/tree/109dccc01e11351735b1d96b33fba8f4c6960118) | Mycelium ELF · `109dccc0` |
| [Anza Rust](https://github.com/anza-xyz/platform-tools) | Mycelium ELF · platform-tools v1.57, sBPF v3, opt-level 3, fat LTO, one codegen unit |
| [Crust](https://github.com/Solizardking/Crust/tree/566109af104b81d76e9ea4697ddf41fdb96b1768) | 0tx programs · PR #773 at `566109af` |
| [Lean 4 via lean-svm](https://github.com/aeyakovenko/lean-svm/tree/f2dc7945dbd2af8a30c18a4a1fa6e33911d49995) | 0tx programs · `f2dc7945`, as pinned by [percolator-lean](https://github.com/aeyakovenko/percolator-lean/tree/8504f03c9fceba94c1f2bf6dcb0d2b74b3236329) |

The kit contains 0tx sources, analysis and derived measurements. [The fetch script](scripts/fetch.sh) retrieves third-party files directly. We found no repository-wide license at the Mycelium pin. Its Rootbit license is scoped separately. Upstream code, release archives, binaries and raw observation rows are excluded. Each upstream project retains its own terms.
