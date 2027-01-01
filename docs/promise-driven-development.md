# Crust Promise-Driven Development roadmap

Inspired by the human audit surface in [Percolator's audit guide](https://github.com/aeyakovenko/percolator-lean/blob/main/AUDIT.md), [lean-svm DSL research](https://github.com/aeyakovenko/lean-svm/issues/128), and our [Percolator × Crust pilot](https://github.com/Solizardking/percolator-crust/pull/43). Independent research; no upstream endorsement.

Crust already combines implementation and properties with `require`, `ensure`, `always`, `once` and a scoped compiled-byte receipt. Extend that workflow rather than inventing incompatible syntax. The reviewer should understand implementation plus public promises, while retaining machine-checkable proofs separately.

| Area | Human-readable promise | Evidence required |
|---|---|---|
| Compiler and code generation | Same mathematical meaning across supported target and optimization modes | Differential positive fixtures; pinned source/artifact/semantic receipts; no blanket compiler verification |
| IDL and SDK (#898/#899) | Generated clients encode supported types consistently and preserve account order | Golden vectors, independent ABI/SDK comparison; explicit unsupported types |
| DeFi educational examples | Bounded arithmetic and stated accounting invariants | Fictional pure arithmetic and local benign fixtures; scope-specific proof receipts |
| Crust Anything | Supported subset preserves reference function behavior | Per-function source pins, coverage denominators, independent positive fixtures |
| Validator/client research | Supported message formats decode consistently; replay output is reproducible | Local synthetic data, independent compatibility results, separate actual protocol conformance |
| Studio and Prover | Show only what the verifier checked; display incomplete results as such | Receipt identity and reproducibility; user-facing review of assumptions and models |
| Crustium and inference | Deterministic outputs on agreed synthetic fixtures, resource budgets measured separately | Offline tests, exact build provenance, clear supported browser/model subset |
| CQ / native compiler race | Equal outputs on supported corpus, performance separately measured | Pinned comparable corpus and tools, exact results including losses |

## Proposed delivery

- PDD-01: promise inventory and schema, version pins, exact statement and implementation digests; plain-English promise cards.
- PDD-02: native compiler and SDK positive-case examples with stable receipt links.
- PDD-03: review surface report (Impl LOC, Audit LOC, Proof LOC separately), named assumptions and checker trust inventory.
- PDD-04: Studio study mode showing implementation, promise, evidence, and explicit unknown status. No wallet required.
- PDD-05: Percolator × Crust reference adapter pilot, beginning with a fictional counter; keep DSL build and proof gates separate.

## Safety and scope

Proofs are retained and remain independently replayable. Reducing human audit surface does not authorize skipping the specification, assumptions, artifact correspondence or checker audit. Unchecked means unchecked. Never present a model proof as a deployed artifact guarantee. Use only local fictional examples and read-only documentation for protocol mappings. No live deployment, money movement, exploit reproduction, or new bounty commitments. 
