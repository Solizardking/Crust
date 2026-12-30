# CV-08 synthetic ledger recovery

Run `bash scripts/mac_cv08.sh /path/to/venv/bin/python` with Python 3.12,
solders 0.29.0, Lean 4.36.0 and the sibling Agave 4.5.2 build. Override
LEAN_BIN or AGAVE_VALIDATOR for other paths. Results stay in a fresh
~/Crust-replays directory. To run the offline stage alone use
`python3 -m native.cv08 /path/to/new-directory` and compare stdout with
[reference.json](reference.json). Keep each database with its WAL files.

## What runs

16 synthetic pool accounts share one pinned Crust AMM ELF. An ordered
schedule applies 100 unsigned in-memory LiteSVM transactions per block.
Quantities are multiples of 1,000 to stay within CV-07's exact-fee domain.
One in five minimum-output checks rejects. Each transaction must match the
reference error and the entire affected pool account. Fees, payer state,
validator internals and signature checks are outside the ledger.

SQLite WAL with synchronous FULL stores pool data and ordered event bytes in
one transaction per block. A second worker exits with code 73 after writing
transaction 50,050, inside block 501. A new process reopens the database,
checks the chain and account root, reconstructs the VM from the last committed
pool data, and resumes from block 500. This checks process interruption,
not disk failure or recovery of an Agave ledger.

The state digest binds the ELF and ordered pool addresses and data.
The block chain hashes the previous commitment, height, rejection count,
event digest and state digest. Events encode the CV-07 input row, pool index,
error code and resulting bytes. Neither digest is a Solana bank hash.
The Lean adapter replays the same rows, checks the previous state for each
pool and compares all 1,000 ordered block transcripts. Scope is bounded
execution. The slippage policy belongs to the adapter. See [CV-07](../cv07/README.md).

## Agave sample

The Mac script seeds 100 separate genesis accounts from recovered block
records, choosing offset n in block 10n+1 for n from 0 through 99.
It rechecks the pinned chain, ELF and initial bytes, then compares successful
states and rejection errors via unsigned loopback simulation. Agave rejection
state and continuous block replay remain unchecked. The Linux reference
excludes stock Agave. The wrapper records those results in agave.json.

The receipt is runtime evidence only. It is outside the program-proof
passport schema. No public deployment, voting or production readiness claim.
