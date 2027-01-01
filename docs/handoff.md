# Handoff: Percolator, the validator and launch.crust.trade

Written 2026-12-30 for the next agent. It says what is finished, what is missing, and what to do next. Check every head again before you rely on it.

## In short

**Nothing here is ready for mainnet today.** Real progress is on GitHub as draft pull requests. What stands between them and mainnet is mostly review, missing features and decisions of the owner, not one more push.

| Track | Where it is | Nearest real goal | Mainnet |
|---|---|---|---|
| Percolator with a SOL/USD price | On Devnet for tests, with Chainlink's price. The market stops on an old price | Weeks on Devnet with an operator, and a review of the patch | **NO-GO** |
| Validator | Crust's own bank runs programs like Agave does. 20 of 44 system calls. It ran 1 whole transaction out of 40 real Devnet blocks | More system calls, then a follower that never votes | **NO-GO**, far away |
| launch.crust.trade | Live on Devnet for test tokens | The owner's test run on the public site | **NO-GO**, the closest of the three |

Start with these three, in this order:

1. Ask the owner to clear the GitHub billing lock. Without it no check runs on any pull request.
2. Get independent reviewers for the two stacks below. Agents wrote them, and nobody else has checked them.
3. Take the first open task of a track below.

## Rules of the owner

