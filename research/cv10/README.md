# CV-10 M0: explicit local database rollback and deterministic commitments

The first separate slice for #1059. This is an offline SQLite stock-bin
bookkeeping executable with fictional records only. It is not a Solana
validator, transaction engine or wire protocol. The ordinary deterministic
reference is separately implemented integer arithmetic in the same harness.

100 blocks, 2,000 ordinary records, 12 bins; all 100 per-block state hashes
agree. Stop cleanly at block 50, explicitly perform an ordinary local database
transaction then roll it back, compare complete before/after bin state and
checkpoint, reopen and finish. Both complete runs match the reference.
This is a database rollback rehearsal, **not** executed Solana instruction
rollback or crash recovery. CV-08 is separate prior crash evidence.

From the repository root (standard-library Python):

    python3 -B -m unittest research.cv10.test_replay -q
    python3 -B -m research.cv10.replay

Compare stdout to the pinned receipt. No network, wallets, signing, real funds,
execution of Solana programs, proof or independent third-party reviewer are
claimed. Remaining CV-10 work: integrate with local executable and native
Crust/Lean model, independently sourced ordinary Agave reference state,
explicit instruction rollback on owned local fixtures, forced interruption and
independent replay. Runtime evidence belongs in the Proof Directory, not a
program proof passport.
