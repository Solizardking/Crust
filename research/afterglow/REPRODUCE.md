# Reproduce

You need Python 3.11+, Rust 1.100.1 and Lean 4.36.0 (`elan` picks it). Run these from the root of the repository. On a Mac, use `shasum -a 256` for `sha256sum`. Neither a Mac nor ARM64 has been tried.

```bash
(cd research/afterglow && sha256sum -c SHA256SUMS)
```

```bash
cargo +1.100.1 build --release --locked --manifest-path research/afterglow/agave/Cargo.toml --target-dir /tmp/afterglow/agave
```

```bash
cargo +1.100.1 build --release --locked --manifest-path research/epoch-stakes/agave/Cargo.toml --target-dir /tmp/afterglow/tower
```

```bash
cp -r research/afterglow/lean /tmp/afterglow/lean && (cd /tmp/afterglow/lean && lake build && lake env lean CheckAxioms.lean)
```

One receipt, with the genesis hash that you decide to trust:

```bash
python3 research/afterglow/receipt.py verify research/afterglow/evidence/receipt.json --evidence research/afterglow/evidence/local-node --genesis-hash 4TR1NcA9gfPg4gDCzT2kDxBjYMUiGBHArwCkQ5BeQ4oz --agave /tmp/afterglow/agave/release/crust-afterglow-reference --lean /tmp/afterglow/lean/.lake/build/bin/crust-afterglow-check
```

Everything, about 20 seconds. It fails if `qualification.json` says something else:

```bash
python3 research/afterglow/qualify.py --agave /tmp/afterglow/agave/release/crust-afterglow-reference --tower /tmp/afterglow/tower/release/crust-epoch-stakes-tower-reference --lean-dir /tmp/afterglow/lean
```

The tests, with the attacks on the receipt:

```bash
CRUST_AFTERGLOW_AGAVE=/tmp/afterglow/agave/release/crust-afterglow-reference CRUST_AFTERGLOW_LEAN=/tmp/afterglow/lean/.lake/build/bin/crust-afterglow-check python3 -B -m unittest discover -s research/afterglow/tests
```

## A capture of your own

`capture/` is the plugin that wrote the certificates. Build it with Rust 1.99.1, put its path and a new output file into a JSON file (`libpath`, `out`), and start a throwaway node. It listens on this machine only. Its keys are made for it; delete the ledger afterwards. Your genesis hash will be another one.

```bash
solana-test-validator --alpenglow --ledger /tmp/afterglow/ledger --bind-address 127.0.0.1 --slots-per-epoch 64 --geyser-plugin-config /tmp/afterglow/geyser.json
```

`certificates.jsonl` is the `final_cert` of each `footer` line, with sorted keys. `genesis.bin.xz` is the ledger's `genesis.bin`.
