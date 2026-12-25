# `rootbit-abi-1` v3 ABI 1.0 fixture

Positive conformance fixture for the frozen `rootbit-abi-1` ABI 1.0 profile,
built from Rootbit 4.0.0 compiler output. v1 and v2 are unchanged.

## Pins

| Component | Pin |
| --- | --- |
| Crust | `53ea682ffc6f3803bda7235a50e9011fa25c064b` |
| Rootbit toolchain | `SrMessiSOL/rootbit-tools@20ccc26835db8e7aab70d1988be633579abcb01f` (compiler `4.0.0`, `rootbit-abi-1` `1.0`) |
| Rootbit profile inputs | `protocols/rootbit-abi-1/{transfer.root,vault.root,vectors.json}` in that checkout |

The two manifests are the unedited `--emit idl` output of Rootbit 4.0.0:

```sh
ROOTBIT=/path/to/rootbit-tools   # at 20ccc26835db8e7aab70d1988be633579abcb01f
for program in transfer vault; do
  python3 "$ROOTBIT/rootbit.py" "$ROOTBIT/protocols/rootbit-abi-1/$program.root" \
    --emit idl -o "fixtures/rootbit-abi-1/v3-abi10/$program/manifest.rootbit-abi-1.json"
done
```

| Artifact | SHA-256 |
| --- | --- |
| `transfer/manifest.rootbit-abi-1.json` | `75a57af1ed655f42a750ac0766779a666e7172c3f1e17d83c8bffc02255d5a99` |
| `vault/manifest.rootbit-abi-1.json` | `5e0403671df2250ee5ce96f05740bb9e0979e336c6e620519879ed81519c522b` |
| Rootbit `protocols/rootbit-abi-1/vectors.json` | `113d7ad9cdc6d48c4af3ab46881c9e22ae6378773e32f5e4d88522467377ce58` |

The 4.0.0 `vault` export is byte-identical to the v2 manifest, so every
vault artifact below is also byte-identical to its v2 counterpart.

## Generated files

From each manifest Crust generates the Anchor IDL, the Codama root and the
Rust, `no_std` CPI and TypeScript clients:

```sh
for program in transfer vault; do
  M="fixtures/rootbit-abi-1/v3-abi10/$program/manifest.rootbit-abi-1.json"
  python3 -m crustcli.main idl-export "$M" --format anchor \
    --out "fixtures/rootbit-abi-1/v3-abi10/$program/idl.anchor.json" --force
  python3 -m crustcli.main idl-export "$M" --format codama \
    --out "fixtures/rootbit-abi-1/v3-abi10/$program/idl.codama.json" --force
  python3 -m crustcli.main client-gen "$M" \
    --out-dir "fixtures/rootbit-abi-1/v3-abi10/$program/clients" --force
done
```

`clients/abi.json` is the Crust manifest; `clients/rust`, `clients/cpi` and
`clients/ts` are the generated clients.

## Vectors and boundaries

`transfer/expected-vectors.json` is Crust's vector layout carrying Rootbit's
published transfer vector (`quantity` 18364758544493064720, `nonce` 128,
`recipient` `000102…1e1f`, wire `1032547698badcfe80…1e1f`, metas
`payer`/`operator`/`ledger`/`asset`, errors 16–18). The vault check uses the
existing [`../v2/expected-vectors.json`](../v2/expected-vectors.json).

`SHA256SUMS` lists the SHA-256 of every committed file in this fixture
directory (all generated artifacts, manifests, vectors, clients and this README).

`examples/rust` and `examples/ts/check.ts` drive the generated Rust and
TypeScript clients through both vectors and through boundary inputs:
`u64` 0, 1, 2^32, 2^53−1, 2^53, 2^53+1, 2^63, 18364758544493064720 and
2^64−1, plus `u8` 0 and 255. The TypeScript harness passes decimal strings
through `BigInt`, so values above 2^53 are never rounded by a JS `Number`.

## Verify

```sh
python3 -m unittest tests.test_rootbit_abi_v3_abi10_fixture
node --experimental-strip-types fixtures/rootbit-abi-1/v3-abi10/examples/ts/check.ts
cargo test --locked --manifest-path fixtures/rootbit-abi-1/v3-abi10/examples/rust/Cargo.toml
```

Set `ROOTBIT` to a Rootbit checkout at `20ccc268…` to also re-emit both
manifests and compare bytes and the pinned `vectors.json` SHA-256; the test
skips when `ROOTBIT` is unset.

## Scope

Encoding conformance only: instruction bytes, ordered account metas with
signer/writable flags, and custom error codes for both Rust and TypeScript
clients. No Rootbit source or fixture `.root` file is copied here; only the
two emitted manifests and SHA-256 references are recorded. There is no
signing, RPC, deployment, or runtime execution in this slot (runtime parity
is `crust-305-3`). Only in-range `u8` values (0 and 255) are exercised; a
passing encoding check does not prove program behaviour.
