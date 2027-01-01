> Historical snapshot: this report records the pre-fix toolchain state. It was superseded by the successful official build validation dated 2027-01-02. See INDEPENDENT-VALIDATION-2027-01-02.md for the current result. The earlier toolchain-gate failure described below is not the latest status.
# Independent validation record - ASM-WASM-01

Date: 2027-01-01
Repository: Solizardking/Crust
PR: https://github.com/Solizardking/Crust/pull/1435
Tested head: ad77585fcd0a1a74a76f8bd5ba6909efcdca551d
Execution: Docker Desktop, Linux x86-64, crust-validation-runtime:2027-01-01 (Ubuntu 24.04.5)

## Official pinned build result

The unmodified package command `./build.sh` was run against the tested head in a clean temporary copy of the initial Ubuntu 24.04.5 validation image. It exited with code 1 at the first toolchain gate. In that image only Node 22.16.0 matched its pin; the other eight did not. This result describes that Ubuntu image, not the best candidate found later.

- Python 3.12.3 (lock: 3.13.5)
- Ubuntu Clang 17.0.6 and LLD 17.0.6 (lock: 17.0.0)
- LLVM objdump 17.0.6
- GNU objdump, nm and readelf 2.42 (lock: 2.44)
- Bash 5.2.21 (lock: 5.2.37)

### Best exact-toolchain candidate found: Debian 13 (Trixie)

A separate Debian 13 container was prepared using the official Debian base image. The Python 3.13.5 minimal executable was extracted from the archived Debian package `3.13.5-2+deb13u4` (the current `u5` build has a different executable hash). Node 22.16.0 was copied from the existing pinned Node distribution. A fresh run of the submitted `scripts/toolchain_check.py` in this candidate matched **6 of 9** tools exactly by both version prefix and SHA-256:

- Python 3.13.5 - PASS (exact locked SHA-256)
- Node 22.16.0 - PASS (exact locked SHA-256)
- GNU `objdump`, `nm`, and `readelf` 2.44 - PASS (all three exact locked SHA-256 values)
- Bash 5.2.37 - PASS (exact locked SHA-256)

The remaining three required LLVM executables are still unavailable with the locked identity: Debian 13 supplies Clang 19.1.7 rather than the pinned Clang 17.0.0, and the candidate has no `wasm-ld` or `llvm-objdump` executable. Their exact pinned SHA-256 values are not supplied by the repository as installable artifacts or accompanied by a source/build recipe. The official LLVM download index lists 17.0.1 through 17.0.6 but has no LLVM 17.0.0 release entry; Ubuntu's public `clang-17` package is 17.0.6, while Debian Snapshot exposes 17.0.0 release-candidate package versions rather than the final 17.0.0 binaries. The expected Linux x86-64 binary archive names tested were not available. Therefore the submitted exact toolchain gate still cannot pass from the documented package inputs alone. The lock was not weakened and no substitute LLVM version was reported as a match.

**The official pinned-toolchain build is therefore NOT PASSED.** No pin or validation guard in the submitted PR was weakened.

## Diagnostic build on a temporary copy

To validate the submitted source despite the unavailable pinned executables, a separate temporary copy was made inside Docker. Only in that copy, scripts/build_once.sh was changed from a blocking toolchain check to a non-blocking check (python3 scripts/toolchain_check.py || true). The original checkout and tracked project files were not changed by this adjustment. The toolchain report still records every mismatch as FAIL.

The remaining build pipeline compiled the submitted x86-64 assembly and the submitted wasm/checked_debit.c with the container's Clang 17.0.6, generated both differential logs, ran two clean rebuilds, created the receipt, ran the package tests, and verified the receipt.

Results on this diagnostic build:

| Check | Result |
|---|---:|
| Focused package tests | PASS - 9/9 |
| Fixed vectors | 20 |
| Deterministic pseudo-random vectors | 8,192 |
| Argument permutations | 6 |
| Native vs interpreter | 49,272 comparisons, 0 mismatches |
| WASM vs interpreter | 49,272 comparisons, 0 mismatches |
| Total differential comparisons | 98,544, 0 mismatches |
| Independent clean builds | PASS - 2 builds, 11 outputs identical |
| Deterministic receipt | PASS - 43 file hashes verified |

This run did compile the submitted C source to WASM; it was not a standalone WAT substitute. The native and WASM outputs were produced with the available, non-pinned Clang/LLD versions.

## Outstanding qualification

- The official `./build.sh` remains blocked: the best Debian 13 candidate matches 6/9 pins, but Clang 17.0.0, LLD 17.0.0, and LLVM objdump with the exact locked hashes are still missing. A maintainer-provided binary provenance/container recipe or an explicitly reviewed lock update is required; no lock change was made.
- The maintainer-requested fresh replay by the Crust maintainers is pending.
- ARM64 qualification was not run; this package only claims x86-64 native output.
- GitHub-hosted Actions on the current PR head have failed conclusions, but the GitHub Jobs API reports 10 jobs with zero steps executed and no downloadable logs. The failure is therefore not evidence that the package tests themselves ran and failed. The exact runner/account/repository cause is not established from the available API evidence.

These results distinguish the successful diagnostic build from the failed official pinned-toolchain gate. They are not a formal proof, ARM64 qualification, hosted-CI success, or maintainer sign-off.
