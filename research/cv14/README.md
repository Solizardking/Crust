# CV-14 M0: two non-contiguous local captured account observations

See #1075. The owner provided `getBlock` and `getTransaction` captures for
ordinary test-faucet transfers to the same disposable local address, at slots
754 and 1857. Both pairs were cross-checked and have identical account key
lists. Stable aliases replaced the addresses before public export. The full
source captures stay with the owner; their digests are in projection.json.
The second pre-balances exactly equal the first post-balances. **Intermediate
slots were not replayed; this is observed continuity, not a proven chain.**

A real native binary generated from CV-13's scalar Crust model checks the
three arithmetic values in each observation. Persisted alias-indexed u64
values and per-selected-slot commitments match across uninterrupted replay
and clean reopen after slot 754. The hashes are not Solana bank hashes. No
full account data, fee distribution, admission, signature verification, SVM
execution, consensus, deployment, or real funds. Not whole-bank execution.

    RUSTUP_TOOLCHAIN=1.97.1 python3.12 -B -m unittest research.cv14.test_replay -q
    RUSTUP_TOOLCHAIN=1.97.1 python3.12 -B -m research.cv14.replay

Compare portable receipt; initial Linux toolchain rustc 1.100.0. Exact-head
owner Mac replay pending. Next: reviewed bank state data structures and
ordinary local reference qualification, including explicit gaps and unsupported
semantics, rather than increasing synthetic counts.