- No merge, deployment, signature, public transaction, spending, vote or bounty decision without the owner's explicit yes for that one action.
- **Never ask for, accept, print or commit a key, seed phrase or token.** The owner keeps keys outside the repository and runs every public command.
- Draft pull requests only. Never force-push `main` or another person's branch. Never sign off (DCO) for a human.
- Do not rewrite published receipts. Add new files next to them.
- Never call a skipped or blocked check green. Write `NOT RUN`.
- A private rehearsal is not Devnet, an RPC answer is not a verified block, and an Agave node is not a Crust validator.
- Do not move time stamps or loosen the 30 second price limit to make a test pass.
- Contributors keep their tasks. Do not take over [#1247](https://github.com/Solizardking/Crust/issues/1247) (snapshots, webski101) or [#1237](https://github.com/Solizardking/Crust/issues/1237) (ARM64 replay).
- [#1239](https://github.com/Solizardking/Crust/pull/1239) is on hold. The owner decides.

## The pull requests

Merge from the bottom of a stack upwards, each after its own review. Nothing below is merged.

**Percolator, in order:** #1101, #1137, #1140, #1141, #1144, #1159, #1196, #1205, #1207, #1208, #1209, #1219, #1226, #1228, #1231, #1233, #1246, #1255, #1275.

**Validator, in order:** #1079, #1095, #1098, #1100, #1162, #1186, #1220, #1224, #1225, #1227, #1245, #1253. Next to it, not in the line: #1183 (covers similar ground to #1220) and #1222 (compute budget, needed soon).

**AMM and shared receipt:** #1258 on `main`, then #1260.

The newest five:

| Pull request | What it adds | What to look at first |
|---|---|---|
| [#1255](https://github.com/Solizardking/Crust/pull/1255) | The market stops when its price is old | 64 upstream tests fail on the patched program, most of them on purpose. Each needs a look |
| [#1253](https://github.com/Solizardking/Crust/pull/1253) | Clock, Rent, `abort` and `sol_panic_` in Crust's bank | 718 transactions beside Agave, no difference |
| [#1246](https://github.com/Solizardking/Crust/pull/1246) | Rehearsal of the Devnet release | Its open price problem is what #1255 fixes |
| [#1258](https://github.com/Solizardking/Crust/pull/1258) | AMM with 67.5 units per swap instead of 95.5, and 79 Lean theorems | 17 of 96 paths have no theorem |
| [#1260](https://github.com/Solizardking/Crust/pull/1260) | One receipt for AMM, validator and market, checked by Python and Lean | `research/linked-receipt/README.md` |

## Track 1: Percolator

### Finished

- A price gate that is proved for every input: right account, right owner, right feed, at most 30 seconds old, at most 0.50% uncertain (#1226).
- A check of who signed a stored price (#1228).
- The real program on a private Agave cluster with real signed prices: open, trade, pause, catch up, close, pay out (#1246, #1255).
- The patch in #1255. The program for Devnet has the SHA-256 `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63` (sBPF v3, 1,361,688 bytes).

### Devnet

1. **Done on 2026-12-30: the test market is on Devnet** with Chainlink's SOL/USD price, on the owner's instruction and before an outside review. Program `65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC`, market `2TrkqjTDqkVNbaCiBrh1AfAqYq5mKG3VuonJnVofBuAj`. A trade would have passed in 81.9% of 138 checks over 5 minutes. No operator runs all the time, so it is paused. The owner's wallet holds the upgrade right. The market's admin key, which also pays the operator, is still in the agent's session. Chainlink sends no confidence interval, so the limit of 0.50% checks nothing there. See #1275.
2. Independent review of `price-pause.patch`.
3. Look at each of the 64 failed tests of upstream's `v16_program_fuzz_regressions`. The codes are in `m27/tests.json`.
4. Finish upstream's `v16_program_stateful_fuzz` (343 tests, stopped after 60 and 32) and `v16_cu` (1,625 tests, NOT RUN). Plan several hours.
5. Test funding and liquidation with the patch. They have not run on the cluster.
6. A second server's view of the Pyth signer set.
7. The same results on ARM64 (#1237).
8. Write a tool that prints the Devnet steps without signing them. The owner then deploys. It takes about 3.5 test SOL. The cap is not approved.

The Railway service `percolator-devnet-keeper` (project `crust-landing`, code in `research/percolator-oracle/m28/keeper`) cranks the Devnet market nonstop since 2026-12-30. Its wallet `8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN` needs about 0.19 test SOL a day and was filled for about a week. When it is empty the market pauses.

An operator needs one empty portfolio account. Without it a market cannot finish catching up after a gap.

### Then, before mainnet

- **Owner: the price source for mainnet.** Chainlink's mainnet account is too slow, with gaps of up to 3 minutes, and Pyth's public report comes about every 52 seconds. That leaves Pyth's server with a key (`m28/hermes.py` is ready and tested offline), another fast source, or a longer limit. The owner did not want to enter a key on 2026-12-30, so do not ask for it again without a reason.
- A replacement for the missing confidence limit, if Chainlink stays.
- Weeks on Devnet with real price gaps, restarts and a written plan for incidents.
- An outside security audit of program, patch and operation.
- Several people who hold the upgrade key together, and a cap on deposits.
- A legal check by the owner, since this is a market for perpetuals.
- Upstream's consent or a clearly separate name. The authors have not seen the patch.

## Track 2: Validator

### Finished

- Crust's bank gives the same error, fee, units and account bytes as Agave 4.5.2 in every comparison so far: arithmetic, calls, memory faults, account changes, calls between programs, Clock and Rent.
- It can read real Devnet blocks (`research/cv17/shadow.py`, read only). Of 521 transactions in 40 blocks the fee was right for all, and one could run completely.
- A public page that watches Devnet. It is an observer and no validator.

### Open, in this order

1. System calls that real blocks need. By number of transactions that lack them: `sol_get_sysvar` (17), `sol_set_return_data` (15), keccak256 (11), curve validation (11), `sol_get_return_data` (10), curve group operations (8), secp256k1 recovery (6). One family per pull request, each beside Agave. Return data: setting costs 100 + length/250, the limit is 1,024 bytes, and it is cleared at the start of every call.
2. Bring #1222 (compute budget) onto #1253 and add the other forms.
3. Old and new message versions, address lookup tables, the loader for sBPF v0, and the signature programs.
4. Accounts from a checked snapshot instead of from an RPC server. That is #1247, so wait for it or help there. 111 of the 521 transactions fail for lack of account data.
5. The bank hash of whole blocks, equal to the network's.
6. A follower that receives and replays blocks for days without voting.

Not started at all: receiving blocks from other validators, choosing between forks, the vote and stake programs, and voting. There is **no** `crust-validator` command, so do not write instructions for one.

### Then, before mainnet

- Voting first in a local cluster, then on Devnet, each after an independent review and with the owner's approval.
- Protection against voting twice, tested recovery, and an outside audit.
- No date. The owner agreed not to promise one before these gates pass.

## Track 3: launch.crust.trade

Three things have similar names:

| | Program | Where |
|---|---|---|
| The live site | `Fx3jiZ1csBupMZR2XbAiozUF5Xf5UitVcaxP7r1U6XQV`, 35 of 35 rules proved | Devnet |
| The research launchpad, `examples/launchpad/` | 103 of 103 rules proved, buy 117 units | Ran on EdgeNet only |
| The older lean.trading curve | `Ce7VhHqg6URfPTLqQHafQuZ2GVjE7mbys2Tq2H8kHvxn` | Mainnet, a separate program |

The site's code is not in this repository. It is the folder `crust-site/` of the owner's private site repository. Its `docs/CRUST-DEVNET-ACCEPTANCE.md` has the full list and the commands. On 2026-12-30 the site answered. I did not test a launch.

### Open, from the four gates on the [status page](https://crust.trade/launchpad)

1. **Checks run again, and a clean build gives the same program.** Blocked by the billing lock.
2. **Graduation.** The live program has no way to move a full curve to an exchange. Decide on one: stay on the curve, or Raydium with the liquidity tokens burned or locked. Design and offline model: `examples/launchpad/RAYDIUM-GRADUATION-DESIGN.md`. This needs a program change and a new proof.
3. **Owner: Turnstile and the test run.** Set both Turnstile keys in Railway. Then claim, launch, buy and sell once on the public site with a wallet that is only for tests.
4. **Outside audit, several holders for the upgrade key, and a final yes.** Today one wallet can replace the program, and the program has no pause.

For the research launchpad on Devnet, follow `examples/launchpad/DEVNET.md`. Steps 2, 4 and 5 are the owner's. Its signature checker uses `solana-ml-dsa` 0.1.0, which has no audit.

**Decide first which of the two programs should go to mainnet.** Reviewing both costs twice.

## Smaller open work

- **Lean-SVM, old against new version:** the comparison was started and not finished. Pins: percolator-lean `a6c7e9d1`, lean-svm `8393f43f` against `25f0dc1e`. Compare the compiled files, time and memory. If the new version gives other bytes, its proofs do not carry over. The full strict run needs far more memory than 34 GiB. No reply went to the upstream issues, and the owner has to approve one first.
- **#747** changes the published AMM target. It needs its own review and is independent of #1258.
- **Pools above 2^43** still take 135 to 225 units in the AMM. That is the next gain, and the 16 paths without a theorem are there too.
- **Preview pages** for AMM, validator and Lean: `research/linked-receipt/preview.html` is the first. It is not deployed.
- **Due dates:** CC-02 and CC-04 end on December 31. Payouts for `crust-305-2` and `crust-svm-2` need the owner.

## Build and test

- Python 3.13 with solders 0.29.0, pycryptodome 3.23.0 and Z3 from `native/requirements-install.lock`.
- Lean 4.36.0 (`lean-toolchain`).
- Rust 1.99.1 for the Agave 4.5.2 runners, 1.97.1 for the frozen AMM runner.
- Never build the v0 and v3 program at the same time. The two tool versions remove each other.

```bash
PYTHONPATH=.:sdk/python python3 -m unittest tests.test_arena_fast tests.test_linked_receipt
```

```bash
PYTHONPATH=.:sdk/python python3 -m unittest research/percolator-oracle/m27/test_m27.py
```

```bash
cargo +1.99.1 build --release --locked --manifest-path research/cv17/agave/Cargo.toml
```

```bash
PYTHONPATH=.:sdk/python python3 -m research.cv17.clock_reference --agave PATH/TO/crust-cv17-agave
```

Each command works on the branch of its own pull request. Some proof tests in `tests/` run out of time on a busy machine. Run such a test alone before you call it broken.

## Only the owner can do this

- Clear the GitHub billing lock.
- Choose the price source or the limit for Percolator on mainnet.
- Choose the launchpad program and the graduation path.
- Find and pay reviewers and auditors.
- Sign off commits, merge, deploy, and hold the keys.
