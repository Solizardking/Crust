# Afterglow v2: a final block, and the blocks before it

The [v1 receipt](../afterglow/README.md) shows that one block has a real finalization certificate. It says nothing about that block's ancestors. This folder adds that part. v1 and its evidence are unchanged.

In Alpenglow a block id is the root of a hash tree, and its last leaf holds the parent's slot and id. So a certificate for one block, with a few hashes per step, fixes the chain behind it. No RPC answer is believed.

| | |
|---|---|
| **Real blocks** | 105 block ids made again from raw shreds, all equal to the ids in the 105 certificates |
| **Longest chain** | block 105 back to block 1, 104 links, checked in 0.1 seconds |
| **Against Agave's own file** | 4,000 made-up blocks and 40,000 links: no difference |
| **Damaged receipts** | 836 of 836 refused |
| **Lean** | 21 theorems written here, no `sorry`, only Lean's three standard axioms. 10 of 10 weakened versions no longer prove |

One validator on one machine made the evidence. It shows that the format and the checks work on real bytes. It is not evidence of agreement between validators, and **public voting stays NO-GO**.

## What is proved

`CrustAncestry.checker_sound`: if the checker accepts the links from a block to a checkpoint, the block descends from that checkpoint. The only other way out is that a link contains an input that is different from an input of the true block and has the same first 20 bytes of SHA-256.

Agave keeps 20 bytes inside the tree, not 32. Someone who makes both blocks needs about 2^80 steps to find such a pair, not 2^128. That is a property of the protocol, and the theorem does not hide it.

The premise is that a block id is built by Agave's rule (`blockstore.rs:2091`). The reference program compares that rule with Agave's unchanged file. It is not proved about Agave's Rust code.

## Verdicts

`verified`, `refused` or `unavailable`. The last one has a code: `no-blocks`, `no-block`, `no-certificate` or `no-epoch-stake`. For v1's own capture the answer is `unavailable`, because it kept no blocks.

## Run it

From the root of the repository, on Linux or a Mac. It needs rustup, Lean 4.36.0 and Python 3.11, and writes only to the folder you name. About one minute on 4 cores:

```bash
sh research/afterglow-v2/replay.sh /tmp/afterglow-v2
```

It ends with `RESULT same as qualification.json`. Times and memory are in `report.txt` there. Ours are in [`logs/`](logs/). **Nobody has run it on a Mac or on ARM64 yet.**

[`STATUS.md`](STATUS.md) is the one-page status. [`TRUST.md`](TRUST.md) says what you trust, and what each layer shows.
