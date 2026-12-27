# Matched local Anchor comparison

Independent fictional single-owner share ledger with the same positive fixture as Crust, not a Marinade protocol port. Anchor 0.31.1 with Solana program crate 2.1.21 and legacy SBF platform tools v1.43, rustc 1.79.0-dev, Cargo 1.79.0. Cargo.lock records transitive versions (including Anchor macros); use --locked. Build with the official SBF toolchain:
```sh
cargo build --target sbf-solana-solana --release --locked
llvm-objcopy --strip-all <target>/sbf-solana-solana/release/share_model_anchor.so /tmp/crust-anchor-share/share_model.so
cp <Crust-compiled-IDL> /tmp/crust-anchor-share/share_model.idl.json
python ../replay.py /tmp/crust-anchor-share
```
The replay uses Solders 0.29.0 LiteSVM, deterministic local fixture IDs, no network, no funds. Never use those IDs or keys outside the in-process fixture. Two Anchor replay runs produced identical JSON. The ten accepted modeled state rows match the Crust receipt exactly; four deposits consumed 1,434 CU each versus 147, including any program logs (not equalized). Initialize includes System create-account overhead; never combine it with steady-state deposit. Stripped Anchor ELF 193,600 bytes vs 3,536 Crust. The scope is not native staking, SPL token minting, or protocol yield; no rejection equivalence or independent reviewer yet. The separate lifecycle demo is not the matched Anchor comparison. No mainnet or Devnet operation was performed.
