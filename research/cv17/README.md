# CV-17: real Devnet transactions in the Crust bank

This is the first step from the [observer](https://observer.crust.trade) to a node that executes. The observer checks signatures and sums. `shadow.py` takes finalized Devnet blocks, works out each fee, runs the transactions that the [CV-16](../cv16/README.md) bank supports, and compares the result with Devnet. **What the bank cannot run is counted with every reason. No other engine runs in its place.**

It reads a public server slowly. It holds no key, signs nothing, sends nothing and does not vote. **It is not a validator.** Devnet voting stays **NO-GO**.

## What it found on December 30, 2026

40 finalized blocks, 200 slots apart, on Agave 4.5.2 ([receipt.json](receipt.json)):

| | Transactions |
|---|---:|
| In the blocks | 521 |
| Fee is the one that Devnet charged | **521** |
| Run in the Crust bank, with the same error, units and balances | **1** |
| Run with another result | 0 |
| Not supported yet | 520 |

One is very few. The value of this step is the list of what is missing:

| Missing | Transactions that need it |
|---|---:|
| System calls that the interpreter does not have, in v3 programs | 395 |
| Compute Budget instructions ([#1222](https://github.com/Solizardking/Crust/pull/1222) starts on them) | 233 |
| Version 1 messages | 149 |
| Programs in the old sBPF v0 format | 139 |
| Version 0 messages | 50 |
| Account data, for programs that could run. A block does not hold it | 28 |
| Signature check programs | 25 |
| Lookup tables | 14 |
| Other built-in programs | 6 |

Most transactions need more than one. Of the 99 programs, 63 are v3 and 36 are v0. The system calls that most programs lacked were `abort` (82 programs), `sol_get_rent_sysvar` (69), `sol_get_clock_sysvar` (66) and `sol_panic_` (44). [They run now](#clock-rent-and-giving-up).

**The next limit is data.** A block says how many lamports each account had, not its data or owner. To run a program, the node needs the state from before the block, so from a snapshot. That is the step after the list above.

[devnet-manifest.json](devnet-manifest.json) lists every gate before a non-voting node and before voting. There is no command yet that starts a Crust validator on Devnet.

## Clock, Rent and giving up

The first four of these calls now run: `abort`, `sol_panic_`, `sol_get_clock_sysvar` and `sol_get_rent_sysvar` ([sysvars.py](../cv16/sysvars.py)).

Clock and Rent are accounts of the runtime. **The bank takes them from its own state at the start of a block. A transaction cannot bring its own**, and a bank without them refuses a program that asks. Whoever runs the bank sets them, so they are as good as that state. This bank does not work out the time from votes, as a validator does.

`clock_reference.py` runs 718 transactions in this bank and in Agave 4.5.2: 118 named cases and 600 of random programs, in 17 blocks that each have another clock. **Error, fee, compute units, account bytes and total lamports are the same in all of them** ([clock-receipt.json](clock-receipt.json)). 256 fail in both, for example because a program asks for the time at a bad address, or with one unit too few. In six cases a program calls another one that asks or gives up. Agave's own Clock and Rent accounts held the same bytes. `test_clock.py` changes 13 rules one by one, and each change is noticed.

On the same 40 Devnet blocks as before ([shadow-after-clock.json](shadow-after-clock.json)):

| | Before | Now |
|---|---:|---:|
| Transactions with a system call that is missing | 395 | 284 |
| Transactions whose programs could run, but for the data of their accounts | 28 | 111 |
| Run in the Crust bank with the same result | 1 | **1** |

So the number that runs has not changed. Without the accounts' data none of these can start. Next are `sol_get_sysvar` (17 programs) and return data (15 and 10).

lean-svm has a model of the same two calls in Lean. It refuses the same addresses in the input and at odd places. There is one difference: at address 0 it returns 1, while Agave 4.5.2 stops the program. This bank does what Agave does.

## Program files

`sbpf.load` refused every v3 file that the platform tools link, because they have one more, empty program header. The loader of solana-sbpf 0.27.0 reads only the first one or two headers and ignores later ones and the file type. `load` now does the same, and nothing else changed. `loader_reference.py` compares the two on 34,893 files, one of them the real 1,354,568-byte Percolator program and most of them with changed headers: **no difference**, 14,865 accepted and 20,028 refused. The unit tests and Agave comparisons of CV-16 still pass.

## Run it

```bash
export PYTHONPATH=.:sdk/python
python -m unittest research.cv17.test_cv17                    # no network
python -m research.cv17.shadow --blocks 40 > new.json         # reads Devnet, about three minutes
python -m unittest research.cv17.test_clock
cargo +1.99.1 build --release --locked --manifest-path research/cv17/agave/Cargo.toml
python -m research.cv17.clock_reference --agave research/cv17/agave/target/release/crust-cv17-agave
python -m research.cv17.shadow --again research/cv17/receipt.json > new.json       # the same blocks once more
cargo build --release --locked --manifest-path research/cv17/loader/Cargo.toml
python -m research.cv17.loader_reference --loader research/cv17/loader/target/release/crust-cv17-loader
```

## The hash of the whole bank

Crust computes the bank hash of all 68 blocks of a private Agave 4.5.2 node, and all are the same: [WHOLE-BANK.md](WHOLE-BANK.md). They also are when every block runs in a new process that starts from what the last one saved: [CLEAN-RESTART.md](CLEAN-RESTART.md). Those blocks are all in one epoch, and no program there reads the clock. For that there are four made-up chains: [CLOCK-EPOCHS.md](CLOCK-EPOCHS.md). Five more have the whole bank over the end of an epoch, with stake, rewards and fees: [EPOCH-BOUNDARY.md](EPOCH-BOUNDARY.md).

## What is still trusted

- The server, for which blocks are final and for the balances before each transaction. Signatures are the observer's job and are not checked here.
- Accounts of System transfers count as plain wallets. If one is not, the result differs, and that would show as a difference.
- Programs are read as they are now, not as they were in the block.
- The rent of 2,575 lamports for each byte is asked from the server.

40 blocks are a sample, not all of Devnet. No independent review yet.
