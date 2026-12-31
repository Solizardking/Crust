# Solana proof directory

An entry point for researchers, builders and auditors to discover the actual
scope of Crust's Solana verification. This directory is an index, not a new
proof system or a claim of protocol security. Do not move existing proof
sources or receipts merely to populate this directory.

## Start here

- [Canonical evidence catalog](../../evidence/catalog/README.md): immutable
  record IDs, exact source pins, named checks and evidence levels.
- [Z3 proof guide](../../docs/z3-proof-guide.md): supported program checks.
- [Evidence sets](../../docs/evidence-set.md): separate model and program claims.
- [Documentation index](../../docs/INDEX.md): all supported workflows.
- [Proposed program library](https://github.com/Solizardking/Crust/pull/1043): program discovery; a
  catalog entry or interface-only adapter is not evidence of a full port.

## Selected proof and replay references

| Subject | Evidence reference | What the reference establishes | Boundary |
|---|---|---|---|
| Typed instruction-local byte arrays | [Crust #1036](https://github.com/Solizardking/Crust/pull/1036) | Experimental scoped correspondence and exact-byte checks on the submitted instruction | Not all types, programs or a general lowering theorem |
| Resource and ownership models | [Crust #1035](https://github.com/Solizardking/Crust/pull/1035) | Abstract invariants and scoped native research | Not Rust-equivalent borrowing or complete memory safety |
| Journal runner | [Crust #1045](https://github.com/Solizardking/Crust/pull/1045) | Offline cross-platform replay and restart receipts | Runtime sampling, not consensus or validator correctness |
| Lean Solana client | [Lean Solana Client #45](https://github.com/Solizardking/lean-solana-client/pull/45) | Kernel-checked bounded host-model correspondence update | Draft; no complete native executable refinement or cluster client |
| Agave reference comparison | [Crust #1043](https://github.com/Solizardking/Crust/pull/1043) | Owner-recorded local reference runtime results | Draft; no independent network validator or public deployment |
| Crust-SVM evidence review | [Crust-SVM #26](https://github.com/Solizardking/crust-svm/pull/26) | Contributor-recorded checks of pinned research revisions | Open review; not independently reproduced by this directory |

The links above are navigation references only. The canonical catalog remains
the authority for evidence levels and exact checked revisions. Open or draft
PRs must never be displayed as accepted evidence simply because they appear
here.

## Proof Passport

The existing [portable Proof Passport exporter](../../verify/proof_passport.py)
([#881](https://github.com/Solizardking/Crust/pull/881)) accepts a source file,
its ELF and a recorded `crust/program-proof/v1` receipt. It checks their
byte identities and exports a portable `crust/proof-passport/draft-1` metadata
record. From the repository root, with already-reviewed local artifacts:

```sh
python3 -m verify.proof_passport SOURCE.crust PROGRAM.so RECEIPT.json > passport.json
python3 -m unittest tests.test_proof_passport
```

Replace the uppercase names with the local files for a single recorded program.
This exporter is offline: it does not replay proofs, attest authorship or
authenticate a deployment. Preserve its explicit `independent_replay: not_run`
and `proof_verified_by_passport: false` fields. Recorded statuses are not new
verdicts.

When a passport is associated with an existing catalog record, retain the
catalog ID, exact repository revision, original receipt path and digest, and
the separately recorded checks. Associate it only when the receipt SHA-256
matches that record's pinned receipt. The catalog, not a self-authored
passport, determines the evidence level. Lean-only proofs and other receipt
formats remain linked as evidence; do not manufacture program-proof passports
for them. Any future dashboard or Studio passport viewer should be read-only,
display these limitations prominently, and treat unsupported or unmatched
passports as unassociated metadata.

## Record checklist

Each future Solana proof record should identify:

- Domain and claim (what the statement actually guarantees).
- Exact source, model, compiler and checker revisions.
- Which statements were kernel-checked or solver-checked, with assumptions.
- Exact artifact digest when a claim applies to specific emitted bytes.
- Ordinary local runtime comparison receipt, when available; distinguish sampled
  testing from mathematical proof.
- Who checked the result, which steps they repeated, and limitations.
- Whether the code is offline, a local reference simulation, a test-cluster
  experiment or a separately verified deployment. Never infer deployment
  from compilation, a model proof, or an unsigned simulation.

Add records through the existing [catalog workflow](../../evidence/catalog/README.md).
Avoid duplicate IDs and manually invented totals. A future searchable Solana
view should filter this same catalog by scope and evidence kind rather than
maintaining a second data source. The existing verification dashboard
([#1039](https://github.com/Solizardking/Crust/pull/1039)) is the proposed
presentation layer; it is not deployed or a prerequisite for these links.

## Release boundary

No funds, signatures, public-cluster changes or deployment are part of this
directory. Do not label a program production-ready based on the index alone.
