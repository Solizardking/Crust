# Crust: offline receipt conformance and prover intake

This lane is additive. It adds `conformance/` (fixtures, an offline
receipt verifier, and a prover intake contract) and this document. It
does not edit the parser, `core.py`, `adapters.py`, the existing Lean
model files, or any existing test. Nothing here calls a network, a
wallet, or a model; nothing grants access, signs, or settles anything.

Three record types are kept strictly separate throughout:

| Record | Schema | What it is |
| --- | --- | --- |
| Fixture execution receipt | `crust/verification-receipt/v1` | The deterministic output of the local fixture transition (`core.evaluate`) over synthetic inputs. |
| Kernel-check evidence | `crust/kernel-check-evidence/v1` | A record that a named checker at a named version exited with a named code over an exact artifact digest. |
| Chain anchor | `crust/chain-anchor/v1` | A record that a digest was anchored on a chain. **No anchor is produced in this lane**; receipts carry `"chain_anchor": "none"`. |

A fixture receipt is not a kernel proof, a kernel-check record is not a
chain anchor, and a digest alone is never proof of anything.

## Fixtures

Fixtures live in `conformance/fixtures/`, one JSON file per case, and
are generated from the current typed IR (`core.Policy/Quote/Evidence/
State`) over explicitly synthetic identifiers (`synthetic:...`) by:

    python3 -m conformance.generate_fixtures

Regeneration is deterministic: running it twice with unchanged core
semantics produces byte-identical files, and the test suite asserts the
committed files match regeneration. Each case stores the original typed
inputs (schema `crust/conformance-inputs/v1`) and the **entire**
expected receipt, not just a digest.

| Case | Target | Expected |
| --- | --- | --- |
| `edge-positive` | solana.edgenet | `accepted` |
| `edge-replay` | solana.edgenet | `already_consumed` (state already consumed the receipt) |
| `bitcoin-positive` | bitcoin.fixture | `interface_only` |
| `ethereum-positive` | ethereum.fixture | `interface_only` |
| `zcash-positive` | zcash.fixture | `interface_only` |
| `edge-wrong-target` | solana.edgenet | `invalid_evidence` |
| `edge-wrong-asset` | solana.edgenet | `invalid_evidence` |
| `edge-wrong-amount` | solana.edgenet | `quote_mismatch` |
| `edge-wrong-recipient` | solana.edgenet | `quote_mismatch` |
| `edge-wrong-request` | solana.edgenet | `quote_mismatch` |
| `edge-unrecognized-evidence-kind` | solana.edgenet | `invalid_evidence` |
| `edge-live-mode` | solana.edgenet | fail-closed error, no receipt |
| `bitcoin-wrong-asset` | bitcoin.fixture | `invalid_evidence` |
| `ethereum-wrong-evidence-kind` | ethereum.fixture | `invalid_evidence` |
| `zcash-wrong-target` | zcash.fixture | `invalid_evidence` |

Bitcoin, Ethereum and Zcash remain interface-only: their positive cases
validate fixture shape and stop at `interface_only`. No case implies
consensus verification, settlement, or live-chain behavior for any
target, including EdgeNet.

## Offline receipt verification CLI

    python3 -m conformance.verify_receipt --case conformance/fixtures/edge-positive.json
    python3 -m conformance.verify_receipt --inputs inputs.json --receipt receipt.json
    python3 -m conformance.verify_receipt --case conformance/fixtures/edge-positive.json --receipt receipt.json

The CLI parses the original typed inputs strictly (unknown or missing
fields, wrong JSON types — including a boolean where an amount belongs —
unsorted or duplicated state entries, and unknown targets are all
rejected), reconstructs the expected receipt with the existing
`core.evaluate`, and compares the **entire** receipt field by field.
The receipt's `schema` (`crust/verification-receipt/v1`), `mode`
(`fixture`) and `claim` (`crust-fixture-transition/v1`) are checked
explicitly, and unknown or missing receipt fields are rejected. The
existing core digest format is preserved unchanged; digests are compared
only as fields of the reconstructed receipt, never accepted on their own.

Exit codes:

- `0` — the candidate receipt matches the reconstructed receipt exactly
  (for the `edge-live-mode` case file, `0` means the fail-closed
  rejection happened as expected and no receipt was produced).
- `2` — rejection: receipt mismatch (each differing field is printed as
  `receipt.<field>: expected ..., got ...`), unknown/missing receipt
  fields, wrong schema/mode/claim, or an unsupported/live mode.
