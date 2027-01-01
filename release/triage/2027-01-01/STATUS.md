# Go or no-go, 1 January 2027

Main `1b43b79427ae`. Checked on one Linux x86_64 machine, by the author of most of this work. Nobody independent has looked at it. **Public voting and Mainnet are NO-GO.** No number of passed tests changes that.

## By scope

| Scope | Verdict | What holds it back | Who | Next checkpoint |
|---|---|---|---|---|
| Offline research | **GO**, as research | 271 open pull requests have checks that never started, because GitHub's billing lock stops them | Owner | Clear the lock, then run the checks again |
| Read-only shadow observer | **NO-GO** as a service. Local use only | No observer compares whole-bank hashes with a live cluster yet. Blocks past the saved ones are not replayed | Validator lane, then owner for the release | #1394, #1427 and #1430 reviewed, then a dated read-only comparison in the form of [#1433](https://github.com/Solizardking/Crust/pull/1433) |
| Devnet qualification | **NO-GO** | Test deployments of earlier builds do not qualify a new one. The keeper still runs the code from #1327, and #1354 has not been moved in | Oracle lane, then owner | Review #1347, #1350 and #1354 in that order |
| Public voting, any cluster | **NO-GO** | No native Crust validator votes or takes part in a network. No outside review of the consensus proofs, no crash-safe vote store, no key custody review | Outside reviewer, then owner | Outside review of #1407, #1411 and #1422 |
| Mainnet | **NO-GO** | Everything above, and no audit | Owner | After Devnet qualification and an audit |
| Price source for a market | **NO-GO** | The free accounts on Mainnet are too slow. Pyth was fresh in 57 of 100 readings and Chainlink in 14 of 100, and nobody has checked that we may use either ([#1432](https://github.com/Solizardking/Crust/pull/1432)) | Owner, for a faster source and its license | Choose a source, then record it for 24 hours |
| Market release | **NO-GO**. Markets count as unavailable | No solvency review, no outside audit, and the price source above | Outside reviewer, then owner | Review #1355 and #1385 |

## Milestones

"Again" says whether someone other than the author got the same result. Checks on GitHub did not start for any of these.

| Part | Source | What it shows | Receipt, sha256 | Again | What it does not show |
|---|---|---|---|---|---|
| CV-14 to CV-17 replay | on main, [#1295](https://github.com/Solizardking/Crust/pull/1295) | 168 of 168 transactions in 68 blocks end as in Agave 4.5.2 | `block-replay-receipt.json` `d8890b38…` | Owner, on a Mac with ARM64 | One private test chain, ordinary transactions |
| Whole-bank hash | [#1394](https://github.com/Solizardking/Crust/pull/1394) `4f4a752c3203` | 68 of 68 bank hashes as in Agave's log | `whole-bank-receipt.json` `304eabd2…` | No | The end time of each block was searched for, not computed. No epoch boundary |
| Clean restart | [#1427](https://github.com/Solizardking/Crust/pull/1427) `4192b5296328` | Stopping after any of the 68 blocks and starting from a checkpoint gives the same hashes | `clean-restart-receipt.json` `1f8806b9…` | No | Orderly stops only |
| Clock over epochs | [#1430](https://github.com/Solizardking/Crust/pull/1430) `c58f91b39077` | 1,920 clocks, 2,541 transactions and 4,461 accounts as in Agave 4.5.2, over 27 epochs | `clock-epochs-receipt.json` `67d61942…` | No | Rewards, stakes and the bank hash at the end of an epoch |
| Finality receipt and safety proof | [#1407](https://github.com/Solizardking/Crust/pull/1407) `7c213fc987ff` | Lean proof that a model of Votor does not finalize two forks, and one certificate checked from real bytes | `receipt.json` `0180f006…` | No | The network, liveness, and that the running node is the model |
| Chain behind a final block | [#1422](https://github.com/Solizardking/Crust/pull/1422) `ca0b38f0b7b2` | Parent links proved from block bytes of a local chain | `receipt.json` `fc5c3362…` | No | Public chain data |
| Fast finality on Tower | [#1411](https://github.com/Solizardking/Crust/pull/1411) `f9579678e45f` | Lean proof about a proposal | in the pull request | No | Nothing that any cluster runs |
| Two-source price gate | [#1355](https://github.com/Solizardking/Crust/pull/1355) `cd7f3afaeb76` | Accepts and refuses as specified on local inputs | `gate/receipt.json` `852aa689…` | No | That a market uses it. It does not |
| Price passports | [#1355](https://github.com/Solizardking/Crust/pull/1355), strict reader [#1385](https://github.com/Solizardking/Crust/pull/1385) | Binds a decision to its inputs and program | `passports.json` `ba273153…` | No | That a market is safe. It is not published |
| Keeper fee journal | [#1354](https://github.com/Solizardking/Crust/pull/1354) `60c5e579fa79` | Offline tests of restart and accounting | in the pull request | No | The running keeper. It has older code |
| Devnet market | live, test tokens | Open in 5,752 of 5,760 readings over 24 hours, longest pause 30 s | `devnet-24h.json` in [#1432](https://github.com/Solizardking/Crust/pull/1432) | No | Outages on purpose, a second watcher, two sources |

Five kinds of evidence, never to be added up: a theorem about a model, a match between compiled code and its source, trust in a crypto library, a result seen on one local machine, and agreement of a real network. The repository has the first four in places. It has none of the fifth.

The author ran these again on 1 January with every commit downloaded fresh and a new Python 3.12: the three bank replays and the price gate gave the same bytes, the 45 price passports came out the same, and so did everything in #1422. That is the same operator, so the column still says No. Anyone can do it, on Linux or a Mac:

```bash
sh release/triage/replay.sh /tmp/crust-replay
```

## Release decision sheet

In order. A later gate does not count while an earlier one is open.

| | Gate | Result | Blocker | Who |
|---|---|---|---|---|
| 1 | Local correctness, restart, same result twice | **PASS** for the recorded private chain. **NOT RUN** on ARM64 for #1427 and #1430, and for the bank hash at an epoch's end | A Mac run, then the next piece of work | Owner, validator lane |
| 2 | Fits other clients, reviewed from outside | **NOT RUN** | No outside reviewer | Owner |
| 3 | Operations, and watching without a key | **NOT RUN** | No machine of its own. Nothing of ours follows a public chain and compares hashes | Validator lane, then owner |
| 4 | Test network, approved by the owner | **NOT RUN** | Gates 1 to 3 | Owner |
| 5 | Public voting | **FAIL: NO-GO** | No vote store that survives a crash, no key review, no native client on the network | Owner, outside reviewer |
| 6 | Mainnet, price sources and markets | **FAIL: NO-GO** | Prices too slow, no audit, no solvency review | Owner, auditor |
| 7 | Money | **NOT RUN** | Needs the owner. Money alone closes none of the gates above | Owner |

A node that runs Agave 4.5.2 would be Agave, not Crust. It can serve as the reference for gate 3, and it says nothing about gate 5.

## Tests on main

302 test files, 2,418 tests, each file on its own with only the local network. **293 files passed, 8 failed, 1 did not run.** Every row is in [baseline.json](baseline.json). Of the 11 checks of `scripts/acceptance.py`, 10 pass with the fix in this change. The other one, `unit`, was not run as one command: the 187 files of `tests/` in this count stand in for it.

| Not passed | Why | State |
|---|---|---|
| `tests/test_release.py` | `acceptance.py pins` stops at a file that is not UTF-8 | Fixed here |
| `research/agent-kit/test_m1.py` | Looks for Lean only through `elan` | Fixed here |
| `research/cv_state_01/test_pilot.py`, 1 of 21 | The receipt holds the hash of source files that have changed since. The outputs are the same | Needs a new receipt next to the old one |
| `research/liquidity-pools/program/test_program.py`, 1 of 10 | The receipt holds an older compiler hash. Still 74 of 74 rules and the same 9,792 bytes | The same |
| `research/cvgp05-…/test_crosswalk.py` | Line numbers of its citations have moved | For its author |
| `research/percolator-oracle/m15/test_manifest.py` | Later files are not in its list | For its author |
| `research/crust-anything/ca09-image/test_layout.py` | Needs a checkout of the image project | The setup, not the code |
| `research/firecrust/scripts/test_parity.py` | Needs the engine built first | The setup, not the code |
| `tests/test_creator_spotlight_browser.py` | Needs Playwright for Python. NOT RUN | Not run |

## How fast, measured here

Middle of 10 to 20 runs, 4 cores, nothing else running, [all numbers](timing.json). "First" means that Python has to compile Crust's own files.

| | main, again | main, first | with [#1264](https://github.com/Solizardking/Crust/pull/1264), again | with #1264, first |
|---|---:|---:|---:|---:|
| `crust --version` | 69 ms | 317 ms | **28 ms** | 139 ms |
| `crust --help` | 50 ms | 224 ms | 39 ms | 169 ms |
| `crust check` | 80 ms | 335 ms | 72 ms | 280 ms |
| `crust program`, compile only | 89 ms | 387 ms | 79 ms | 337 ms |
| `crust program`, two proofs | 362 ms | 824 ms | 359 ms | 850 ms |

So #1264 makes the start faster, as it says, and proofs no faster. It was made for an older main and has conflicts now. The largest process used 77 MiB. The example is `piggy_bank.crust`, 840 bytes. `launchpad.crust`, 34,048 bytes, compiles in 0.1 s, and its proofs did not finish in 100 s on one core.

## Lean proofs on main

`lean_manifest.py` builds each Lean file without Lake and lists what every theorem rests on, in [lean-theorems.csv](lean-theorems.csv). 1,655 theorems were built: 881 that somebody wrote, 770 that Lean made from definitions, and 4 in a generated file. **None uses an axiom beyond Lean's own three, and none has a `sorry`.** That is about the theorems, not about what they leave out.

25 files did NOT RUN, because they need the LeanSVM, Percolator, Mathlib, Clarity or LeanExport packages. Two do not build: `tests/contract/obligations_n1.lean` is a fixture without its first lines, and `Outside.lean` in crypto-notes is meant to be refused.

## Order for review

1. Validator: #1401 and #1402 (small, outside contributor), then #1394 → #1427 → #1430. Then #1407 → #1415 → #1422, with #1409 and #1411 beside them.
2. Oracle: #1347 → #1350 → #1354 for the keeper. #1351 → #1355 → #1385 → #1432 for the price gate. #1353 covers the same ground as the passports in #1355: pick one. #1389 and #1360 stand alone.
3. Small and on their own: #1428 (README), #1429 (installer), #1433 (status form), #1264 (faster start, has conflicts). #1431 waits for native speakers.
4. Bounties: 46 rows are delivered and wait. See [the summary](README.md#bounties).

Notes for two of them. #1401 and #1402 merge cleanly with each other and with #1427, and the CV-17 tests pass on the result. #1401 clears returned data before each top-level instruction, and Agave 4.5.2 also clears it before each nested call (`program-runtime/src/invoke_context.rs:670`). Clearing it in `one` rather than in `_run` would cover both.

## What only the owner can do

1. Clear the billing lock on GitHub Actions.
2. Sign off your own commits: 182 pull requests under your account lack a sign-off. Nobody else can do that.
3. Close the 18 pull requests whose files are all on main already, if you agree.
4. Decide the 46 delivered bounty rows, release the one whose contributor withdrew, and settle who reviews. The deadline on most is 6 January 2027.
5. Find outside reviewers for the consensus proofs and for the price gate.
6. Choose a faster price source that we may use.
