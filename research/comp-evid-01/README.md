# COMP-EVID-01 — Independent compiler-pin and receipt provenance review

- **Assignment:** [COMP-EVID-01 / Issue #1118](https://github.com/Solizardking/Crust/issues/1118), activated 2026-12-30 in [this comment](https://github.com/Solizardking/Crust/issues/1118#issuecomment-8226588286) (ledger PR #1235).
- **Reviewed:** 2026-12-30 (UTC) by @truckmanacompany-stack.
- **Reviewed head:** `27bd773fd7e5c0a59acfe9a7e8160765686114cd` (PR #1100 draft head); tree `bdf6169e0b9ece9a44beeff5a0d02252ad3cfe23`.
- **Disposition:** documentary provenance review complete. Nothing in the checked provenance claims was found mismatched; several claims remain author-reported because the artifacts they name are not in the repository.

## Scope and result

Documentation-only, offline review of the compiler/verifier revision provenance of the published
CV-15/CV-16 ordinary reference receipts: toolchain and crate pins, cited commit objects, source and
artifact digests, and a claim-by-claim classification. It does not assess instruction coverage
(CV-EVID-03), checkpoint/recovery (CV-EVID-02), cross-platform reproducibility (CV-EVID-04), runtime
correctness, consensus, voting or deployment readiness.

| Question | Result |
| --- | --- |
| Do the cited commit objects exist and belong to the reviewed stack? | **Yes** — all 31 distinct 40-hex references are commits and ancestors of `27bd773` |
| Do the verifier and Agave crate pins agree with the receipts and each other? | **Yes** — crates.io-only lockfiles, checksums on every registry package, direct pins match the locks, both locks pin `solana-sbpf 0.27.0` with the same checksum |
| Do the CV-14 M4 receipt `source_sha256` values match the pinned files? | **Yes** — 15/15 recomputed from the pinned blobs |
| Does the CV-16 verifier input set match its receipt? | **Yes** — 163,718 programs and `cases_sha256` `a70748fcd923…` reproduced from the pinned generator |
| Is `frozen-baseline.json` unchanged across the three PR heads? | **Yes** — identical blob `a489f86e622a…` at `f5a06ba`, `c8373e6` and `27bd773` |
| Can the four reference-executable digests be recomputed from repository contents? | **No** — no binary is committed; all four are author-reported |
| Is the Rust toolchain (`1.99.1`) machine-pinned in the tree? | **No** — documented in build commands and receipt fields only |
| Any mismatch or contradiction found? | **None** among the checked claims; ambiguities are listed in [DISCREPANCIES.md](DISCREPANCIES.md) |

## Pinned inputs

The reviewed stack is three open draft PRs on the same repository, stacked in order:

| PR | Base ref @ commit | Head commit | Role |
| --- | --- | --- | --- |
| [#1095](https://github.com/Solizardking/Crust/pull/1095) | `claude/validator-integration` @ `8bc5564` | `f5a06ba4368aa49a00d510089b070dbb221f71d5` | CV-15 bounded cross-platform baseline |
| [#1098](https://github.com/Solizardking/Crust/pull/1098) | `research/cv15-local-signature-canary-dec28` @ `f5a06ba` | `c8373e641a1f8db829e27362876f65a717ab92da` | CV-16 shift parity on both platforms |
| [#1100](https://github.com/Solizardking/Crust/pull/1100) | `research/cv16-runtime-coverage-dec28` @ `c8373e6` | `27bd773fd7e5c0a59acfe9a7e8160765686114cd` | CV-16 ordinary reference receipts (reviewed head) |

`MANIFEST.json` pins every blob under `research/cv14/`, `research/cv15/` and `research/cv16/` at the
reviewed head — 99 files, 548,875 bytes — by path, Git blob SHA-1, byte length and SHA-256.
Selected blobs:

| File | Git blob SHA-1 | SHA-256 |
| --- | --- | --- |
| `research/cv15/frozen-baseline.json` | `a489f86e622a66705f0b7cc469f40745e8a4e221` | `f7254ee69aea0d8d…` |
| `research/cv16/receipt.json` | `a052719509f4c1b992d6f071a1c36adad653d7a8` | `47f87b76a8282cb4…` |
| `research/cv14/m4/receipt.json` | `32e4b707542b3cc263daf881fc1cfb85791a4861` | `7eb0ab972e05f7f4…` |
| `research/cv16/verifier/Cargo.toml` | `8955c133d4d4263985df4d684b9e81f60590a861` | `3085fc88a0095417…` |
| `research/cv16/verifier/Cargo.lock` | `7007c908767c0268f48d66d575e695ef6d431f2d` | `2784d2fa4380c8d7…` |
| `research/cv14/m4/agave/Cargo.toml` | `156d9fb9a619f167e8e649f5b2696d5037be42e7` | `36d159bec76f17a5…` |
| `research/cv14/m4/agave/Cargo.lock` | `7da37f40781d022f86568684e0e2d677e9930e69` | `67e23f005d9a1bdf…` |
| `research/cv16/instructions.py` | `7fa074f1ffd08c28fbb8bd0655e333000c36d942` | `c6b75de716e8b063…` |
| `research/cv16/verifier_reference.py` | `9df9fdfea5b3b4c0b85d145aab9f12e891847893` | `1fd4da828b561db9…` |

## Claims and classification

**Independently supported** = recomputed or resolved from the pinned objects by this review.
**Author-reported** = claimed in the pinned receipts/documents but requires artifacts, builds or
network access not present in the repository to confirm. **Not established** = not covered here.

| # | Claim (as published) | Where | What this review did | Classification |
| --- | --- | --- | --- | --- |
| 1 | Verifier reference is `solana-sbpf 0.27.0 RequisiteVerifier, SBPF v3` | `cv16/receipt.json` verifier/inventory | `verifier/Cargo.toml` pins `solana-sbpf = "=0.27.0"`; `verifier/Cargo.lock` resolves 0.27.0 (checksum `71ee1e7f…`); `verifier/src/main.rs` imports `RequisiteVerifier`/`SBPFVersion::V3` | **Independently supported** |
| 2 | Ordinary reference is `Agave 4.5.2` | `cv16/receipt.json`, `cv15/frozen-baseline.json` | `agave/Cargo.toml` pins 16 direct dependencies exactly, including `solana-runtime`, `solana-svm`, `solana-program-binaries`, `solana-leader-schedule`, `solana-svm-timings` `=4.5.2`; `Cargo.lock` resolves each at that version; 598 packages, registry-only, checksums present | **Independently supported** (at pin level; crate checksums are not cross-checked against crates.io) |
| 3 | Both reference builds share the same `solana-sbpf` release | both `Cargo.lock` files | Both resolve `solana-sbpf 0.27.0` with identical checksum `71ee1e7f90f6283e90389d0a39e87d86780eba5d95e99d76983a3c0d16a95332` | **Independently supported** |
| 4 | CV-14 M4 receipt `source_sha256` covers its 15 sources (incl. `agave/src/main.rs`, `Cargo.toml`, `Cargo.lock`) | `cv14/m4/receipt.json` | Recomputed SHA-256 of each corresponding blob at `27bd773` (6 same-directory files and 9 `../m1…m3` relatives); all 15 match | **Independently supported** |
| 5 | Verifier input set: `programs: 163718`, `cases_sha256: a70748fc…` | `cv16/receipt.json` verifier | Re-ran the pinned generator logic from `verifier_reference.py`/`instructions.py` in Python only (no verifier binary); count and SHA-256 match | **Independently supported** |
| 6 | CV-15 baseline is frozen for CV-16 (`Keep it unchanged`) | `cv16/README.md` | `frozen-baseline.json` is the same blob (`a489f86e…`) at `f5a06ba`, `c8373e6` and `27bd773` | **Independently supported** |
| 7 | The named commits are real and in the stack | all pinned docs | All 31 distinct 40-hex references resolve to commits and are ancestors of `27bd773` (incl. `8bc5564` stack base, `#1095`/`#1098` heads, frozen-baseline fixture commits, EVIDENCE commits) | **Independently supported** |
| 8 | Reference executable digests: `25ef3e36…` (m4 agave), `94695099…` (verifier), `171e29b4…` (CV-15 macOS), `a41fd06d…` (CV-15 Linux ARM64) | `cv16/receipt.json`, `cv15/frozen-baseline.json`, `cv15/STATE-SCOPE.md`, `cv16/EVIDENCE.md` | Format checked; `171e29b4…` and `a41fd06d…` each appear in two pinned documents; no committed blob has any of these digests; recomputation needs the locally built binaries | **Author-reported** |
| 9 | Toolchain is Rust `1.99.1` | `cv16/receipt.json`, `cv15/frozen-baseline.json`, `cv14/m4/README.md`, `cv16/README.md` | All four agree; README build commands use `cargo +1.99.1 … --locked`; no `rust-toolchain.toml` or `rust-version` exists at the reviewed head; lockfile format `version = 4` is compatible with Cargo ≥ 1.83 | **Author-reported** (documented, not machine-pinned) |
| 10 | Builds are `--locked` against committed lockfiles | both READMEs, `verifier_reference.py` docstring | Commands and docstrings name `--locked`; the lockfiles above were inspected | **Documented; build not run** |
| 11 | Result digests and counts from execution (`ordinary.result_sha256 6b2c0313…`, verifier accepted/refused 16463/147255, inventory counts, fixture counts) | `cv16/receipt.json` | Not recomputed: requires running the reference verifier/Agave fixtures, which is outside this documentary scope (the receipt itself says `author, not independently reviewed`) | **Not assessed** |

## Reproduce offline

Requires Git and the Git objects of the reviewed stack (their history, not a shallow clone).

```sh
git fetch origin pull/1100/head:refs/heads/comp-evid-01-pin
cd research/comp-evid-01 && sha256sum -c SHA256SUMS && cd ../..
python3 -I -B research/comp-evid-01/check.py
```

`sha256sum -c` and `check.py` both exit non-zero on a missing or mismatched file. `check.py` reads
the pinned Git blobs with `git cat-file` (read-only; no network request of its own), parses the JSON
and Cargo files, and recomputes SHA-256 and the verifier input-set hash in Python. It does not
build or run Cargo, the solana-sbpf verifier, Agave or any research fixture.

Expected output (observed 2026-12-30):

```text
evidence checksums: 5/5 matched
manifest: 99/99 blobs match reviewed tree bdf6169e0b9e (548875 bytes)
commit references: 31/31 resolve to commits and are ancestors of 27bd773fd7e5
frozen baseline: identical blob a489f86e622a at f5a06ba, c8373e6, 27bd773
cv14/m4 receipt source_sha256: 15/15 match the pinned files
cargo pins: verifier lock 31 packages, agave lock 598 packages, registry-only with checksums; direct pins match; solana-sbpf 0.27.0 checksum 71ee1e7f90f6 in both locks; solana-runtime/solana-svm 4.5.2 in agave lock
receipt vs pins: solana-sbpf 0.27.0 / Agave 4.5.2 / Rust 1.99.1 consistent; no rust toolchain file at the reviewed head (author-reported)
reference executables: 4 digests are author-reported; no committed blob matches any of them
verifier input set: 163718 programs, cases_sha256 a70748fcd923 reproduced
ALL COMP-EVID-01 CHECKS OK
```

## Ambiguities and limitations

Recorded in [DISCREPANCIES.md](DISCREPANCIES.md): no discrepancy found; seven documentation
ambiguities (crate-directory keys for executable digests, `frozen starting point` vs `stack_base`
naming, unpinned Rust toolchain, lock checksums not cross-checked online, no source hash binding the
CV-15 replacement `agave_bank_inputs.rs` to its digests, executable digests cited only in their own
receipt, `atomic_publication.macos: pending`), plus the scope limits above.

## AI disclosure and sign-off

Drafted by the Koro agent (AI) under @truckmanacompany-stack, using only the pinned public
repository contents; the contributor reviewed the claims and signs the DCO commit. Offline,
documentation-only; no runtime/network execution, mutation, deployment, signing, funds or upstream
endorsement. No maintainer review is claimed by this directory; the maintainers' review is separate.
