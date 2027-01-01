# `rootbit-abi-1` v3 ABI 1.0 positive conformance fixture

Slot A (`crust-305-1`) of
[Crust #305](https://github.com/Solizardking/Crust/issues/305). This fixture
pins Crust to Rootbit native ABI 1.0 with the two compiler-exported
manifests from the frozen profile: `transfer` and `vault`. v1 (hand-written
adapter coverage) and v2 are unchanged and byte-identical.

Scope, stated plainly: **encoding conformance only**. Instruction bytes,
ordered account metas (signer/writable) and custom error codes are checked
for both the Rust and TypeScript clients. Rejection decisions are Slot B
(`crust-305-2`, `../abi-1.0-negative/`) and LiteSVM runtime outcomes are
Slot C (`crust-305-3`); neither is covered or claimed here. No signing,
RPC, deployment or mainnet writes. A passing encoding check is not proof
of program behaviour.

## Pins

| | |
| --- | --- |
| Rootbit tools | [`SrMessiSOL/rootbit-tools` `20ccc26835db8e7aab70d1988be633579abcb01f`](https://github.com/SrMessiSOL/rootbit-tools/commit/20ccc26835db8e7aab70d1988be633579abcb01f) |
| Rootbit compiler | 4.0.0 (`versions.json`: compiler 4.0.0, `rootbit-abi-1` 1.0; PyPI `rootbit-solana==4.0.0`) |
| Crust issue pin | `53ea682ffc6f3803bda7235a50e9011fa25c064b` |
| Crust base of this fixture | `e2af294a9165f9ce19658b58afbaa452c26664f0` |
| Toolchains used | Python 3.12.3, Node 24.22.1, rustc/cargo 1.101.0 |

Rootbit source is not copied into this repository. The pinned profile
files are referenced by URL and SHA-256:

| Rootbit file (at `20ccc268`) | SHA-256 |
| --- | --- |
| [`protocols/rootbit-abi-1/transfer.root`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1/transfer.root) | `1026bbfb7f8b1fad4e26510bb8e10da94bcef1ea7c88a1c4dba065249b2779f5` |
| [`protocols/rootbit-abi-1/vault.root`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1/vault.root) | `34c99a4a3de7bc158024ac52708dd385f0c1630ea1f2eebf41e440ceb3ae4a1b` |
| [`protocols/rootbit-abi-1/transfer.idl.json`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1/transfer.idl.json) | `75a57af1ed655f42a750ac0766779a666e7172c3f1e17d83c8bffc02255d5a99` |
| [`protocols/rootbit-abi-1/vectors.json`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1/vectors.json) | `113d7ad9cdc6d48c4af3ab46881c9e22ae6378773e32f5e4d88522467377ce58` |
| [`versions.json`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/versions.json) | `b33f3dfbdd4b4f5c5e251f5842d0a1b01c10e5288aed9503e38c94fb3e1499b0` |

## Layout

Each program directory (`transfer/`, `vault/`) holds:

| Path | Role |
| --- | --- |
| `manifest.rootbit-abi-1.json` | Unedited Rootbit 4.0.0 `--emit idl` output |
| `clients/abi.json` | Crust manifest (`crust idl-import --json`) |
| `idl.anchor.json` | Anchor 0.30+ IDL (`crust idl-export --format anchor`) |
| `idl.codama.json` | Codama root (`crust idl-export --format codama`) |
| `clients/rust/`, `clients/cpi/`, `clients/ts/` | Generated Rust, `no_std` CPI and TypeScript clients (`crust client-gen`) |
| `expected-vectors.json` | Canonical case + boundary cases, ordered metas, error codes |
| `examples/ts/check.ts`, `examples/rust/` | Client checks against `expected-vectors.json` |

`receipt.json` records the SHA-256 of every generated artifact above
(36 files; receipt SHA-256
`e2d8501d6b3e1e99d604c14fe487c175cd924990d35165cfef4ef50034d2ed46`).

## What is checked

- `transfer` canonical case reproduces Rootbit's `vectors.json` exactly:
  quantity `18364758544493064720`, nonce `128`, wire bytes
  `1032547698badcfe80000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f`,
  metas payer/operator/ledger/asset with signer/writable
  (true,true), (true,false), (false,true), (false,false), and errors
  `MissingApproval` 16, `LimitExceeded` 17, `ZeroQuantity` 18.
- `vault` canonical case reproduces the v2 vault vectors, and the vault
  manifest emitted by Rootbit 4.0.0 is byte-identical to
  `../v2/manifest.rootbit-abi-1.json`.
- Boundary cases for both programs, in both clients: `u64` 0 with `u8` 0,
  `u64` 2^64−1 with `u8` 255, and a `u64` above 2^53
  (`9007199254740993`), each with exact wire bytes.
- Error decoders return the declared names for codes 16–18 and nothing
  for 0 or 6000 (no Anchor offset). The Anchor discriminator is recorded
  as mapping metadata only and is not on the native wire.

## Reproduce

From the repository root, with a rootbit-tools checkout at `20ccc268`
in `$ROOTBIT` (or PyPI `rootbit-solana==4.0.0`, whose `rootbit` entry
point emits byte-identical manifests):

```sh
for prog in transfer vault; do
  python3 "$ROOTBIT/rootbit.py" \
    "$ROOTBIT/protocols/rootbit-abi-1/$prog.root" \
    --emit idl -o "/tmp/$prog.rootbit-abi-1.json"
  cmp "/tmp/$prog.rootbit-abi-1.json" \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/manifest.rootbit-abi-1.json"

  manifest="fixtures/rootbit-abi-1/v3-abi10/$prog/manifest.rootbit-abi-1.json"
  python3 -m crustcli idl-import "$manifest" --check
  python3 -m crustcli idl-export "$manifest" --format anchor \
    | cmp - "fixtures/rootbit-abi-1/v3-abi10/$prog/idl.anchor.json"
  python3 -m crustcli idl-export "$manifest" --format codama \
    | cmp - "fixtures/rootbit-abi-1/v3-abi10/$prog/idl.codama.json"
  python3 -m crustcli client-gen "$manifest" --out-dir "/tmp/$prog-clients"
  diff -r "/tmp/$prog-clients" "fixtures/rootbit-abi-1/v3-abi10/$prog/clients"
done
```

## Verify

```sh
python3 -m unittest tests.test_rootbit_abi tests.test_rootbit_abi_fixture \
  tests.test_rootbit_abi_v2_fixture tests.test_rootbit_bridge \
  tests.test_rootbit_abi_v3_abi10_fixture
for prog in transfer vault; do
  cargo test --manifest-path \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/examples/rust/Cargo.toml"
  cargo test --manifest-path \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/clients/rust/Cargo.toml"
  cargo check --manifest-path \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/clients/cpi/Cargo.toml"
  node --experimental-strip-types \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/examples/ts/check.ts"
  node --experimental-strip-types \
    "fixtures/rootbit-abi-1/v3-abi10/$prog/clients/ts/client.test.ts"
done
reuse lint
```

Set `ROOTBIT` to a rootbit-tools checkout to also re-emit both manifests
from source and compare bytes; that test is skipped when `ROOTBIT` is
unset, as in v2.

New files in this fixture are Apache-2.0 (see `REUSE.toml`,
`fixtures/**`).
