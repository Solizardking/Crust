# Vendored libsecp256k1 0.6.0

This is the crates.io release of `libsecp256k1` 0.6.0 (Apache-2.0, see LICENSE),
pulled in indirectly by `mpl-core-program` -> `podded` 0.5.4 -> `solana-program` 2.3.0
-> `solana-secp256k1-recover` 2.2.1.

Change from upstream: the `rand` dependency requirement is raised from `0.7` to `0.8`
in `Cargo.toml` and `Cargo.toml.orig`. Nothing else is modified.

Why: `rand` 0.7.3 is affected by GHSA-cq8v-f236-94qc (low). The advisory covers
rand >= 0.7.0 and < 0.8.6, so no 0.7.x release is patched, and `cargo update`
cannot move past 0.7 while libsecp256k1 0.6.0 requires `rand = "0.7"`.
libsecp256k1 0.7.x requires rand 0.8 but is not semver-compatible with the
`0.6.0` requirement. Inside libsecp256k1, `rand` is used only by
`SecretKey::random` (`rand::Rng` and `fill_bytes`), which compiles unchanged
against rand 0.8. The patched lock file resolves rand 0.8.8.

The crate is wired in through `[patch.crates-io]` in the parent `Cargo.toml`.
