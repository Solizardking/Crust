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

Most transactions need more than one. Of the 99 programs, 63 are v3 and 36 are v0. The system calls to build next are `abort` (82 programs), `sol_get_rent_sysvar` (69), `sol_get_clock_sysvar` (66) and `sol_panic_` (44).

**The next limit is data.** A block says how many lamports each account had, not its data or owner. To run a program, the node needs the state from before the block, so from a snapshot. That is the step after the list above.

[devnet-manifest.json](devnet-manifest.json) lists every gate before a non-voting node and before voting. There is no command yet that starts a Crust validator on Devnet.

## Program files

`sbpf.load` refused every v3 file that the platform tools link, because they have one more, empty program header. The loader of solana-sbpf 0.27.0 reads only the first one or two headers and ignores later ones and the file type. `load` now does the same, and nothing else changed. `loader_reference.py` compares the two on 34,893 files, one of them the real 1,354,568-byte Percolator program and most of them with changed headers: **no difference**, 14,865 accepted and 20,028 refused. The unit tests and Agave comparisons of CV-16 still pass.

## Run it

```bash
export PYTHONPATH=.:sdk/python
python -m unittest research.cv17.test_cv17                    # no network
python -m research.cv17.shadow --blocks 40 > new.json         # reads Devnet, about three minutes
cargo build --release --locked --manifest-path research/cv17/loader/Cargo.toml
python -m research.cv17.loader_reference --loader research/cv17/loader/target/release/crust-cv17-loader
```

## What is still trusted

- The server, for which blocks are final and for the balances before each transaction. Signatures are the observer's job and are not checked here.
- Accounts of System transfers count as plain wallets. If one is not, the result differs, and that would show as a difference.
- Programs are read as they are now, not as they were in the block.
- The rent of 2,575 lamports for each byte is asked from the server.

40 blocks are a sample, not all of Devnet. No independent review yet.
