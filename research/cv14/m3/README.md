# CV-14 M3: the bank runs a Crust program

The local bank can now run compiled Crust programs itself, as `crust/local-bank/v3`. [`sbpf.py`](sbpf.py) is a small interpreter written for this. It shares no code with LiteSVM, Agave or the prover's model of sBPF.

This is not a validator. It covers a small part of what Solana programs can do.

## Run it

From the repository root, with the packages in `native/requirements-install.lock`:

```sh
PYTHONPATH=.:sdk/python python -B -m unittest research.cv14.m3.test_bank
PYTHONPATH=.:sdk/python python -B -m research.cv14.m3.replay > /tmp/cv14-m3.json
cmp research/cv14/m3/receipt.json /tmp/cv14-m3.json
```

This takes about 10 seconds and needs no Agave. To compare with Agave itself, use the `solana-test-validator` from the official 4.5.2 release ([digests](../../../native/AGAVE-4.5.2.md)):

```sh
PYTHONPATH=.:sdk/python python -B -m research.cv14.m3.agave --validator PATH --output NEW_FOLDER > /tmp/agave.json
```

It starts a new local chain on 127.0.0.1 and simulates unsigned transactions there. On another build, only `validator_sha256` should differ from [`agave-receipt.json`](agave-receipt.json).

## What runs

| | Supported | Stops the run |
| --- | --- | --- |
| Program file | SBPF v3 with one code segment | Any other header or layout |
| Instructions | Loads, stores, 64-bit constants, 64-bit add, move and register subtract, unsigned 64-bit jumps, exit | All others, including calls and syscalls |
| Memory | The program's input. Writes only to the data of writable accounts it owns | Stack, heap, and any other read or write |
| Results | 0, or an error code up to 32 bits | Larger results, and using all 200,000 units |

"Stops the run" means `Unsupported`: the bank does not change, and the transaction counts as neither successful nor failed. Agave would report many of these as failed transactions. The bank does not guess.

## Evidence

The same 462 transactions run in the bank and in Agave 4.5.2, and match:

- 42 named cases of the [CV-11 stock program](../../cv11/bin.crust): moves, limits, wrong accounts, marks, sizes and signers, account creation, and rollback together with transfers.
- 60 random programs, two runs each. These reach instructions and values that the stock program does not use.
- A series of 300 mixed transactions. For Agave, each step starts from the bank's own state.

| Compared with Agave | When |
| --- | --- |
| Status, error, fee, compute units, lamports of every account | All 462 |
| Data, owner and executable of every account | The 277 that succeed. Agave does not return them for the others |

LiteSVM runs the same transactions with complete accounts compared after every one, also after failures, and runs the series without a break ([`receipt.json`](receipt.json)). A bank restored from a snapshot after 150 steps ends in the same state.

The tests put mistakes into the interpreter, such as an inverted jump or a wrong store size, and check that the cases notice each one.

## Changed files of M1 and M2

`m1/bank.py` got two places where this bank differs, and `m2/agave.py` can now load programs. The M1 and M2 receipts have new source hashes for that reason. Everything else in them is unchanged.

## Not shown

- Syscalls, calls to other programs, the stack and heap, and compute budget instructions.
- Consecutive blocks in Agave, which need signed transactions.
- Signatures, blockhash age, duplicates and `rent_epoch`, as in [M1](../m1/README.md).
- An independent review. The bank and the tests have the same author.
