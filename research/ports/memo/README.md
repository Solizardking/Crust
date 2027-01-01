# PORT-01 M0: SPL Memo ASCII model (not a port)

Upstream: [solana-program/memo at 7a35c8f2](https://github.com/solana-program/memo/tree/7a35c8f2a93a174ae54d4792ee0d26e86462d798), Apache-2.0. This is original scalar Crust code, not copied upstream code. See issue #1057. The fixed-length examples classify ordinary ASCII octets and individual Unicode scalars. It is intentionally **not** the full UTF-8/ABI implementation.

| Requirement | Status |
| --- | --- |
| Two- and four-byte ordinary ASCII model | Interpreter and generated Python agreement |
| Individual ordinary Unicode scalar sequences | Interpreter and generated Python agreement |
| Arbitrary UTF-8 instruction payload | Missing |
| Native instruction data and account iteration | Missing |
| Signer semantics and signer-address logs | Missing |
| Memo length and content logs | Missing |
| Exact sBPF correspondence and matched local runtime | Missing |
| Production compatibility or deployment | Not claimed |

From repository root:

    python3 -B -m compiler check research/ports/memo/memo.crust
    python3 -B -m research.ports.memo.replay
    python3 -B -m unittest research.ports.memo.test_memo -q

All fixtures are ordinary local text, no network, keys, transaction signing, or live program calls. The receipt verifies sampled scalar behavior only; no solver proof or program port is implied. Next compiler capability: supported variable-size instruction bytes and normal native lowering, with Unicode and logging semantics validated separately.
