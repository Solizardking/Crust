# M1, second half: Crust comes to the same 60 state hashes

**This says that Crust gets the right answers, not that it is fast.** Crust's own code read Fang's 60 synthetic blocks, checked every signature, ran every swap in order, and got the state hash that stock Agave 4.5.1 got, after each block.

| | |
|---|---|
| State hash and compute units | the same as Agave for 60 of 60 blocks, 852,864,580 units |
| Swaps | 1,050,000 executed in Crust, none failed |
| Signatures of traders | 1,050,000 of 1,050,000 checked |
| Certificates of validators | 182 of 182 checked, each signed by 9 to 631 validators |
| Accounts | 57,850 of 57,850 hold what the formula says |
| Planted mistakes | 13 of 13 refused |

Everything is in [the receipt](receipts/m1-crust-small-x86_64.json), which [`crust_receipt.py`](crust_receipt.py) takes from the run and from Agave's rows in [M1-AGAVE.md](M1-AGAVE.md). It is author-reported: nobody else has run it yet.

## What runs

| File | What it does |
|---|---|
| [`crust_corpus.py`](crust_corpus.py) | reads accounts and blocks, checks the chain of entry hashes and the signatures (Ed25519 from Solders, as in Crust's signature gate) |
| [`crust_engine.py`](crust_engine.py) | runs the swaps in the bank and the two sBPF interpreters of CV-16 and CV-17 |
| [`crust_state.py`](crust_state.py) | the rest of a block: fees, votes and their credits, the clock, the lists of slots and blockhashes, and the state hash |
| [`crust_bls.py`](crust_bls.py) | checks the BLS certificates, in plain Python |
| [`crust_replay.py`](crust_replay.py) | puts it together, on several processes |

No other engine takes part. The hashes and units that the blocks and the index claim are only compared at the end.

Two things were new to the CV-16 and CV-17 interpreters. Register 2 now starts with the address of the instruction data, as on mainnet since SIMD-0321, and a program account is the real one of the upgradeable loader. Earlier evidence names those files by their hash, so they are unchanged; the difference is in `crust_engine.py`.

Two full runs failed first, and one block alone would have shown neither:

- At the second block, the hash was another one. Agave writes a price of a signature into the list of recent blockhashes that moves with the traffic of the block before, while the fee stays at 5,000 lamports. Crust had 5,000 in both places.
- At block 32 the replay stopped itself: that leader takes its fees on its own vote account, which Crust did not know yet.

## What it does not say

- **No speed.** This is Python, made to be right. It took 312 s on 4 shared processors, and Agave about 34 s. A race needs the compiled route of M2 and M3, so the receipt says `comparable: false`.
- It is one synthetic window: two programs, no failed transaction, no end of an epoch. They are not trades of Nasdaq, and this is no replay of mainnet.
- It is no validator: no network, no votes, no choice between forks.
- Not checked: the shreds, so the block identifiers in headers and certificates are taken as they are; whether a swap was already in a block before the window; the limits of a block; and the leader schedule, because the index of the corpus names the leaders.
- An account that the corpus does not list counts as one that does not exist.
- Workers take whole markets. After the run, no account that one of them wrote may have been named by another one, so the result is that of one run in order. For the first two blocks that was compared with one process.
- The rules of `crust_state.py` were ported by hand from the source of Agave 4.5.1. The same hashes show that they agree on these blocks, not everywhere.
- Not done: ARM64, hosted checks, a reviewer, the whole day.

## Again

Make the corpus and `logs/rows.txt` first, as M1-AGAVE.md says. Then, with Python 3.13, `solders` 0.29.0, `blake3` 1.0.8 and `zstandard` 0.26.0, from the root of this repository:

```sh
D=benchmarks/fang-challenge
python3 -m unittest $D/test_crust_replay.py
python3 $D/crust_replay.py /dev/shm/fang-m1/small --out replay.json
python3 $D/crust_mistakes.py /dev/shm/fang-m1/small /dev/shm --out mistakes.json
python3 $D/crust_receipt.py --upstream rattlesnake --corpus /dev/shm/fang-m1/small --agave logs/rows.txt --replay replay.json --mistakes mistakes.json
```

The replay needs less than 1.5 GB of memory.

The blocks and the programs in them are by Bastian Milan and the Rattlesnake authors, Apache-2.0. None of their files is copied here, and they have no part in this.
