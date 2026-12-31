# PO-PERSIST-01: localnet persistence and restart receipt format

A versioned receipt format and an offline validator for one fixture-only localnet
state transition and a clean-process restart. The format fixes what a receipt may
claim, the validator recomputes every digest from the bytes next to the receipt
instead of trusting the receipt's own fields, and anything the bytes cannot show
is a named `not_run` entry rather than a zero or an omission.

The problem it solves: a reader who opens a receipt after the process that wrote
it is gone needs to answer one question without asking its author, which is what
survived the restart and how can I tell. Under this format the answer is a
verdict that names the field that decided it.

- Format: [`crust/localnet-persistence-receipt/v1`](SPEC.md)
- Validator: [`validate_receipt.py`](validate_receipt.py), standard library only
- Recorded run: [`results.json`](results.json) and [`RESULTS.md`](RESULTS.md)
- Reproduction steps: [VERIFICATION.md](VERIFICATION.md)

## Scope

In scope: a deterministic, versioned receipt format; an offline validator that
recomputes genesis, wrapper identity and pre, post and restarted account digests;
a synthetic fixture set with positive and negative controls; the separation
between a simulated transition and a persistence claim.

Not in scope, and recorded as `not_run` in every receipt: no new runtime
execution, no Agave run, no validator RPC, no live market operation, no devnet or
mainnet transaction, no signing, no deployment, no funds. The fixtures are
synthetic. The owner's private M17 archive is not redistributed here and was not
re-validated by this package.

## Quick start

```sh
python3 validate_receipt.py fixtures/synthetic-clean-restart
python3 validate_receipt.py fixtures/synthetic-torn-restart; echo "exit=$?"
python3 record_evidence.py
python3 render_results.py
python3 check_numbers.py
python3 -m unittest -v test_receipt
```

The first command accepts a persistence receipt and exits 0. The second rejects a
torn restart, names `restart.byte_equality`, and exits 1. `record_evidence.py`
revalidates all 26 fixtures and rewrites `results.json`.

## Files

| File | What it is |
| --- | --- |
| `SPEC.md` | The normative field set, digest rules, class rules and verdict rule. |
| `receipt_core.py` | Schema constants, digest and base58 helpers, the 27 checks, the validator. |
| `validate_receipt.py` | Command line entry point. Exit 0 accept, 1 reject, 2 unreadable. |
| `make_fixtures.py` | Builds the fixture bytes and the receipts; no digest is typed by hand. |
| `record_evidence.py` | Validates every fixture, compares to `fixtures/expected.json`, writes `results.json`. |
| `render_results.py` | Renders `RESULTS.md` from `results.json`. |
| `render_verification.py` | Renders `VERIFICATION.md` and its checksum table. |
| `check_numbers.py` | Fails if a figure in the prose drifts from `results.json`. |
| `test_receipt.py` | 37 unit tests: fixture verdicts, tamper and omission controls, path independence, determinism, CLI. |
| `fixtures/` | 26 self-contained fixture directories, each with its bytes, its receipt and a recorded expectation. |
| `results.json` | The recorded run, machine readable. |
| `RESULTS.md` | The same run, readable, generated from `results.json`. |

## What the validator checks

27 checks per receipt, in a fixed order, each with its own id:

- Receipt shape: `receipt.parse`, `receipt.schema_version`,
  `receipt.required_fields`, `receipt.unknown_fields`, `receipt.field_types`.
- Fixture scope: `fixture.cluster_localnet`, `fixture.synthetic_disclosed`.
- Paths: `paths.relative_only`, `paths.within_fixture_root`.
- Genesis and wrapper identity: `genesis.file_digest`, `genesis.base58_hash`,
  `wrapper.elf_digest`, `wrapper.embedded_segment`, `wrapper.embedded_unique`.
- The transition: `transition.pre_digest`, `transition.post_digest`,
  `transition.state_changed`, `transition.commitment_for_class`.
- The restart: `restart.class_requirement`, `restart.byte_equality`.
- Claims: `claims.persisted_matches_class`, `claims.no_public_network`,
  `claims.no_authentication_claim`.
- What was not done: `not_run.complete`, `not_run.no_overclaim`.
- The artifact manifest: `artifacts.manifest_complete`, `artifacts.digests_match`.

## Recorded run

| | |
| --- | --- |
| Fixtures | 26 (2 accepted, 24 rejected) |
| Checks | 702, with 577 passing, 31 failing, 94 not run because a structural check failed first |
| Fixtures matching their recorded expectation | 26 of 26 |
| Unit tests | 37, all passing |
| Third-party imports | none |
| Network calls | none |

Every figure is read from [`results.json`](results.json) by
`render_results.py`. Each of the 27 checks has at least one fixture that fails it,
except `receipt.parse`, which the unit suite covers with a malformed receipt.

## Mapping existing Crust evidence onto v1

The format was written against the two pieces of evidence the wave already has,
and it keeps them apart on purpose.

| Existing evidence | Pin | Class in v1 | Why |
| --- | --- | --- | --- |
| `research/percolator-oracle/m14/market.json` (historical) | M14 launcher `28456e01fe3a3532253e2c4de7ed8dba7476768a` | `simulation_transition` | A simulated crank whose update does not persist; restarting the launcher makes a fresh ledger, so there is no restarted state to compare. |
| `research/percolator-oracle/m14/owner-linux-arm64-dec29/market.json` | same launcher, owner ARM64 host | `simulation_transition` | `status: agave_rpc_verified` with `simulated_update_persisted: false`: a real RPC replay of a simulated update, still not a persistence claim. |
| `research/percolator-oracle/m17/owner-linux-arm64-dec29/persistence.json` | harness `8849f17911b2235e17491e6662789029cdcc2450` | `persistence_restart` | `status: local_fixture_persistent_restart_verified`, with before, after and restart digests where after equals restart. |

Under v1 the M14 receipts stay valid as what they are. Relabelling either of them
as `persistence_restart` fails `restart.class_requirement` and
`restart.byte_equality`, which is exactly what
`fixtures/synthetic-simulation-claiming-persistence` records.

A reviewer can check the mapping without any bytes of the owner's archive: the
three receipts above are in the repository, and the mapping is a reading of their
`status` and `simulated_update_persisted` fields.

## Limits

- The fixtures are synthetic. They exercise the format, not Agave.
- No runtime execution: nothing here starts a validator, sends a transaction or
  reads an RPC.
- Account bytes are compared as opaque blobs. No ABI decode of the account
  layout, no price arithmetic, no claim about what the bytes mean.
- No authentication: a matching digest says the bytes did not change, not that
  they came from an authenticated source.
- The format describes local fixtures only. A receipt whose `fixture.cluster` is
  not `localnet` is rejected.
- Independent review of this format is the maintainer's, not the author's. The
  author of the artifact is not its independent reviewer.

## AI assistance

Prepared with AI assistance under human direction, disclosed here and in the pull
request body. Every command in this package was run before its output was quoted,
and every published figure is read from `results.json`.
