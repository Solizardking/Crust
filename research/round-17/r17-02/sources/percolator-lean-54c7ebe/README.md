# Percolator — Cross-margin perpetuals on Solana

**Research software. No independent production audit is claimed.** Provided under the
[Apache License 2.0](LICENSE), “AS IS”, without warranty.

A cross-margin perpetuals engine written in Lean 4 and compiled to sBPF v3 with
[`lean-svm`](https://github.com/aeyakovenko/lean-svm) (pinned at `e7a6bbd86d6be449ee9e404d8f8128a804ef06ad`).

**To audit the program and its promises, read [AUDIT.md](AUDIT.md).**

---

## Certification & TCB Boundary

`scripts/build-and-test.sh` compiles 11 programs with `lean-svm build --certify`, which makes the pinned compiler run
its validators on what it emits: the 9 programs below, the test program `TestMatcher` and `noop.so`.
[`TypedCertifiedIndex`](Percolator/Verify/TypedCertifiedIndex.lean) pins the byte size and SHA-256 digest of the 9:
`Core`, `InsuranceModule`, `RewardModule`, `GovernanceModule`, `IncentivesModule`, `OracleAdapter`, `EwmaOracle`,
`PropAmm`, `LimitBook`.

- **What the theorems say:** each program has a file `Percolator/Verify/TypedCertified*.lean`. There, with a
  `CheckedArtifact` of the pinned size and digest and the runtime obligations of the input, what the Lean program does
  is what the machine code does in the model. A `CheckedArtifact` says that the compiler's validators accepted an ELF;
  it does not by itself say which Lean program the ELF came from (`SourceCorrespondenceOn`).
- **What stays conditional:** no `CheckedArtifact` of a Percolator program is constructed in Lean. The artifact, the
  replay certificate and the obligations are premises of every such theorem.
- **Outside the model:** Agave's loader, interpreter and JIT, that the deployed bytes are these ELFs, that upgrade
  authorities are removed, and what the issuer of a collateral mint may do.

---

## Quickstart

Uses the Lean toolchain in [`lean-toolchain`](lean-toolchain) and Rust/Cargo in [`svm-runner`](svm-runner). Run from
the repository root:

```bash
# Build all Lean programs & proofs and run the hygiene / axiom audit
lake build --wfail Percolator Percolator.Verify.TypedHygieneCheck

# Fresh independent kernel check of Percolator.Core.Proofs.Program via leanchecker
./scripts/check-kernel.sh

# Check module reachability, certified ELF pins, and doc anchors
python3 -B scripts/check_orphans.py
python3 -B scripts/check_certified_artifacts.py --no-build-dir
python3 -B scripts/check_docs.py

# Compile and --certify the 11 programs, then run the stories on LiteSVM
./scripts/build-and-test.sh

# Verify built ELF digests against TypedCertifiedIndex pins
python3 -B scripts/check_certified_artifacts.py --check-build-dir build
```

