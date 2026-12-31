# `crust/localnet-persistence-receipt/v1`

A receipt is a claim about one local, fixture-only state transition and, when the
class allows it, about the same bytes surviving a clean process restart. The
format is versioned and closed: a receipt carries a fixed field set, every digest
in it is recomputed from the bytes that sit next to it, and everything the bytes
cannot show is a named `not_run` entry.

This document is the normative description. `receipt_core.py` implements it and
`validate_receipt.py` runs it.

## 1. Evidence classes

A receipt belongs to exactly one class, and the class fixes what it may claim.

| Class | Meaning | Restart block | `claims.persisted_across_process_restart` |
| --- | --- | --- | --- |
| `persistence_restart` | A fixture-only localnet transition reached a finalized slot, the process exited, a fresh process reopened the same ledger, and the restarted account bytes equal the finalized post-state bytes. | `observed` | `true` |
| `simulation_transition` | A fixture-only transition was observed or simulated, and no process boundary was crossed. Nothing is claimed about what survives a restart. | `not_run` | `false` |

The historical M14 receipt is a `simulation_transition`. It records a simulated
crank whose update explicitly does not persist (`simulated_update_persisted:
false`), so it has no restarted state and cannot be promoted into the persistence
column by editing a label. The validator rejects that promotion by check
`restart.class_requirement`, and the fixture
`synthetic-simulation-claiming-persistence` is the recorded control for it.

## 2. Field set

The field set is closed. A field the schema does not list is a validation failure
at any nesting level (`receipt.unknown_fields`), because an unlisted field is
where an unreviewed claim would otherwise live.

### Root

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | string | Exactly `crust/localnet-persistence-receipt/v1`. |
| `receipt_id` | string | Stable id of this receipt. |
| `evidence_class` | string | `persistence_restart` or `simulation_transition`. |
| `fixture` | object | What the fixture is. |
| `genesis` | object | The genesis the fixture ran on. |
| `wrapper` | object | The program image and the account that carries it. |
| `transition` | object | The single recorded state transition. |
| `restart` | object | The process boundary, or its absence. |
| `claims` | object | The four booleans a reader needs before trusting anything else. |
| `not_run` | object | Six named things this receipt does not demonstrate. |
| `artifacts` | array | Every file the receipt depends on, with its digest. |

### `fixture`

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | string | Fixture identifier. |
| `cluster` | string | Must be `localnet`. This format describes local fixtures only. |
| `description` | string | One line on what the fixture exercises. |
| `synthetic` | boolean | Must be `true`. |

### `genesis`

| Field | Type | Meaning |
| --- | --- | --- |
| `path` | string | Relative path to the genesis bytes inside the fixture directory. |
| `sha256` | string | SHA-256 of those bytes. |
| `size_bytes` | integer | Byte length. |
| `hash_base58` | string | `base58(sha256(genesis bytes))`, the same convention Agave uses for a genesis hash. |

### `wrapper`

| Field | Type | Meaning |
| --- | --- | --- |
| `program_id` | string | Program id the fixture ran. |
| `account_address` | string | Account that carries the program image. |
| `elf_path` | string | Relative path to the wrapper image. |
| `elf_sha256` | string | SHA-256 of the image. |
| `elf_size_bytes` | integer | Byte length of the image. |
| `embedded` | object | Where the image sits inside the genesis: `path`, `offset`, `length`. |

Wrapper identity is the point of this block. A receipt does not get to name a
wrapper; it has to show that the image it names is the image the genesis
contains. The segment at `offset` must hash to `elf_sha256`, and it must occur
exactly once in the genesis (`wrapper.embedded_segment`, `wrapper.embedded_unique`).

### `transition`

| Field | Type | Meaning |
| --- | --- | --- |
| `commitment` | string | `finalized` for a persistence receipt; `simulated` or `finalized` for a simulation receipt. |
| `slot` | integer | Slot the transition landed in. |
| `signature` | string | Fixture transaction signature. |
| `pre` | object | The account before: `account`, `path`, `sha256`, `size_bytes`. |
| `post` | object | The account after, same shape. |

