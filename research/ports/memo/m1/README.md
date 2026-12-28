# PORT-01 M1a: native two-byte scalar fixture

This is an original `program`-grammar Crust instruction that stores a single
ordinary two-byte scalar in a fictional account. It is not a Memo program
replacement: it uses Crust's record ABI rather than arbitrary raw instruction
bytes, and does not handle signer lists, memo logs or complete UTF-8 streams.

The existing Crust compiler emits a 576-byte sBPF artifact. The scoped receipt
records the written four rules and the exact byte check. Local LiteSVM exercises
all 1,920 ordinary Unicode scalar values in the two-byte encoding range. The
reference is Python's ordinary Unicode encoding. No deployed program, actual
accounts, network operation or real transaction is involved.

From a checkout with Z3 5.5.0 and Solders 0.29.0 in the existing replay env:

    PYTHONPATH=.:sdk/python python3 -B -m research.ports.memo.m1.replay > /tmp/memo-m1.json
    cmp research/ports/memo/m1/receipt.json /tmp/memo-m1.json

Use the existing pinned compiler from this branch. Build and proof identity
must be reproduced before claiming parity. Next, add general instruction byte
access and arbitrary-length processing in Crust; do not substitute a
host-side implementation or claim this record is the upstream Memo ABI.
