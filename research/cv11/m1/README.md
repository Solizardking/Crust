# CV-11 M1: Lean and optional local Agave reference

Run against the same 1,056-byte fictional inventory ELF and ordered CV-10 corpus.
The independent Lean model uses Nat with u64 bounds; its conservation theorem is
kernel checked. The harness checks all 2,000 ordinary two-account transitions,
all 100 block-level reference commitments and unchanged other accounts.
The Lean comparison is bounded execution, not full source/ELF refinement.

    PYTHONPATH=.:sdk/python python -B -m research.cv11.m1.compare > /tmp/cv11-lean.json
    cmp research/cv11/m1/receipt.json /tmp/cv11-lean.json

The optional Agave script creates a fresh local, loopback-only test validator,
with 100 pairs of fictional genesis account snapshots; it checks exact ELF
readback and both resulting account data fields per ordinary unsigned simulation.
No user wallet, network transaction or persistent Agave chain is used. Requires
an existing Agave 4.5.2 build and sufficient disk space; port 18999 must be free.
The new evidence folder must not already exist. Agave results are **pending**.

    PYTHONPATH=.:sdk/python python -B -m research.cv11.m1.agave \
      --validator ../agave-4.5.2/target/release/solana-test-validator \
      --output "$HOME/Crust-replays/cv11-m1-local-agave"

No claim of continuous Agave execution, consensus, whole-bank rollback, devnet
or mainnet readiness. The next gate is a native host executor with independent
persistent replay and authentic block ingestion.
