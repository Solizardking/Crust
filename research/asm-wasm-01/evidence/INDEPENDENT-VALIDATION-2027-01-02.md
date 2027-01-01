# Independent validation record - ASM-WASM-01

Date: 2027-01-02
Repository: Solizardking/Crust
Pull request: https://github.com/Solizardking/Crust/pull/1435
Tested base commit: 468f49aa69274be0fed56e4774276e7ad14692fc
Environment: Debian GNU/Linux 13 (Trixie), Linux x86-64, Docker Desktop
Scope: official package build with the revised exact toolchain lock, run against this checkout plus the complete local PR working-tree changes; local validation only, not maintainer approval.

## Toolchain mismatch resolution

The previous lock requested LLVM 17.0.0 executable hashes that could not be obtained from the available final-release packages. The lock has been revised to Debian Trixie's LLVM 17.0.6 package set, all from the same versioned Debian build 1:17.0.6-22+b2. This set includes the WebAssembly 32-bit and 64-bit targets, confirmed by clang --print-targets. The original lock was not bypassed during this successful build: scripts/toolchain_check.py passed all nine tools before compilation.

| Tool | Version / package | SHA-256 |
|---|---|---|
| Python | 3.13.5 (python3.13-minimal package 3.13.5-2+deb13u4) | 17b78e0a93175e86f9ac03141924fd7a7f0c0c52e66b34bfa0de20ffef989df1 |
| Clang | Debian clang 17.0.6 (1:17.0.6-22+b2) | cbc21c059b30b7396e6f30929b3b201557d8604c1da2f69899148ac3b2251dc7 |
| wasm-ld | Debian LLD 17.0.6 (1:17.0.6-22+b2) | 1ee7b6efe506f0f97d9ebf76b978945f18cf2e76f58d825584eea4339848ac62 |
| Node | v22.16.0 | 8142d37c6f2f372ef040419e7a111a6baf17df89f8078d02447d6c639ae20c1d |
| llvm-objdump | Debian LLVM 17.0.6 (1:17.0.6-22+b2) | e1151e61df18b7dbff5b65ac3931c25c45ac6b02432e9c5b9615c60533d3a2ec |
| GNU objdump | Binutils 2.44 | 96afb8521834982d0e711b5d6e9785252bf82129fb0106b93a6bd54d83fae11f |
| GNU nm | Binutils 2.44 | ddb55c0685721bf494aa2d090056b8b32a40614ad4464b305896f527d882c3c1 |
| GNU readelf | Binutils 2.44 | 4a387d80a70e6e97ef940a666fab59d5c38e7cf19ff907192fa983cb8505a7de |
| Bash | 5.2.37 | 223fe8564b60636bc738b6178d3ba9a50ef7d791266b0efae6363bb716e4c47f |

The updated scripts/toolchain-lock.json SHA-256 is c4cc660026a206cfb9d9367ab545084899515fa1243d7d63be4e44bc815e3cef.

## Official build result

Command: cd research/asm-wasm-01 && ./build.sh
Result: PASS - exit code 0; BUILD COMPLETE.
The toolchain gate was executed normally and matched 9/9 tools by both version prefix and executable SHA-256. No bypass or non-blocking checker was used.

### Differential test results

- 8,212 vectors: 20 fixed boundary vectors and 8,192 deterministic pseudo-random u64 vectors.
- All six argument permutations: bae, bea, abe, aeb, eba, eab.
- Native x86-64 vs pinned Crust interpreter: 49,272 comparisons; 0 mismatches.
- Compiled WebAssembly vs pinned Crust interpreter: 49,272 comparisons; 0 mismatches.
- Total: 98,544 comparisons; 0 mismatches.

### Artifact inspection and integrity

- WebAssembly: zero imports; exports memory and the six expected checked-debit functions.
- Native: ELF64 x86-64; six expected dynamic function exports; no undefined dynamic symbols; unsigned-underflow guard visible in disassembly (jb).
- Package suite: 9/9 passed, 0 failures, 0 errors, 0 skips.
- Reproducibility: two independent clean builds; all 11 compared outputs identical.
- Deterministic receipt: 45 deliverable-file SHA-256 entries verified.
- The raw native and WASM JSONL logs are included under `results/` (49,272 records each). Both files have SHA-256 `2cbd0c1149a51a6dcb376c76615560599b6cd44f6d6b2c4c5c802cb2d6f7de51`; their identical content reflects zero differential mismatches. The deterministic receipt is also included as `results/deterministic-receipt.json`.

## Remaining qualifications

- Native support remains x86-64 only. ARM64 was not tested; the maintainer identified ARM64 qualification as a separate track.
- This is finite differential testing, not a formal proof for every possible u64 triple, a Lean correspondence proof, or a general Crust compiler backend.
- The maintainer's requested fresh replay of the 98,544 comparisons is still pending.
- GitHub-hosted Actions are separate from this local build and are not claimed as passed. The latest checks previously observed on this PR head were not green.
- This record is submitted as local validation evidence. Submission does not claim a maintainer replay, review, or approval.

The toolchain-lock revision from 17.0.0 to Debian LLVM 17.0.6 is a proposed compatibility update; maintainer acceptance of that pin revision remains pending.
