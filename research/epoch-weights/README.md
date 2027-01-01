# Epoch-weight research: M0

Inspired by the public [Blueshift Epoch Stakes documentation](https://github.com/blueshift-gg/epoch-stakes-program/blob/a14dd59be23ca8c1610836f0a4c4910ffab7b1e6/README.md). Independent educational fixture; no affiliation, not a port of the program.

Crust revision: cf9626d503fff5680ea57e2600709b99e3bf6da9. Python environment with Z3 5.5.0 and solders 0.29.0.

From the Crust checkout root:

    ./crust program research/epoch-weights/epoch_weights.crust --out-dir /tmp/epoch-weight-build
    PYTHONPATH="$PWD:$PWD/sdk/python" python research/epoch-weights/replay.py

9/9 scoped rules proved on a 952-byte ELF. Five ordinary local cases matched expected fictional weights, initialization 192 CU and each increment 59 CU. The ELF SHA-256 and exact state receipts are recorded. This is not an epoch-stakes update benchmark; no comparison to Blueshift's reported 110k CU is valid yet. No stake syscall, account decoding, sorting, unique addresses, consensus, custody, rewards, live network or deployment, or protocol-level proof.

## Proposed independent bounty track (not funded or activated)
- BS-01: read-only synthetic snapshot encoding/decoding compatibility, pinned public specification and reproducible fixtures. Proposed 0.25 SOL.
- BS-02: independent mathematical model of fictional weighted summaries and thresholds, including proof scope and receipts. Proposed 0.25 SOL.
- BS-03: matched local performance methodology, equivalent inputs and outcomes, compiler/runtime pins and exact benchmark boundaries. Proposed 0.25 SOL. No external targets, live publishing or signing.

One active slot per contributor, no duplicate claims; owner approval and registration required before activation. No affiliation or upstream endorsement implied.
