# CV-12 M0: native host arithmetic with persistent replay and process recovery

The Crust host backend emits checked Rust scalar functions from `stock.crust`.
A small Rust adapter reads ordinary fictional inventory rows, invoking only that
generated arithmetic. rustc compiles the adapter into a native host executable.
A Python/SQLite wrapper persists fixed little-endian u64 bin data, binds the
fixture and locally built executable digest, and restores committed blocks.
A separate worker exits inside block 51, after 1,010 processed records; reopening
must find exactly 50 committed blocks and their expected state. The native
arithmetic child exits on EOF. The restarted run and uninterrupted run must
match all 100 reference block commitments and the complete final stored bin
bytes. Final arithmetic state is also bound to the CV-11 Lean and LiteSVM
receipts. This is not a proof of general host-to-sBPF equivalence. The native
source is a separate scalar model, not the sBPF program transpiled wholesale.

Run from the repository root using an existing rustc (no cargo dependencies):

    RUSTC=rustc PYTHONPATH=.:sdk/python python -B -m unittest research.cv12.test_replay -q
    RUSTC=rustc PYTHONPATH=.:sdk/python python -B -m research.cv12.replay /path/to/new-evidence-directory

The portable receipt excludes platform-specific machine code hashes; the output
directory retains the generated source, native executable and separate toolchain
and binary digest metadata. Compare stdout with `receipt.json`. Linux development
run used rustc 1.100.0. The exact-head Apple Silicon run is still pending.
No funds, networking, live transactions, consensus, real Solana account store,
whole-bank recovery or validator deployment are claimed.
