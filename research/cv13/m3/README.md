# CV-13 M3: native arithmetic readback for the existing local capture

The previously pinned, owner-exported local slot 754 projection is unchanged.
The host backend generates checked Rust from the existing Crust scalar model;
rustc compiles it and a fixed ordinary input adapter to a real native binary.
Its three calculated balances agree with the captured post-balances and the
prior Crust interpreter/generated Python result. A new separate SQLite
observation store persists full before/observed/calculated u64 field bytes
by slot and position; reopening verifies them and artifact/projection digests.
Addresses were omitted from the public projection, hence this is **not** an
address-indexed account store. No whole-bank state, fees distribution, general
Solana transaction execution, consensus, signature verification or public
network integration. No keys or funds. No new transaction is produced.

    RUSTUP_TOOLCHAIN=1.97.1 python3.12 -B -m unittest research.cv13.test_ingest research.cv13.m2.test_replay research.cv13.m3.test_replay -q
    RUSTUP_TOOLCHAIN=1.97.1 python3.12 -B -m research.cv13.m3.replay

A new evidence directory can be passed to the replay command to retain native
artifact bytes, Rust version, hash and database. Portable receipt excludes
platform-specific executable digests. The initial Linux test used rustc
1.100.0; exact-head owner Mac replay is pending.
