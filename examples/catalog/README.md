# Program catalog

Everything in Crust that you can build on, and what is known about each. **None of it had a security review. Do not use it with real money.** One program was repeated by somebody else: TANGJIE-0212 proved the 9 rules of `agent_budget` again on a Mac, and got the same bytes and compute units.

| Word | It means | It does not mean |
|---|---|---|
| Proved rules | Z3 found that every rule written in the program holds in its compiled bytes, for every input | that the rules say all that matters, or that the program is safe |
| Broken copies refused | copies with one mistake each were given to the prover, and it refused all of them | that it finds every mistake |
| Checks a rule notices | we took out each `require` of the program, one at a time. This many times the proof no longer went through | that the other checks are wrong. But the proof would not notice if one of them was lost |
| Calls in whole lives | the compiled program ran in a Solana test VM beside a separate book, and every byte of its account was the same after every call | a run on a public network |
| Repeated by somebody else | a recorded repeat of the proof on these exact bytes, by a person outside | that they ran our calls in whole lives, or reviewed the code |
| `none`, `not run`, `no record` | we have nothing | that something is wrong |

## 19 programs, called 228,000 times

Each of 19 programs lived 150 lives of 40 random calls, plain and optimized, also wrong ones: zero, far too much, the wrong person. Beside it a book in Python, written apart from the program, said what should happen. **0 different.** The program took 111,626 calls and refused 116,374, each for the reason that the book gave. The numbers of each program are in [`lives.json`](lives.json). The book for the tickets was written by Jarvis-184 for #730. The other 18 are [ours](books.py), by the same author as most of the programs, so they are not an outside check.

One check never refused a call: `card.sum >= card.marks * card.worst` in `score_card`. It is always true there, and is in the source because the prover needs it as a hint.

## A proof only sees what its rules say

We took each `require` out of each program, one at a time, and asked the prover again. In the 12 new programs the proof broke every time. In most older ones it did not. For example, `agent_budget` without `require owner == budget.owner;` still proves all its rules, because no rule says who may change the limit. **The check is there and it works: the calls in whole lives saw it refuse.** But if somebody deleted it, the proof would not tell.

Sometimes that is harmless. `ticket_reservation` may lose `require count <= event.held;`, because the subtraction after it refuses the same calls. Which checks each program would lose silently is in [`guards.json`](guards.json). Rules for the missing ones are the next step for those programs.

## 12 programs are new

`counter`, `attendance`, `document_versions`, `evidence_status`, `library_loan`, `two_person_rule`, `tournament`, `classroom_poll`, `lab_quota`, `unit_converter`, `price_quote` and `score_card`. We wrote them for this folder as examples to learn from. None is a port of somebody's program, and none copies code. What each one leaves out is in the comment at its top.

