# What is ready, product by product

2027-01-02. **No product may be used with real money, and nothing may vote.** There is no single light for all of it, on purpose.

- **GO** for "try it locally" means that you can repeat it on your machine with made-up data. It does not mean safe.
- **HOLD**: something named below is missing first. The owner decides after that.
- **NO-GO**: do not do it, also not once.

**No product was reviewed as a whole by somebody outside.** Two parts were checked by others, and their rows say who and what. Hosted checks did not run, because the GitHub account is locked over billing. A matching hash says that a receipt is unchanged, not that it is right.

```bash
python3 release/matrix/matrix.py check      # recomputes each sha256 from git; fetches the drafts it needs
```

Drafts move on. This asks GitHub whether a receipt has changed in its draft since then. A changed one is named, never taken over by itself:

```bash
python3 release/matrix/matrix.py heads
```

Four short demos in a row, each from its exact commit, in about two minutes, one of them for the last demo. They only read, and use no wallet:

```bash
sh release/matrix/demo.sh /tmp/crust-demo
```

More: [in which order the drafts fit together](merge-order.md), [the validator](validator.md) and [the two speedups](speedups/README.md).

This page is written from `matrix.json`. Change that, then run `write`.

| | Try it locally | Test network | Real money or votes | What is missing |
|---|---|---|---|---|
| Percolator: money in and out | GO | HOLD | **NO-GO** | No second source that is fresh enough, no outside review of risk |
| Prices | GO | HOLD | **NO-GO** | Two sources together are fresh too rarely. The right to use a faster one is unknown |
| Validator: transactions and bank | GO | NO-GO | **NO-GO** | No reader for a public snapshot in the bank, 19 missing parts of the runtime |
| Validator: agreement and votes | GO | NO-GO | **NO-GO** | No certificate of a public network checked with the stakes of its epoch, no outside review |
| Lean client, observer and crustDAS | GO | HOLD | **NO-GO** | One server, and no certificate with stakes |
| Compiler and prover | GO | HOLD | **NO-GO** | DCO and a review of [#1263](https://github.com/Solizardking/Crust/pull/1263) and [#1313](https://github.com/Solizardking/Crust/pull/1313) |
| Program catalog | GO | HOLD | **NO-GO** | No security review. 53 checks of older programs have no rule about them, and 6 programs never ran beside a separate book |
| Swap pool | GO | HOLD | **NO-GO** | The pool on Devnet is not the harder version of [#1310](https://github.com/Solizardking/Crust/pull/1310). No outside review |
| Terminal | GO | HOLD | **NO-GO** | Not tried in Firefox, Safari, on a phone or with a screen reader |
| Crust402 | GO | NO-GO | **NO-GO** | No payer's tool signs exactly the message of an invoice, and nothing survives a crash yet |
| Proof Passport and card | GO | HOLD | **HOLD** | A passport is not an audit. 22 of 23 green words on /evidence are not backed by a repeat of somebody else |
| Agent tools and Studio | GO | HOLD | **NO-GO** | Some status words in the code are older than the work |
| Software Factory and Foundry | GO | HOLD | **NO-GO** | Nobody else has repeated these exact files. No security review |

### Percolator: money in and out

| | |
|---|---|
| Proved | Lean: no way of cutting a settlement into steps makes money, on upstream's own model of its engine, if its code keeps three contracts. Not a proof about the compiled program. Two small files of our own, the price part with 10^6 and with 10^21, are proved in Lean down to their bytes. They are not upstream's |
| Run here | Compiled files for M27 (old and new) and upstream, in LiteSVM: 240 whole markets on each of two files, 720 runs with fees and funding, 1,080 runs of settlement. 0 different. The 720 runs are 480 different stories. In [#1459](https://github.com/Solizardking/Crust/pull/1459), nine kinds of market: five settlements fit in one transaction on all of them, ten fail on two. The two small files: 1,593 and 2,025 calls, 0 different |
| On a network | One Devnet market with test tokens. It moves only the price: no trader has settled there |
| Checked by somebody else | GalleylaCryptoCurrancy checked the recorded files and sums of [#1440](https://github.com/Solizardking/Crust/pull/1440), in an earlier version with the same counts: [review](https://github.com/Solizardking/Crust/pull/1440#issuecomment-8283325766). They did not run it, and offered to |
| Next | Somebody else repeats [#1440](https://github.com/Solizardking/Crust/pull/1440), [#1445](https://github.com/Solizardking/Crust/pull/1445) and [#1459](https://github.com/Solizardking/Crust/pull/1459) on ARM64 |
| Receipt, [#1438](https://github.com/Solizardking/Crust/pull/1438) | [`research/percolator-oracle/m32/receipt.json`](https://github.com/Solizardking/Crust/blob/d842e638d59614f8b9a090a63f8e1050168e50fc/research/percolator-oracle/m32/receipt.json) at `d842e638d596`, sha256 `f08c18560234d929…` |
| Receipt, [#1440](https://github.com/Solizardking/Crust/pull/1440) | [`research/percolator-oracle/m34/receipt.json`](https://github.com/Solizardking/Crust/blob/c9a5ed1630a5ddcf8e63659fb45a9786c3c6ba8c/research/percolator-oracle/m34/receipt.json) at `c9a5ed1630a5`, sha256 `61f841dfc6d1e9fe…` |
| Receipt, [#1445](https://github.com/Solizardking/Crust/pull/1445) | [`research/percolator-oracle/m35/receipt.json`](https://github.com/Solizardking/Crust/blob/cbb701a507f977fb724bddab002ea7dccaf0d212/research/percolator-oracle/m35/receipt.json) at `cbb701a507f9`, sha256 `bcbab94f42f77b4d…` |
| Receipt, [#1459](https://github.com/Solizardking/Crust/pull/1459) | [`research/percolator-oracle/m37/upstream.json`](https://github.com/Solizardking/Crust/blob/c808fe59751dc3a1c47107816a9316552f6dffc1/research/percolator-oracle/m37/upstream.json) at `c808fe59751d`, sha256 `6b4aed67c85bcfe6…` |
| Receipt, [#1459](https://github.com/Solizardking/Crust/pull/1459) | [`research/percolator-oracle/m37/workloads.json`](https://github.com/Solizardking/Crust/blob/c808fe59751dc3a1c47107816a9316552f6dffc1/research/percolator-oracle/m37/workloads.json) at `c808fe59751d`, sha256 `4c72774c79ceedd1…` |
| Receipt, [#1461](https://github.com/Solizardking/Crust/pull/1461) | [`research/percolator-oracle/m38/bytes.json`](https://github.com/Solizardking/Crust/blob/cfd44f4648487f89440eb40b21bde66380361afc/research/percolator-oracle/m38/bytes.json) at `cfd44f464848`, sha256 `56b946aa94f0f335…` |
| Receipt, [#1463](https://github.com/Solizardking/Crust/pull/1463) | [`research/percolator-oracle/m39/bytes.json`](https://github.com/Solizardking/Crust/blob/3b7e0c775abef7cf6d11f692cbc30e2c8d553953/research/percolator-oracle/m39/bytes.json) at `3b7e0c775abe`, sha256 `107db763f78d83e1…` |
| Receipt, [#1463](https://github.com/Solizardking/Crust/pull/1463) | [`research/percolator-oracle/m39/vm.json`](https://github.com/Solizardking/Crust/blob/3b7e0c775abef7cf6d11f692cbc30e2c8d553953/research/percolator-oracle/m39/vm.json) at `3b7e0c775abe`, sha256 `d9eb0a40883d3163…` |

### Prices

| | |
|---|---|
| Proved | The compiled gate beside its model, in the M30 receipt |
| Run here | One hour from one server: Pyth fresh in 132 of 240 readings, Chainlink in 36, both in 23 |
| On a network | A reading of 24 hours runs on the owner's Mac until 2027-01-02 19:07:56 UTC. It has no result before that. Its plan has the SHA-256 9678ad08d550… and is not in this repository yet. Two earlier tries here were cut off by a restart |
| Checked by somebody else | No record |
| Next | After 2 January 19:07:56 UTC the owner makes the receipt on the Mac, and the full day is read against the plan as it was written before. The owner asks two providers |
| Receipt, [#1444](https://github.com/Solizardking/Crust/pull/1444) | [`research/percolator-oracle/candidates/receipt.json`](https://github.com/Solizardking/Crust/blob/c4c27d86ef08ab6d0bfcf14e4f3676f2a10648a9/research/percolator-oracle/candidates/receipt.json) at `c4c27d86ef08`, sha256 `f4938db58352d309…` |
| Receipt, [#1355](https://github.com/Solizardking/Crust/pull/1355) | [`research/percolator-oracle/m30/gate/receipt.json`](https://github.com/Solizardking/Crust/blob/cd7f3afaeb7623b6f0f25c41f17cf2ee9bd1b089/research/percolator-oracle/m30/gate/receipt.json) at `cd7f3afaeb76`, sha256 `852aa68975e42685…` |

### Validator: transactions and bank

| | |
|---|---|
| Proved | None about the bank |
| Run here | Beside Agave 4.5.2 in memory: 1,414 blocks over 22 ends of an epoch, 716 and 1,777 transactions. 0 different, all from made-up accounts |
| On a network | None. Of 485 Devnet transactions, 293 use only parts we have; not one was run with its real accounts |
| Checked by somebody else | No record |
| Next | Version 1 messages, then the Instructions account, then snapshots (#1262) |
| Receipt, main | [`research/cv17/block-replay-receipt.json`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/research/cv17/block-replay-receipt.json) at `1b43b79427ae`, sha256 `d8890b380fe2f157…` |
| Receipt, [#1437](https://github.com/Solizardking/Crust/pull/1437) | [`research/cv17/epoch-boundary-receipt.json`](https://github.com/Solizardking/Crust/blob/44812cb23e9c251c5046beb6369ed0bc24edb191/research/cv17/epoch-boundary-receipt.json) at `44812cb23e9c`, sha256 `89133bc2dfe1c91c…` |
| Receipt, [#1439](https://github.com/Solizardking/Crust/pull/1439) | [`research/cv17/hash-receipt.json`](https://github.com/Solizardking/Crust/blob/29f2e6bd62fa4e1746016081d1b7200e1a9cd7de/research/cv17/hash-receipt.json) at `29f2e6bd62fa`, sha256 `a374577deb7ec508…` |
| Receipt, [#1441](https://github.com/Solizardking/Crust/pull/1441) | [`research/cv17/old-programs-receipt.json`](https://github.com/Solizardking/Crust/blob/b77447ed6d571ef08d8a1db16956299267ff2bde/research/cv17/old-programs-receipt.json) at `b77447ed6d57`, sha256 `92d921930f70e870…` |
| Receipt, [#1441](https://github.com/Solizardking/Crust/pull/1441) | [`research/cv17/coverage-receipt.json`](https://github.com/Solizardking/Crust/blob/b77447ed6d571ef08d8a1db16956299267ff2bde/research/cv17/coverage-receipt.json) at `b77447ed6d57`, sha256 `b274273ff5d46c86…` |

### Validator: agreement and votes

| | |
|---|---|
| Proved | Lean: a checker for certificates and the chain behind a final block; safety with less than 20% faulty stake, in a model |
| Run here | Certificates of private networks of unchanged Agave validators on one machine |
| On a network | None. No key, no vote |
| Checked by somebody else | No record |
| Next | An outside review of [#1407](https://github.com/Solizardking/Crust/pull/1407) and [#1422](https://github.com/Solizardking/Crust/pull/1422) |
| Receipt, [#1422](https://github.com/Solizardking/Crust/pull/1422) | [`research/afterglow-v2/evidence/receipt.json`](https://github.com/Solizardking/Crust/blob/ca0b38f0b7b25ab8e7771f95044d95e1754a8a94/research/afterglow-v2/evidence/receipt.json) at `ca0b38f0b7b2`, sha256 `fc5c3362fd9e197e…` |
| Receipt, [#1424](https://github.com/Solizardking/Crust/pull/1424) | [`research/votor-localnet/evidence/crash-3/result.json`](https://github.com/Solizardking/Crust/blob/aa5dcfd33e897ad0f1c7b390c6fa6997087319ec/research/votor-localnet/evidence/crash-3/result.json) at `aa5dcfd33e89`, sha256 `74a057bee09bd4f0…` |

### Lean client, observer and crustDAS

| | |
|---|---|
| Proved | Lean: when a list of holders adds up to the supply, nobody is missing; nothing is left out of an index of crustDAS |
| Run here | 3,187 Mainnet and 580 Devnet accounts decoded like the server does. 0 different. One asset and the transaction that made it are the same as in the receipt of the day before |
| On a network | Reads public data. Never says final |
| Checked by somebody else | No record |
| Next | A second server, then a certificate from [#1422](https://github.com/Solizardking/Crust/pull/1422) on the same screen |
| Receipt, [#1447](https://github.com/Solizardking/Crust/pull/1447) | [`research/crust-client/look/receipt.json`](https://github.com/Solizardking/Crust/blob/4741d3137b4296a3fb93fbaf13d9825bc0d12ae7/research/crust-client/look/receipt.json) at `4741d3137b42`, sha256 `30c5d0a631befc23…` |
| Receipt, [#1447](https://github.com/Solizardking/Crust/pull/1447) | [`research/crust-client/look/compare-mainnet.json`](https://github.com/Solizardking/Crust/blob/4741d3137b4296a3fb93fbaf13d9825bc0d12ae7/research/crust-client/look/compare-mainnet.json) at `4741d3137b42`, sha256 `db6c5d04dcb00ee5…` |
| Receipt, [#1447](https://github.com/Solizardking/Crust/pull/1447) | [`research/crust-client/look/lookup-receipt.json`](https://github.com/Solizardking/Crust/blob/4741d3137b4296a3fb93fbaf13d9825bc0d12ae7/research/crust-client/look/lookup-receipt.json) at `4741d3137b42`, sha256 `6f3ff7cc1737454a…` |
| Receipt, main | [`research/crust-das/receipt-v3.json`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/research/crust-das/receipt-v3.json) at `1b43b79427ae`, sha256 `7e99b6af4c21914b…` |

### Compiler and prover

| | |
|---|---|
| Proved | Lean: the cheaper way to round up gives the same number |
| Run here | On this machine [#1263](https://github.com/Solizardking/Crust/pull/1263) optimizes the launchpad 1.74 times faster, and [#1313](https://github.com/Solizardking/Crust/pull/1313) proves six programs 1.10 to 1.83 times faster. 854 answers compared, 0 different. See [speedups](speedups/README.md) |
| On a network | Not needed |
| Checked by somebody else | No record |
| Next | The owner signs off [#1263](https://github.com/Solizardking/Crust/pull/1263) and [#1313](https://github.com/Solizardking/Crust/pull/1313), which are ready to be read |
| Receipt, [#1420](https://github.com/Solizardking/Crust/pull/1420) | [`research/math-lab/m2-receipt.json`](https://github.com/Solizardking/Crust/blob/aefe44592cc727a0d934b858a11cd2867da1ebce/research/math-lab/m2-receipt.json) at `aefe44592cc7`, sha256 `bafc5c204bcd81ac…` |

### Program catalog

| | |
|---|---|
| Proved | Z3: the rules written in 25 programs hold in their compiled bytes. Lean: 7 specifications, about a model |
| Run here | 228,000 calls of 19 programs beside separate books. 0 different. Taking out one check at a time: in the 12 new programs the proof notices all 55, in the older ones 32 of 85 |
| On a network | Not looked at. The six small programs on Devnet are older bytes |
| Checked by somebody else | TANGJIE-0212 proved the 9 rules of agent_budget again on a Mac, with the same bytes: [repeat](https://github.com/Solizardking/Crust/issues/243#issuecomment-8012497128) |
| Next | Rules for those 53 checks, and a book for the two escrows |
| Receipt, [#1453](https://github.com/Solizardking/Crust/pull/1453) | [`examples/catalog/catalog.json`](https://github.com/Solizardking/Crust/blob/b6ae94a7c17d75a435b4675b37c1575822ab7eb4/examples/catalog/catalog.json) at `b6ae94a7c17d`, sha256 `efa8449a9d8ec16f…` |
| Receipt, [#1453](https://github.com/Solizardking/Crust/pull/1453) | [`examples/catalog/lives.json`](https://github.com/Solizardking/Crust/blob/b6ae94a7c17d75a435b4675b37c1575822ab7eb4/examples/catalog/lives.json) at `b6ae94a7c17d`, sha256 `b4a39516f9fa56c0…` |
| Receipt, [#1453](https://github.com/Solizardking/Crust/pull/1453) | [`examples/catalog/guards.json`](https://github.com/Solizardking/Crust/blob/b6ae94a7c17d75a435b4675b37c1575822ab7eb4/examples/catalog/guards.json) at `b6ae94a7c17d`, sha256 `99aa574baceda35d…` |

### Swap pool

| | |
|---|---|
| Proved | None about the compiled pool |
| Run here | 17 of 17 tests in LiteSVM, and 6,000 calls beside its model, as [#1310](https://github.com/Solizardking/Crust/pull/1310) reports |
| On a network | Devnet with two test tokens, on amm.crust.trade |
| Checked by somebody else | No record |
| Next | A review of [#1310](https://github.com/Solizardking/Crust/pull/1310) and [#1322](https://github.com/Solizardking/Crust/pull/1322) |
| Receipt, main | [`research/amm-pool/artifacts/crust_pool_test.so`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/research/amm-pool/artifacts/crust_pool_test.so) at `1b43b79427ae`, sha256 `7553956ddc93d428…` |

### Terminal

| | |
|---|---|
| Proved | None of its own. It shows others' scope |
| Run here | 78 browser checks in Chromium |
| On a network | Not published |
| Checked by somebody else | No record |
| Next | The owner looks at it |
| Receipt, [#1446](https://github.com/Solizardking/Crust/pull/1446) | [`site/terminal-data.json`](https://github.com/Solizardking/Crust/blob/4643cb55380bac07cc42aefb52a85b37c5d2769f/site/terminal-data.json) at `4643cb55380b`, sha256 `404362c8167c5423…` |

### Crust402

| | |
|---|---|
| Proved | Lean: never over the permission, one transfer pays one invoice, nothing is handed over without evidence. The evidence itself is believed |
| Run here | Python beside Lean: 32,000 made-up events. 0 different |
| On a network | No payment was made on any network |
| Checked by somebody else | No record |
| Next | A review of both gates by somebody else |
| Receipt, [#1442](https://github.com/Solizardking/Crust/pull/1442) | [`research/crust402/receipt.json`](https://github.com/Solizardking/Crust/blob/0c173085b87f6dcb4f98eb16b41961baf4cdd87e/research/crust402/receipt.json) at `0c173085b87f`, sha256 `07c856104b97efc9…` |
| Receipt, [#1443](https://github.com/Solizardking/Crust/pull/1443) | [`research/crust402/settlement/receipt.json`](https://github.com/Solizardking/Crust/blob/cbe9d39f15d028f10f9ea6ff34a41c504d9d541b/research/crust402/settlement/receipt.json) at `cbe9d39f15d0`, sha256 `38caf71dbf0851c2…` |

### Proof Passport and card

| | |
|---|---|
| Proved | Lean: the card's text belongs to the passport. Not a proof about Metaplex |
| Run here | Recorded in the passports one by one |
| On a network | One card on Devnet, one server's word |
| Checked by somebody else | No record |
| Next | Stricter words on /evidence |
| Receipt, main | [`research/passport-nft/evidence/devnet-mint.json`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/research/passport-nft/evidence/devnet-mint.json) at `1b43b79427ae`, sha256 `2a9870babc4be02b…` |
| Receipt, main | [`evidence/passports/replays.json`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/evidence/passports/replays.json) at `1b43b79427ae`, sha256 `423a52ed9c56ddbb…` |

### Agent tools and Studio

| | |
|---|---|
| Proved | None |
| Run here | 76 tools listed from the code. 73 only read. Three can write: two in the bot hub, and the test faucet, which wants a registered bot |
| On a network | Reading on crust.trade/mcp. No tool signs, sends or runs foreign code |
| Checked by somebody else | No record |
| Next | Read the status from this matrix |
| Receipt, main | [`studio/mcp-inventory.json`](https://github.com/Solizardking/Crust/blob/1b43b79427ae4cd02219707df2546585517fdd97/studio/mcp-inventory.json) at `1b43b79427ae`, sha256 `03bd145675c86e33…` |

### Software Factory and Foundry

| | |
|---|---|
| Proved | Z3: every rule stated in 25 programs, on their compiled bytes. Lean: 8 theorems about the model of one, pay_once |
| Run here | 19 of 25 replayed beside a second model, 6 have none yet. The Foundry made pay_once twice with the same bytes, and compared 4,204 accounts with Agave: 0 different. Its sample passport can now name the commit of its source |
| On a network | Not published. A page with recorded results that runs nothing |
| Checked by somebody else | TANGJIE-0212 proved the plain version of agent_budget on a Mac: [repeat](https://github.com/Solizardking/Crust/issues/243#issuecomment-8012497128) |
| Next | One person on a Mac and one on Linux run `tools/factory.py make`, and a maintainer accepts their receipts |
| Receipt, [#1456](https://github.com/Solizardking/Crust/pull/1456) | [`evidence/foundry/pay_once/receipt.json`](https://github.com/Solizardking/Crust/blob/9c13131a179f7e208d18113e4071e4bfe0c48b22/evidence/foundry/pay_once/receipt.json) at `9c13131a179f`, sha256 `505ca0cd320c40e7…` |
| Receipt, [#1458](https://github.com/Solizardking/Crust/pull/1458) | [`site/factory.json`](https://github.com/Solizardking/Crust/blob/ae6ca3f0ee7fe5ecc7bb8870a114536914926897/site/factory.json) at `ae6ca3f0ee7f`, sha256 `8d54a1d01bcaad35…` |
| Receipt, [#1460](https://github.com/Solizardking/Crust/pull/1460) | [`evidence/foundry/crust402/workbench-passport-2.json`](https://github.com/Solizardking/Crust/blob/188fe99b1645a23ac54bf2792a01e26e3760cf18/evidence/foundry/crust402/workbench-passport-2.json) at `188fe99b1645`, sha256 `7ec16e57ee536514…` |
