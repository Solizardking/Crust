# `rootbit-abi-1` ABI 1.0 negative corpus and parity suite

Negative test corpus, positive edge fixtures, and differential parity harness for
`Solizardking/Crust#305` slot `crust-305-2` (Rootbit × Crust ABI 1.0 rejection
parity and positive-fixture negative controls).

All manifests in this directory are original synthetic fixtures constructed to
test individual `schema.json` and `check.py` rules. No Rootbit source files or
fixtures are copied into Crust.

## Pins

| Component | Commit | Reference / SHA-256 |
| --- | --- | --- |
| `Solizardking/Crust` (issue #305 pin) | `53ea682ffc6f3803bda7235a50e9011fa25c064b` | [Crust@53ea682](https://github.com/Solizardking/Crust/tree/53ea682ffc6f3803bda7235a50e9011fa25c064b) |
| `Solizardking/Crust` (HEAD at corpus generation) | `f7ec5ff17b86219b9f083a5e0c17cedcc84e4bb2` | Activation commit (#312) |
| `SrMessiSOL/rootbit-tools` | `20ccc26835db8e7aab70d1988be633579abcb01f` | [protocols/rootbit-abi-1](https://github.com/SrMessiSOL/rootbit-tools/tree/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1) |
| `protocols/rootbit-abi-1/check.py` | `20ccc26` | SHA-256 `35c230c729f7656e4325b19d3b7287b62262cd3bb662904cda5c7cff3afde69b` |
| `protocols/rootbit-abi-1/schema.json` | `20ccc26` | SHA-256 `ccd6b77982c02874a4f22feb6f137b429c74df985f50385b6dd7b18856e25c32` |
| `protocols/rootbit-abi-1/README.md` | `20ccc26` | SHA-256 `3475bfeb65ced2aadab90bc4ba299b44fbf4da11fbd4328a7afd87e1f8abf121` |
| `protocols/rootbit-abi-1/transfer.idl.json` | `20ccc26` | SHA-256 `710242d3881c76b12f771441ada3e066ef355452de145e95485944721e61654d` |
| `protocols/rootbit-abi-1/vectors.json` | `20ccc26` | SHA-256 `95963066ee0a4ac5ebe2ac33a53883c6b4e738cfdb5e9df66cf0bd90c94965ea` |

## Corpus summary

- **35 invalid manifests** (`01-wrong-format.json` .. `35-account-missing-signer.json`),
  indexed with per-case rule metadata and SHA-256 digests in [`corpus.json`](corpus.json):
  - **21** `schema.json` violations (format, unknown keys, missing required fields,
    bool/range bounds, non-empty `pdas`, identifier syntax including trailing `\n`,
    v1 list-shaped `errors`, unsupported input types `u32`/`publicKey`, negative
    offsets, duplicate/unknown `flags`, non-null `address`, `> 32` accounts, missing
    `signer`).
  - **14** `check.py` cross-field/loader violations (`float` `instructionBytes`,
    duplicate JSON object keys, duplicate error codes, overlapping inputs, input
    exceeding `instructionBytes`, duplicate input names, reserved account fields
    `owner`/`key`, overlapping account fields, fields exceeding `size`, non-zero
    `size` with empty `fields`, `flags`/`signer` mismatch, `flags`/`writable`
    mismatch, account/input name collision).
  - Baseline compat mode (`f7ec5ff` default) accepted **27 of 35** invalid manifests
    and rejected only **8 of 35**. All **35 of 35** are rejected by pinned Rootbit
    `check.py` and by Crust `--profile abi-1.0`.
- **2 valid ABI 1.0 edge manifests** in `positive/`:
  - `positive/sparse-inputs.json` — non-overlapping sparse inputs with zero-filled
    interior gap `[1..7]` and trailing byte `[9]` (`instructionBytes: 10`).
  - `positive/zero-accounts.json` — `accounts: []`, `inputs: []`,
    `instructionBytes: 0` (accepted by `check.py` and `--profile abi-1.0`; rejected
    by legacy compat mode which requires non-empty `accounts`).
- Per-file SHA-256 digests and verification counts are recorded in
  [`receipt.json`](receipt.json).

## Reproduce

Run from the Crust repository root with Python 3.10+ (`jsonschema >= 3.2`),
Node 22, and optionally Rust/`cargo`, `reuse`, and a pinned
`SrMessiSOL/rootbit-tools` checkout at `20ccc26835db8e7aab70d1988be633579abcb01f`:

```sh
# 1. Baseline Rootbit adapter, bridge & v1/v2 fixture suites (offline)
python3 -m unittest tests.test_rootbit_abi tests.test_rootbit_abi_fixture tests.test_rootbit_abi_v2_fixture tests.test_rootbit_bridge

# 2. ABI 1.0 rejection corpus & positive-fixture negative controls (offline)
python3 -m unittest tests.test_rootbit_abi10_parity

# 3. Differential parity vs pinned Rootbit check.py (40 manifests)
ROOTBIT_TOOLS=/path/to/rootbit-tools python3 -m unittest tests.test_rootbit_abi10_parity

# 4. Existing v1/v2 TypeScript and Rust checks
node --experimental-strip-types fixtures/rootbit-abi-1/v1/examples/ts/check.ts
node --experimental-strip-types fixtures/rootbit-abi-1/v2/examples/ts/check.ts
cargo test --manifest-path fixtures/rootbit-abi-1/v1/examples/rust/Cargo.toml
cargo test --manifest-path fixtures/rootbit-abi-1/v2/examples/rust/Cargo.toml

# 5. License header / REUSE check
reuse lint
```

The differential test in step 3 skips cleanly when `ROOTBIT_TOOLS` is unset,
matching `tests.test_rootbit_abi_v2_fixture`'s `ROOTBIT` skip convention.

## Scope separation

### Covered (rejection, manifest parity, and negative controls)

- Opt-in `--profile abi-1.0` manifest validation parity with pinned Rootbit
  `schema.json` and `check.py` (35 invalid manifests, 2 valid edge manifests,
  `v1`, `v2`, and `transfer.idl.json`).
- Compatibility preservation: default (`compat`) mode continues to accept
  `fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json`, while
  `--profile abi-1.0` rejects it.
- Positive-fixture negative controls on temporary copies of both `v1` and `v2`:
  flipping one wire byte, swapping two account metas, and renumbering one error
  code each cause both the generated TypeScript check and Python vector checks
  to fail.

### Not covered

- On-chain or LiteSVM runtime execution and post-state byte comparison
  (Slot C / `crust-305-3`).
- Positive compiler re-emission from Rootbit source (Slot A / `crust-305-1`).
- Mainnet transactions, signing, RPC calls, or wallet writes.
- PDA derivation or multi-instruction programs.
