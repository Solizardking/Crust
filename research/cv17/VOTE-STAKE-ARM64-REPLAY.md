# CV-17 vote/stake decoder: owner ARM64 replay, 2026-12-31 UTC

This is a transcription of the project owner's Mac terminal output, not a new run by the documentation author. The owner independently checked out the exact head of [PR #1330](https://github.com/Solizardking/Crust/pull/1330).

- Tested commit: `9825e5d1e558f046cb562814addd38cc1eee99cf`
- Tested tree: `17c7cd66851a54fbd7074b95d51e8e45f1f1f434`
- Platform: owner Mac/ARM64 (reported; prior terminal architecture output confirms arm64).
- Agave 4.5.2; vote interface 7.4.0; stake interface 5.1.1.
- Rust toolchain requested explicitly: `cargo +1.99.1 build --locked --release --bin vote_state_reference`. The final incremental build completed in 1.88 s. This is not a clean-build performance benchmark.
- ARM64 reference executable SHA-256: `5aadbd95f48f90694953b9b5f747e210acdf68f99d6c49f479497950bf292edb`.

## Generated corpus

| Seed | Cases | Same decoded fields | Both refuse | Crust stricter | Unexpected differences |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 6046 | 4974 | 746 | 326 | 0 |
| 2 | 6046 | 5003 | 719 | 324 | 0 |
| 3 | 6046 | 4989 | 721 | 336 | 0 |
| Total | 18138 | 14966 | 2186 | 986 | 0 |

All three `failures` arrays were empty and the corpus digests matched those independently regenerated on x86-64. A stricter Crust refusal is a documented behavioral difference, not full acceptance parity; 986 such cases remain.

| Seed | Input corpus SHA-256 | Owner output file SHA-256 |
| --- | --- | --- |
| 1 | `6a1d16e43dfa99af4f608f0d096c6c47c061854fd1a135dd51660394f5c688b2` | `1834e5199785cd64953108259be40a40d4654c606ec4cca5710ab31ef54ac318` |
| 2 | `60111937ecf652a7535647e2a4ad9b0711e5d41dc937e77c8c52d38274cddbe1` | `5e2a35a5386a2cdfac8ef908a340c6373c9c5e32207da8099358430b9d2b7f63` |
| 3 | `bb52afdde36b9b52b7d007f2e0210b8babadfdc2ca031154e3e7150129faac33` | `ee91e66c9c8926bb8368a0a6a4aeab462722b5836d979c24b42eb2073811f13d` |

The output-file hashes above are reported from the owner's `shasum -a 256`; the original JSON files themselves are not included here and these output-file hashes have not been independently rehashed by the documentation author.

## Captured-account reference

Four observations (two accounts at before/after snapshots) matched, with empty difference lists:

| Phase | Account kind | Fields matched |
| --- | --- | ---: |
| before | vote | 15 |
| before | stake | 14 |
| after | vote | 15 |
| after | stake | 14 |

Total: 4/4 observations, 58 field comparisons. The binary digest in the captured-account receipt matches the owner's executable hash.

## Reproduce

Use a fresh worktree at the tested commit, a supported Python environment with the pinned CV-17 dependencies, and the exact Rust toolchain. From the repo root:

```sh
(cd research/cv17/agave && cargo +1.99.1 build --locked --release --bin vote_state_reference)
ref="$PWD/research/cv17/agave/target/release/vote_state_reference"
for seed in 1 2 3; do
  PYTHONPATH=.:sdk/python python -B -m research.cv17.vote_stake_cases \
    --reference "$ref" --count 3000 --seed "$seed" > "vote-stake-seed-$seed.json" || exit 1
done
PYTHONPATH=.:sdk/python python -B -m research.cv17.vote_stake_reference --reference "$ref"
shasum -a 256 "$ref" vote-stake-seed-*.json
```

Compare corpus digests, categorized outcomes, and empty failure lists; different toolchain/architecture binaries need not hash identically. The original x86-64 receipt remains unchanged.

## Qualification boundary

Read-only decoder comparison only. Generated cases are synthetic, not live accounts. The four captured observations are historical local fixtures. `effective_stake_computed=false`, `stake_set_authenticated=false`, `voting=false`. No full-bank hash, consensus, voting authorization, public-cluster readiness, deployment, or funds. Hosted CI and genuine owner DCO remain separate gates. Next: reconcile the stricter decoder outcomes with upstream semantics and independently qualify stake activation and vote execution before voting.

AI disclosure: this documentary transcription was prepared with AI assistance from the owner's supplied terminal transcript. It does not claim the author personally executed the ARM64 run.