`pre` and `post` must describe the same account and must differ
(`transition.state_changed`). A receipt whose pre-state equals its post-state
records no transition.

### `restart`

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | string | `observed` or `not_run`. |
| `method` | string | `clean_process_restart` when observed, `none` otherwise. |
| `account` | string or null | Account reopened. |
| `path` | string or null | Relative path to the restarted bytes. |
| `sha256` | string or null | SHA-256 of the restarted bytes. |
| `size_bytes` | integer or null | Byte length. |
| `process_boundary` | object | `prior_exit_code` and `fresh_process`. |

For `persistence_restart`, the restarted bytes must be byte-identical to the
finalized post-state (`restart.byte_equality`), the account must be the same one,
and `fresh_process` must be `true`. For `simulation_transition`, every state
field is null and `status` is `not_run`.

### `claims`

| Field | Type | Meaning |
| --- | --- | --- |
| `persisted_across_process_restart` | boolean | Must match the class. |
| `public_network_used` | boolean | Must be `false`. |
| `real_funds_used` | boolean | Must be `false`. |
| `fresh_authenticated_source` | boolean | Must be `false`. Authentication needs evidence this format does not carry. |

### `not_run`

All six keys are required, each `{ "status": "not_run", "reason": "<text>" }`:

| Key | What it says was not done |
| --- | --- |
| `live_rpc_finality` | No validator RPC was queried; finality is not observed. |
| `independent_second_host_execution` | No second host executed the fixture. |
| `account_layout_decode` | Account bytes are compared as blobs, not decoded against the program ABI. |
| `public_network_deployment` | No devnet or mainnet deployment is described. |
| `production_qualification` | A local fixture is not production qualification. |
| `fresh_authenticated_price_delivery` | No authenticated source delivered the price fields. |

A key with any other status is a validation failure
(`not_run.no_overclaim`). A missing key, or an empty reason, is
`not_run.complete`. This is the mechanism that stops a receipt from quietly
becoming stronger than the bytes behind it.

### `artifacts`

An array of `{ path, sha256, size_bytes }`. It must list, once each, every path
the receipt depends on: the genesis, the wrapper image, the pre-state, the
post-state, and the restarted state when the restart was observed
(`artifacts.manifest_complete`). Every listed digest is recomputed
(`artifacts.digests_match`).

## 3. Digest rules

- Every digest is lowercase hexadecimal SHA-256 over the exact bytes of the file
  at the receipt's path. No canonicalization of binary data, no text decoding.
- `genesis.hash_base58` is base58 of the raw SHA-256 digest, leading zero bytes
  encoded as `1`. The validator implements base58 itself, so the check needs no
  dependency.
- Paths are relative to the fixture directory. Absolute paths, `..` segments and
  symlinks that resolve outside the fixture root are rejected
  (`paths.relative_only`, `paths.within_fixture_root`).
- A path with no bytes behind it is a failure, never a pass: the validator fails
  closed when a claimed state has nothing to hash.

## 4. Verdict

A receipt is accepted only when all 27 checks pass. Any failure rejects it. Any
check left not run, because an earlier structural check failed, also rejects it:
a not-run check is not a pass.

The verdict names the receipt, its class, the counts, and every failing check id,
so a reader can point at the field that decided the result. The verdict contains
no absolute paths, no timestamps and no host details, so it is the same bytes on
any machine.

## 5. Versioning

`v1` is frozen. Changing a field, a type, a required key or a check means a new
schema string, and a `v1` validator rejects the new string outright
(`receipt.schema_version`). That is deliberate: a receipt that a reviewer read
last month must keep meaning what it meant.

## 6. Determinism

The validator and the fixture builder use the Python standard library only. They
open no socket, start no process, read no clock and draw no random numbers. The
fixture bytes are derived from fixed seeds, the receipts are written as canonical
JSON with sorted keys, and the recorded run is reproducible with the commands in
[VERIFICATION.md](VERIFICATION.md).