- `3` — the inputs or case document itself is malformed or ambiguous.

## Prover intake contract

`conformance/proof_request.py` defines a separate, versioned intake
record, schema `crust/proof-request/v1`, with exactly these fields:

    schema, request_id, theorem, model_module,
    source_sha256, artifact_sha256, checker, checker_version

`source_sha256` is the digest of the exact model source and
`artifact_sha256` the digest of the exact artifact to be checked; both
must be lowercase sha256 hex. The validator rejects unknown fields —
including any `verdict`, `status`, `verified` or `outcome` field. **A
request is not a verdict**, and nothing in this lane marks anything
verified from model text or from a supplied status flag.

Kernel-check evidence (`crust/kernel-check-evidence/v1`) is built
only by `record_kernel_check`, which takes a checker exit code, the
axioms reported by the checker, and the raw checker log bytes. Its
`outcome` is *derived* — `kernel_checked` iff the exit code is 0, else
`kernel_rejected` — and the validator rejects any record whose asserted
outcome is inconsistent with its exit code. Tests exercise this
derivation through the deterministic `StubChecker`; the stub invokes no
subprocess and no model, and its output is test evidence only.

### How a real verdict would be produced (documented, not automated here)

1. Materialize the exact model source whose sha256 equals the request's
   `source_sha256` in an isolated directory, with the repository's
   pinned toolchain (`lean-toolchain`: `leanprover/lean4:v4.36.0`).
2. Run the pinned checker with no network access, e.g.
   `~/.elan/bin/lean Transition.lean`, capturing stdout/stderr and the
   exit code. `#print axioms` output in the log is the source of the
   recorded axiom list.
3. Build the kernel-check evidence from that exit code and log via
   `record_kernel_check`. A nonzero exit code, a digest mismatch, or a
   missing log means `kernel_rejected` or no record at all — never a
   hand-set success flag.
4. Anchoring the resulting digest on a chain would be a separate
   operation producing a `crust/chain-anchor/v1` record under its own
   approval; it is not part of this lane and would not by itself verify
   anything.

Known axiom posture at the time of writing (from the model files' own
`#print axioms` statements, rechecked by running Lean directly):
`Transition.lean` theorems depend on the standard axioms `propext`,
`Classical.choice`, `Quot.sound`; `Receipt.lean` and `Protection.lean`
theorems are axiom-free. No correspondence between the Python fixture
interpreter and the Lean models is claimed.

## Test commands

    python3 -m unittest -v                                            # existing suite, unmodified
    python3 -m unittest discover -s conformance/tests -p "check_*.py" -v
    python3 core.py unlock.crust
    ~/.elan/bin/lean Transition.lean

The conformance suite (34 tests) covers determinism (same case built
twice yields identical bytes and digests; committed fixtures match
regeneration), accept-then-reject-replay on EdgeNet, per-target positive
and negative verdicts, tampered quote/evidence/state/receipt failing
`recheck` and CLI verification, the same receipt failing on another
target, unsupported/live mode failing closed, unknown receipt fields
being rejected, ambiguous inputs being rejected, the proof-request
contract (validation, derived outcomes, record-type separation), and
the aristotle-agent adapter (bundle staging and content hash, the
verdict-law matrix, gated CLI backend).

## Prover intake backend: aristotle-agent

The proof-request contract above has a real backend:
`conformance/aristotle.py` adapts Crust proof requests to
aristotle-agent bundles (SPEC.md / PROMPT.txt / model source /
manifest.json) and converts aristotle-agent run results back into
kernel-check evidence, under the same derived-never-asserted outcome
rule and aristotle-agent's verdict law (only PROVED on a COMPLETE task
counts; OUT_OF_BUDGET mints nothing). Live submission is env-gated and
never happens in tests. Data flow, record mapping, trust boundary, and
the parts that do not fit this lane's additive boundary are documented
in `docs/aristotle-integration.md`.

## Proposed contracts (not implemented; shared interfaces unchanged)

- A future receipt v2 could carry an optional `proof_request_sha256`
  field binding a fixture receipt to a prover intake request. That is a
  change to the shared receipt wire format owned by the language/proof
  lane; it is **not** made here, and v1 receipts remain exactly as
  `core.evaluate` emits them.
- If durable or concurrent consumption state is ever added to the core,
  the conformance inputs' `state.used` rendering (sorted
  `[target, receipt_id]` pairs) is the canonical form these fixtures
  assume; changing it would be a conformance-inputs v2, not a silent
  edit of v1.