Two ideas from the plan are not here. Crust programs cannot hold text yet, so there is no example for the details of an NFT. And a bounded inventory is a funded task of somebody else (#725).

## Check it

```bash
python3 -m pip install --only-binary=:all: --require-hashes -r native/requirements-install.lock
python3 examples/catalog/catalog.py check     # compiles everything again. A second
python3 examples/catalog/lives.py check    # the 228,000 calls again. A minute
python3 examples/catalog/catalog.py prove     # every proof again. Minutes. CRUST_LEAN has to name Lean 4.36.0
python3 examples/catalog/guards.py counter    # one program: which checks does a rule notice
python3 examples/catalog/catalog.py find quota # look for a program by a word
```

Start your own: copy a file from [`examples/programs`](../programs/README.md), change it, then `./crust program FILE.crust --out-dir build`.

## Not in here

- The six small programs on Devnet are in [program-proofs.md](../../docs/program-proofs.md). Those are old bytes. That page does not show what is there today.
- **Not run:** ARM64, hosted checks, a public network, a security review.
- For agents: `catalog.json` could be one read-only answer of the MCP server, next to the starter programs of #1105. That is a proposal. Nothing is hosted.


## Programs

### People and work

| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---:|---|---:|
| [attendance](../../examples/programs/attendance.crust) | Each person checks in once per session, and never more than the seats | 21 | 5 of 5 | none | 12,000 | no record | 6,440 |
| [classroom_poll](../../examples/programs/classroom_poll.crust) | One wallet, one ballot, and the three sums are always all ballots. Not for elections | 21 | 5 of 5 | none | 12,000 | no record | 7,048 |
| [lab_quota](../../examples/programs/lab_quota.crust) | Minutes on a shared machine, never more than the cap in one window | 16 | 5 of 5 | none | 12,000 | no record | 1,792 |
| [library_loan](../../examples/programs/library_loan.crust) | One thing that is with one person or with nobody | 19 | 5 of 5 | none | 12,000 | no record | 1,832 |
| [task_status](../../examples/programs/task_status.crust) | A task moves from draft to done, and only along allowed steps | 38 | 7 of 14 | 4 | 12,000 | no record | 4,440 |
| [ticket_reservation](../../examples/programs/ticket_reservation.crust) | Seats held and sold never exceed the hall | 24 | 2 of 10 | 4 | 12,000 | no record | 2,688 |
| [two_person_rule](../../examples/programs/two_person_rule.crust) | Nothing is agreed until a second person says yes to the same text | 23 | 5 of 5 | none | 12,000 | no record | 2,816 |

### Scores and games

| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---:|---|---:|
| [score_card](../../examples/programs/score_card.crust) | Count, sum, best, worst and mean of some marks. Fictional | 16 | 3 of 3 | none | 12,000 | no record | 1,440 |
| [tournament](../../examples/programs/tournament.crust) | A knockout for four. Only winners get to the last match | 31 | 10 of 10 | none | 12,000 | no record | 2,200 |
| [set_scoreboard](../../examples/programs/set_scoreboard/set_scoreboard.crust) | Who won the set? Two points ahead, and then nothing changes | 18 | 2 of 3 | none | not run | no record | 1,408 |

### Records and proofs

| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---:|---|---:|
| [document_versions](../../examples/programs/document_versions.crust) | The newest hash of a text. Nobody overwrites a version they did not see | 20 | 5 of 5 | none | 12,000 | no record | 1,856 |
| [evidence_status](../../examples/programs/evidence_status.crust) | Recorded, repeated or withdrawn. The author can never be the reviewer | 18 | 7 of 7 | none | 12,000 | no record | 2,176 |
| [key_vault](../../examples/programs/key_vault.crust) | Remembers the post-quantum keys of a wallet. No number works twice | 6 | 1 of 2 | none | 12,000 | no record | 1,256 |
| [shrincs_signer](../../examples/programs/shrincs_signer.crust) | A counter for a signer that may never use a number twice | 46 | 7 of 23 | none | not run | no record | 6,008 |

### Counting and arithmetic

| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---:|---|---:|
| [counter](../../examples/programs/counter.crust) | Counts up. Only its owner can, and a reset is counted too | 14 | 3 of 3 | none | 12,000 | no record | 1,568 |
| [piggy_bank](../../examples/programs/piggy_bank.crust) | Add coins, but never past the cap you chose | 2 | 1 of 1 | none | 12,000 | no record | 840 |
| [price_quote](../../examples/programs/price_quote.crust) | Amount times price, rounded down and up. No orders, no market | 9 | 0 of 0 | none | 12,000 | no record | 952 |
| [swap_pool](../../examples/programs/swap_pool.crust) | The books of a swap pool. It holds no tokens | 5 | 2 of 3 | none | 12,000 | no record | 2,568 |
| [unit_converter](../../examples/programs/unit_converter.crust) | Changes the decimals of an amount, and keeps what does not fit | 6 | 2 of 2 | none | 12,000 | no record | 1,848 |

### Money, on a test network only

| | | Proved rules | Checks a rule notices | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---:|---|---:|
| [agent_budget](../../examples/programs/agent_budget.crust) | An AI agent can never spend more than its owner allowed | 9 | 2 of 5 | none | 12,000 | [TANGJIE-0212](https://github.com/Solizardking/Crust/issues/243#issuecomment-8012497128) | 1,744 |
| [escrow](../../examples/programs/escrow.crust) | SOL goes to the seller, or back to the buyer | 9 | 1 of 6 | none | not run | no record | 4,656 |
| [launch_curve](../../examples/programs/launch_curve.crust) | A token launch with a price curve | 35 | not run | none | not run | no record | 17,048 |
| [pay_once](../../examples/programs/pay_once.crust) | A fund that pays each invoice once | 7 | 0 of 2 | none | 12,000 | no record | 8,584 |
| [rescue_refund](../../examples/programs/rescue_refund.crust) | A refund: not too early, the exact sum, at most once | 24 | 5 of 11 | 4 | not run | no record | 7,744 |
| [token_escrow](../../examples/programs/token_escrow.crust) | The escrow for USDC and other SPL tokens | 8 | 2 of 5 | none | not run | no record | 9,880 |

## Specifications

Rules about a model of a chain, checked by Lean. They say nothing about compiled bytes.

| | | Proved statements |
|---|---|---:|
| [agent_permit](../../chains/demos/agent_permit.crust) | May this helper act for this agent right now? | 4 |
| [api_call](../../chains/demos/api_call.crust) | An API call that needs a fitting payment | 3 |
| [delivery_vs_payment](../../chains/demos/delivery_vs_payment.crust) | Asset against money, both or neither | 3 |
| [tokenized_asset](../../chains/demos/tokenized_asset.crust) | Only listed parties may hold the asset | 3 |
| [usdc_checkout](../../chains/demos/usdc_checkout.crust) | A checkout that takes one exact USDC payment | 3 |
| [x402_release](../../chains/demos/x402_release.crust) | When an x402 escrow may be paid out | 8 |
| [x402_settlement](../../chains/demos/x402_settlement.crust) | When an x402 payment may be made, paid back or noted | 19 |

## Library

Small functions to use in your own program. They have no proof of their own. A program that uses one is proved together with it.

| | | Functions | Files in tests/ that read it |
|---|---|---:|---:|
| [amounts](../../stdlib/amounts.crust) | Checked sums, and ranges | 9 | 2 |
| [bounded_state](../../stdlib/bounded_state.crust) | Limits, hundredths of a percent, quotas and epochs | 18 | 1 |
| [chains](../../stdlib/chains.crust) | One set of words for several chains | 5 | 1 |
| [math](../../stdlib/math.crust) | Whole-number math for money | 7 | 1 |
| [policy](../../stdlib/policy.crust) | Exactly one combination may be chosen | 5 | 1 |
| [pq](../../stdlib/pq.crust) | What a post-quantum check has to say | 3 | 1 |
| [pq_registry](../../stdlib/pq_registry.crust) | The verdict for an intent in the key registry | 3 | 1 |
| [receipt](../../stdlib/receipt.crust) | The fixed parts of a verification receipt | 7 | 1 |
| [solana_types](../../stdlib/solana_types.crust) | Solana units and sizes | 9 | 1 |
| [token](../../stdlib/token.crust) | Token arithmetic for transfers | 4 | 11 |
| [token_supply](../../stdlib/token_supply.crust) | Token arithmetic for mint and burn | 4 | 2 |
