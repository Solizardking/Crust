# M12 · SOL/USD qualification and Percolator replay

The first candidate is Pyth SOL/USD. [Pyth Terminal](https://app.pyth.com/explore/Crypto.SOL%2FUSD) lists Pro feed **6**, exponent **−8**, minimum **3** publishers and the `real_time` channel. Percolator v16 has a separate receiver path for Core feed `ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d`; it checks the account owner, full verification tag, feed ID, time and confidence. The selected account is the [original Core SOL/USD feed](https://docs.pyth.network/pro/sponsored-feeds), shard 0. The [two receiver program IDs](https://docs.pyth.network/pro/contract-addresses) differ, and the pinned wrapper accepts the original receiver only.

| Layer | Evidence |
| --- | --- |
| Source qualification | A finalized mainnet RPC capture at slot **487451898** contained a 134-byte account owned by the original Core receiver. Its embedded SOL/USD update was **5 seconds** old at the recorded block time. The archived account and its hash are in `sol_receiver_snapshot.json`. |
| Pro signature verification | A [Pyth SDK test vector](https://docs.rs/crate/pyth-lazer-protocol/0.48.0/source/src/payload/standard.rs) passes both host Ed25519 verification under its pinned fixture key and the SVM Ed25519 precompile. A modified payload fails both. The vector uses feed 1 and a fixed-rate channel. The SOL/USD policy refuses it. |
| Percolator compatibility | The upstream host reader accepted the captured account and refused it at age 31 seconds. The exact local v16 ELF then accepted the account via `ConfigureHybridOracle`. The returned market profile stored the expected feed ID, **59,615,628** E6 price and publish time. The positive simulation used **6,336 CU**. |
| Negative controls | The same ELF rejected stale and future times, mismatched feed, partial verification, excessive confidence, alternate receiver owner, raw Pro bytes and repeated observation sequence. Each simulation preserved its input bank state. |
| Crust ELF | The existing 952-byte M3 fictional bounded record replayed independently. At-bound writes succeeded, while an over-bound write and a read-only write returned their exact custom errors. |

The account capture relies on the public RPC endpoint for account ownership, finality and block time. Its full verification tag is interpreted by Percolator under the receiver-owner check. The replay seeds that account into an isolated bank and does not replay the original receiver write or its upstream attestations. The tested market is an empty local hybrid market. The 50 bps confidence limit and 30-second age are experiment settings. Quantify availability against the feed's observed update cadence before adopting them.

`qualification.py` handles a single Pyth Pro Solana envelope. The signed payload supplies all observation fields. Callers must derive the signer windows, clock and previous publication cursor from independently trusted state. The checked-in signer window is valid only for the SDK fixture. There is no production signer set or end-to-end positive signed Pro SOL/USD vector in this milestone. The original receiver already supports the measured Core path, so a custom Pro adapter would be a separate integration. If raw Pro latency is needed, build it around the [Pyth Lazer verification CPI and native Ed25519 instruction](https://docs.pyth.network/pro/use-prices-on-blockchain/solana), then bind the verified payload to the market, authority epoch and observation sequence through the adapter's controlled authority. The unsigned local tests do not exercise that adapter.

## Reproduce

Run from the root of the Crust checkout.

```bash
python3 -m venv .venv-oracle
source .venv-oracle/bin/activate
python -m pip install cryptography==50.0.0 solders==0.29.0
m12="$PWD/research/percolator-oracle/m12"
python -m unittest discover -v -s "$m12"
PYTHONPATH=. python "$m12/replay.py"
```

Build the pinned Percolator wrapper with its default features. For the local receipt, Cargo used the wrapper at [121d73a](https://github.com/aeyakovenko/percolator-prog/tree/121d73ae4320e5539832b96e4b8eb1d0f6c7965d), host Rust 1.101.0, cargo-build-sbf 4.6.0 and Linux x86-64 platform tools v1.52. Use `--arch v0` with platform tools v1.52. The runner only uses the program ELF, with fixed fixture public keys and unsigned simulations.

```bash
work="$(mktemp -d)"
git clone https://github.com/aeyakovenko/percolator-prog.git "$work/wrapper"
git -C "$work/wrapper" checkout --detach 121d73ae4320e5539832b96e4b8eb1d0f6c7965d
cargo install cargo-build-sbf --version 4.6.0 --locked
mkdir -p "$work/wrapper/examples"
cp "$m12/wrapper_probe.rs" "$work/wrapper/examples/m12_probe.rs"
cp "$m12/sol_receiver_snapshot.json" "$work/wrapper/examples/"
(
  cd "$work/wrapper" || exit
  cargo build --locked --example m12_probe
  target/debug/examples/m12_probe
  cargo build-sbf --tools-version v1.52 --arch v0 -- --locked
)
PYTHONPATH=. python "$m12/replay_wrapper.py" \
  "$work/wrapper/target/deploy/percolator_prog.so" \
  "$work/wrapper/target/debug/examples/m12_probe"
```

The runner regenerates the instruction ABI fixture with the pinned wrapper library and decodes the successful simulation's market post-state with that same library. `wrapper_receipt.json` identifies the specific local ELF by size and SHA-256. The recorded build used local archive paths for the two git dependencies pinned by upstream ([engine](https://github.com/aeyakovenko/percolator/tree/7a712baa792667be0dc99bdba779effb97108508) and [Anchor](https://github.com/solana-foundation/anchor/tree/e3cf760826fa0a60f247635ea0572e59861ec9b5)). The wrapper Rust source SHA-256 was `d3ba9220c0fd45f9a56209abb022a46706bfc4a5d35aaf1482c4c166b60c0877`. Compare artifact hashes before comparing CU across toolchains. This receipt does not claim byte identity with a deployed program, Agave parity, a proof of the on-chain receiver, or production readiness.
