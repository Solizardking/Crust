# CV-06 offline reference replay

Run `bash scripts/mac_cv06.sh /absolute/path/to/venv/bin/python` using Python
3.12 and solders 0.29.0. The helper writes new files under ~/Crust-replays and
diffs both JSON outputs against the Linux reference receipts here. It does
not install packages, start a network validator or contact RPC.

Each of 2,000 seeded rounds exercises five Crust ELFs under LiteSVM with
signature checks and transaction history disabled. Transactions use blank
signatures, synthetic accounts and in-memory execution. No keys are used.
Counts refer to scheduled cases, not unique inputs. The second run uses two
new processes with a midpoint checkpoint. Only the counter account, case
position, running totals and digest persist. Other fixtures reset. A digest
commits to instructions, expected statuses, CU and checked account images
after comparison. Counts and ELF digests must also match.

Nine original rejection controls and one deliberate post-CPI failure check
the full supplied instruction accounts before and after failure. The fee
payer is excluded. The nested token program must log success in the last
control. These are LiteSVM observations, not Agave rollback receipts.

Separately the bundled SPL Token and Token-2022 programs each exercise two
ATA creations, two idempotent repeats, a checked transfer and an overdraft.
Account hashes refer to program accounts, not independently verified ELF
hashes. These checks do not establish CTC1 compatibility or general extension
support. No program rankings are inferred.

This is a reference harness. Independent validator startup, ledger recovery,
networking, consensus, authorization and public devnet remain outside scope.
