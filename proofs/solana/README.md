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

## Draft client replay evidence

[CV-08 method](https://github.com/Solizardking/Crust/blob/e98cce18c4c0398e9d40317c4e5dd352207fe1c2/research/cv08/README.md)
and [Linux receipt](https://github.com/Solizardking/Crust/blob/e98cce18c4c0398e9d40317c4e5dd352207fe1c2/research/cv08/reference.json)
from #1043 cover 100,000 synthetic AMM transactions, 16 pools, 1,000
Lean adapter block comparisons and SQLite process recovery. Stock Agave
samples are separate. The receipt is outside the program-proof format
accepted by the Proof Passport exporter. Do not assign a proof or deployment
status from this replay.

Receipt SHA-256
`d45d43998a26cda3f4e9789f091e77fa394712380bef461f7c68aa1dbaff02ae`

## Release boundary

No funds, signatures, public-cluster changes or deployment are part of this
directory. Do not label a program production-ready based on the index alone.
