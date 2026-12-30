# M21: read-only historical receiver layout and runtime clock gate

Stacked on M20 (#1209), this is a local research canary using the unchanged M18 134-byte historical SOL/USD account. This is **not** a production oracle or a Percolator update. Fixture seed ownership is imposed by the lab; the original receiver write and provider signatures are not independently authenticated.

The adapter reads one read-only, non-executable account from SVM runtime metadata, verifies the fixed original receiver and sponsored SOL/USD account identities, Full variant, feed ID, signed exponent -8, and reads price, confidence and publish time at their Borsh offsets without assuming alignment. Instruction data must be empty. Runtime Clock is the only time source; a nonzero syscall result is refused and no fallback exists. The Crust pure policy is lowered through the existing Kernel (price/error only; no state writes). The price bound and confidence policy keep integer arithmetic bounded. E6 displayed in the receipt is independently calculated from the captured mantissa, not an on-chain price output.

## Reproduce locally

Use compiler/verify at pinned Crust commit 5a90d3a2ef8de8114c52ff8b432953680f492bb6 with this M21 directory and its sibling M18 directory available. Python Solders 0.29.0, Z3 5.5.0:

    PYTHONPATH=. python /path/to/m21/replay.py
    PYTHONPATH=. python /path/to/m21/prove_clock_suffix.py

The same host repeated both scripts byte-identically. The 2,400-byte ELF was simulated unsigned on isolated LiteSVM with the exact M18 fixture hash, independently decoded values and historical Clock timestamps. All 33 expected age decisions matched, ages 0–30 accepted, -1 and 31 refused; successful cases consumed 394 CU. The account stayed unchanged.

The proof script symbolically checks the exact ELF suffix immediately after the Clock syscall with arbitrary 64-bit syscall result and timestamp, captured mantissa/confidence/publish time and successful prelude as fixed assumptions. All five feasible exits have UNSAT disagreement with the independent capture-specific predicate. This proves only the modeled suffix's acceptance equivalence, including refusal on nonzero syscall result; does not verify the syscall implementation, the adapter prelude, or arbitrary feeds. An unavailable Clock was not injected into LiteSVM. No full-adapter byte proof, account-authenticity proof, transport/signature replay, market settlement, public-network access, deployment or funds.

## Further gate

Independently review entire parser and account-serialization correspondence, then physically replay this exact ELF on pinned Agave in isolation; only after that separate signature/authentication and Devnet qualification. 
