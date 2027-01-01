# The validator: what was compared, and what blocks the next step

**GO for repeating it on your machine. NO-GO for a node on a public network. NO-GO for any vote.**

## What ran beside Agave 4.5.2

| | Inputs | Compared | Different | What kind of evidence |
|---|---|---:|---:|---|
| [A private chain](https://github.com/Solizardking/Crust/blob/main/research/cv17/block-replay-receipt.json), on main | 68 blocks of a private Agave node | 168 transactions, 30 of 30 tracked accounts | 0 | local replay |
| [Ends of epochs](https://github.com/Solizardking/Crust/pull/1437) | 1,414 made-up blocks, 22 ends of an epoch | 2,182 transactions, 46,973 changed accounts, every bank hash | 0 | made up, in memory |
| [Two hash calls](https://github.com/Solizardking/Crust/pull/1439) | 116 named cases, 600 random programs | 716 transactions, 1,447 accounts | 0 | made up, in memory |
| [Old token, account and memo programs](https://github.com/Solizardking/Crust/pull/1441) | made-up accounts, the real program files | 1,777 transactions, 1,106 accounts | 0 | made up, in memory |
| [What Devnet uses](https://github.com/Solizardking/Crust/pull/1441) | 485 public transactions of 40 blocks | **none was run** | | a count: 293 need only parts we have, 192 need more |

Zero differences here is not the same as "runs like Agave". A case that we do not support is refused and counted, never passed. Checking signatures is not part of these comparisons.

**The three drafts fit together.** They were written apart from each other. Merged on top of main `1b43b79427ae` without a conflict (tree `1811e501c044`), all 112 tests of CV-17 pass. With the token program files of the crate solana-program-binaries 4.5.1 present, none is skipped.

## What a transaction on Devnet needs and we do not have

Each of the 192 needs at least one of these 19 parts. The order is the one that opens the most transactions soonest.

| Build next | Needed by | Devnet sample that could then run, of 485 |
|---|---:|---:|
| Version 1 messages | 74 | 346 |
| Curve point check | 53 | 363 |
| Curve addition | 25 | 374 |
| Loader for programs that can change | 8 | 382 |
| A larger heap | 7 | 389 |
| The account with recent slot hashes | 7 | 395 |
| 13 more, among them secp256k1 recovery and the Instructions account | | 485 |

"Could run" means that no part is missing. It does not mean the result would be right: that needs the accounts from before the block.

## Agreement is a separate thing

| | What exists | What it does not show |
|---|---|---|
| Afterglow, [#1407](https://github.com/Solizardking/Crust/pull/1407) and [#1422](https://github.com/Solizardking/Crust/pull/1422) | a Lean proof that two conflicting blocks cannot both be final while less than 20% of the stake is faulty, in a model; a checker for certificates | that blocks keep coming; that the stakes are the right ones |
| Votor on private networks, [#1423](https://github.com/Solizardking/Crust/pull/1423) and [#1424](https://github.com/Solizardking/Crust/pull/1424) | certificates of unchanged Agave validators on one machine | anything about a public network. **No Crust validator took part** |
| A server that says "finalized" | an observation | a proof of it |

## Before a node that only watches a test network

1. A public snapshot goes into the bank and gives the published bank hash. Today no reader for it is in the bank.
2. The 19 parts above, each beside Agave.
3. Blocks arrive from the network itself, not from an RPC server.
4. It stays in step for days, and every difference stops it.
5. Somebody else repeats it. The owner agrees to the machine and its cost.

## Before any vote

All of the above, then: certificates checked with the stakes of their epoch, a vote record that survives a crash, an outside review, and a separate decision of the owner. **Nothing here prepares or sends a vote.**

## Not run

ARM64, hosted checks, a repeat by somebody else, and any public block with its real accounts.
