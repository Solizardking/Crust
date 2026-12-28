# CV-07 AMM replay

Poc/Amm.lean and LICENSE are unchanged MIT files from
[lean-solana-client](https://github.com/Solizardking/lean-solana-client/tree/01de75c4e38da754983e1436c971552eda28b238).
Replay.lean calls Poc.Amm.swap and adds a minimum-output guard with error 6000.
The guard is harness policy. No claim about Lean client networking or consensus.

Run from the Crust root with Python 3.12, solders 0.29.0 and Lean 4.36.0.

```sh
python3 -m native.cv07 > /tmp/cv07-local.json
diff -u research/cv07/reference.json /tmp/cv07-local.json
python3 -m unittest discover -s tests -p test_cv07.py
```

For the third runtime, use bash scripts/mac_cv07.sh /path/to/venv/bin/python.
It expects the existing sibling agave-4.5.2 source build or AGAVE_VALIDATOR.
With no matching Lean binary, the script compares against the checked-in
reference only. It records this choice. No dependencies are installed.
A successful agave.json contains a cv07 section separate from the legacy
canary and four-program controls.

Each row resets to reserves 500000 and 750000. The first 10000 cases
cover both directions and amounts 1000 through 2500000 in steps of 1000.
Minimum output is either the Crust reference quote or one higher. Both
fee rules are exact on that domain. Of these, 5000 reject. For a separate
1000 probes the minimum is zero and amounts span 1001 through 2001,
excluding 2000. Crust subtracts floor(amount * 3 / 1000). Lean retains
floor(amount * 997 / 1000). In 831 probes the resulting pool differs.
For input 1001 in the first direction the outputs are 1494 and 1492.
Neither implementation was changed to force agreement.

The corpus digest covers ordered ASCII lines of row number, reserves,
direction (0 for X input), amount and minimum separated by spaces with LF.
Commitments append to each row the little-endian u64 status and, on
success only, the 24-byte pool. Rejection state is checked locally in
LiteSVM. Agave checks error codes only on rejection. Its complete
commitment must match Crust, while the common prefix also matches Lean.
These are independent fixture simulations, not bank hashes, persistent
ledger recovery, deployment or a proof of general equivalence.

## Owner Mac replay at a725774e5

The [console summary](mac-agave-summary.json) reports a fresh Lean and
LiteSVM reference match and an Agave 4.5.2 peak of 74 CU for this corpus.
The common commitment agrees across all three paths for 10,000 cases.
The full 11,000-case commitment agrees between the two Crust ELF runtimes.
The 831 Lean rounding differences remain. The transcript omits the full
validator log and binary digest. It gives no evidence of Agave rollback.
