# CV-17: the programs that Devnet still runs in the old format

**No node, no votes.** This is a bank in Python that runs made-up transactions, and a count over real ones.

Of 485 real Devnet transactions, **293 now lack nothing but the accounts from before their block**. It was 171 before this step. None of them was run: a block does not hold those accounts, and we have no
public snapshot yet (see [NON-VOTING-PLAN.md](NON-VOTING-PLAN.md)).

## What is new

- **Old program files.** Agave takes two machine numbers in the header of a v0 file, 247 and 263. This bank took only the first. SPL Token carries the second.
- **`sol_get_last_restart_slot`.** One small system call that 125 of the 485 transactions needed. Now 24 of 44.
- **The 26 errors that Solana's programs share**, such as "invalid argument" or "uninitialized account". Until now the bank stopped at the first one.
- **v0 files of the upgradeable loader**, next to those of the older one.

All of it is in [`old_programs.py`](old_programs.py), as a bank of its own. Of the older files only `sbpf_v0.py` changed, in the check of that number. No older receipt changed.

## The same as Agave

[`old_programs_reference.py`](old_programs_reference.py) runs 1,777 transactions here and in the bank of Agave 4.5.2: made-up wallets open accounts, mint, send, burn, freeze, permit, close and write memos, sometimes with the
wrong owner or too much. 858 of them fail, as they should. **Error, fee, compute units, 1,106 compared accounts and the total of all lamports are the same in all of them.** 9 wrong rules were put in, one at a time, and each was noticed.

| Program | File from Anza's package `solana-program-binaries` 4.5.1 | On Devnet |
|---|---|---|
| SPL Token | `spl_p_token-1.0.0.so` | the same bytes |
| Associated token account | `spl_associated_token_account-1.1.1.so` | another build |
| Memo | `spl_memo-3.0.0.so` | the same bytes |

The files are Apache-2.0 and are not copied into this repository.

## What is missing for real transactions

[`coverage.py`](coverage.py) asks for each transaction, and for each program that another program calls, whether the bank has what it needs ([receipt](coverage-receipt.json), 40 blocks of January 1, 2027, 119 programs).
It looks at what is implemented. It does not say that the result would be right.

What to build next, always the piece that opens most transactions by itself:

| Build | Transactions that need it | Open after it |
|---|---:|---:|
| Version 1 messages | 74 | 346 |
| `sol_curve_validate_point` | 53 | 363 |
| `sol_curve_group_op` | 25 | 374 |
| The upgradeable loader as a program that is called | 8 | 382 |
| More heap than 32 KiB | 7 | 389 |
| The other 14 pieces | | 485 |

Two system calls of this list are ready in [#1439](https://github.com/Solizardking/Crust/pull/1439) and not counted here. `shadow.py` counts the older CV-16 bank, so its numbers are lower. Both stay.

## Run it

```bash
export PYTHONPATH=.:sdk/python SPL_PROGRAMS=PATH/TO/solana-program-binaries-4.5.1/src/programs
cargo +1.99.1 build --release --locked --manifest-path research/cv17/agave/Cargo.toml --bin old_programs
python -m research.cv17.old_programs_reference --agave research/cv17/agave/target/release/old_programs --programs "$SPL_PROGRAMS"
python -m unittest research.cv17.test_old_programs
python -m research.cv17.coverage --again research/cv17/coverage-receipt.json > new.json       # reads Devnet, about three minutes
```

Cargo downloads that package with the build. It is then in `~/.cargo/registry/src`.

## Not covered

Saving and restoring this bank, more than 32 KiB of heap, v0 programs beyond the three above, signatures, other machines than one x86-64 Linux. The programs in the count are those of today, which can differ from those in the block. No independent review yet.
