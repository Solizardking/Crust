# CV-14 M4: consecutive blocks, compared with Agave's own bank

The local bank now replays blocks in order, as `crust/local-bank/v4`. It keeps the recent blockhashes, refuses repeated transactions and pays the leader. The same blocks run in the bank of Agave 4.5.2 ([source](https://github.com/anza-xyz/agave)), and both agree after every block.

This is not a validator, and signatures are not checked. It covers the first gate of [#1087](https://github.com/Solizardking/Crust/issues/1087).

## Run it

From the repository root, with the packages in `native/requirements-install.lock`:

```sh
PYTHONPATH=.:sdk/python python -B -m unittest research.cv14.m4.test_blocks
```

This takes about 15 seconds and needs no Agave. [`receipt.json`](receipt.json) holds one hash over every outcome, account and total that Agave answered, and the tests check the local bank against it.

To run Agave as well, build the small program in [`agave`](agave/src/main.rs) with Rust 1.99.1. It links the published `solana-runtime` 4.5.2, and `Cargo.lock` fixes every package:

```sh
cargo +1.99.1 build --release --locked --manifest-path research/cv14/m4/agave/Cargo.toml --target-dir /tmp/cv14-m4
PYTHONPATH=.:sdk/python python -B -m research.cv14.m4.replay --agave /tmp/cv14-m4/release/crust-cv14-m4-agave > /tmp/cv14-m4.json
diff research/cv14/m4/receipt.json /tmp/cv14-m4.json
```

Only `platform` may differ. The program runs in memory: no network, keys, votes or signatures.

## Evidence

The ledger has 340 consecutive blocks with 930 transactions: all cases of M1 to M3, their two mixed series at the same time, and 22 cases for blockhashes, repeats and the leader.

| Compared with Agave | When |
| --- | --- |
| Status, error, fee and compute units | Every transaction |
| Complete accounts that the block names, and the leader | After every block, 3,266 in total |
| Sum of all lamports | After every block |
| All 1,177 accounts | At the end |

- **Same input, same state.** Two runs of Agave give the same bank hash for every block. So does a third run with only the 920 transactions that belong in a block. The local bank's digests are the same in both cases too.
- **Restart.** A replay restored after block 1, 155 or 200 reaches the same state after every later block. So does a process killed with SIGKILL, from the last block that it saved.
- **Wrong banks are noticed.** The tests change one rule at a time, such as an age limit of 149 or 151 blocks, and check that the result no longer matches Agave.

## Discrepancies found

| Finding | What we do |
| --- | --- |
| A transaction whose payer cannot pay changes nothing in M1 to M3 and counts as rejected. In a block, Agave accepts it, charges nothing, counts its full unit limit and refuses a repeat (SIMD-0290). A leader leaves it out. Simulation, which M2 and M3 used, does not show this | M4 follows Agave's replay. M1 to M3 and their receipts are unchanged |
| Agave's total rises by 143,487,360 lamports in block 1, the rent of the SlotHashes sysvar | The comparison counts that account separately. The local bank has no sysvars |

## Not shown

- Signatures. The Agave program takes them as valid, as the local bank does.
- Agave's bank hash. We only use it to compare runs of Agave with each other. The local digest is our own.
- Proof of history. The blockhashes are made up, and each slot has a block.
- Durable nonces, versioned messages, compute budget and priority fees, sysvars, epoch changes, rewards, and other leaders than one wallet. Limits of [M1](../m1/README.md) and [M3](../m3/README.md) still apply.
- Networking, fork choice, votes and consensus.
- An independent review. The bank, the Agave program and the tests have the same author.
