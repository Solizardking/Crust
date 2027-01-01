# Program catalog

Everything in Crust that you can build on, and what is known about each. **None of it had a security review. Do not use it with real money.** One program was repeated by somebody else: TANGJIE-0212 proved the 9 rules of `agent_budget` again on a Mac, and got the same bytes and compute units.

| Word | It means | It does not mean |
|---|---|---|
| Proved rules | Z3 found that every rule written in the program holds in its compiled bytes, for every input | that the rules say all that matters, or that the program is safe |
| Broken copies refused | copies with one mistake each were given to the prover, and it refused all of them | that it finds every mistake |
| Calls in whole lives | the compiled program ran in a Solana test VM beside a separate book, and every byte of its account was the same after every call | a run on a public network |
| Repeated by somebody else | a recorded repeat of the proof on these exact bytes, by a person outside | that they ran our calls in whole lives, or reviewed the code |
| `none`, `not run`, `no record` | we have nothing | that something is wrong |

## Two programs, looked at longer

[agent_budget](../programs/agent_budget.crust) and [ticket_reservation](../programs/ticket_reservation.crust) each lived 300 lives of 40 random calls, also wrong ones: zero, far too much, the wrong person. 24,000 calls, **0 different**, and every refusal came for the right reason. The book for the tickets was written by Jarvis-184 for #730, apart from the program.

| | Rules proved, both builds | Calls taken | Calls refused | Bytes, plain and optimized | Compute units, middle call |
|---|---:|---:|---:|---:|---|
| agent_budget | 9 | 9,794 | 2,206 | 1,744 and 1,712 | spend 73 and 70, set_limit 80 and 79 |
| ticket_reservation | 24 | 8,612 | 3,388 | 2,688 and 2,552 | hold 48 and 45, confirm 69 and 64 |

The compute units are for the instruction alone, in one test VM. They are not a comparison with other languages.

## Check it

```bash
python3 -m pip install --only-binary=:all: --require-hashes -r native/requirements-install.lock
python3 examples/catalog/catalog.py check     # compiles everything again. A second
python3 examples/catalog/lives.py check       # the 24,000 calls again. Ten seconds
python3 examples/catalog/catalog.py prove     # every proof again. Minutes. CRUST_LEAN has to name Lean 4.36.0
```

Start your own: copy a file from [`examples/programs`](../programs/README.md), change it, then `./crust program FILE.crust --out-dir build`.

## Not in here

- The six small programs on Devnet are in [program-proofs.md](../../docs/program-proofs.md). Those are old bytes. That page does not show what is there today.
- **Not run:** ARM64, hosted checks, a public network, a security review.
- For agents: `catalog.json` could be one read-only answer of the MCP server, next to the starter programs of #1105. That is a proposal. Nothing is hosted.


## Programs

| | | Proved rules | Broken copies refused | Calls in whole lives | Repeated by somebody else | Bytes |
|---|---|---:|---:|---:|---|---:|
| [agent_budget](../../examples/programs/agent_budget.crust) | An AI agent can never spend more than its owner allowed | 9 | none | 12,000 | [TANGJIE-0212](https://github.com/Solizardking/Crust/issues/243#issuecomment-8012497128) | 1,744 |
| [escrow](../../examples/programs/escrow.crust) | SOL goes to the seller, or back to the buyer | 9 | none | not run | no record | 4,656 |
| [key_vault](../../examples/programs/key_vault.crust) | Remembers the post-quantum keys of a wallet. No number works twice | 6 | none | not run | no record | 1,256 |
| [launch_curve](../../examples/programs/launch_curve.crust) | A token launch with a price curve | 35 | none | not run | no record | 17,048 |
| [pay_once](../../examples/programs/pay_once.crust) | A fund that pays each invoice once | 7 | none | not run | no record | 8,584 |
| [piggy_bank](../../examples/programs/piggy_bank.crust) | Add coins, but never past the cap you chose | 2 | none | not run | no record | 840 |
| [rescue_refund](../../examples/programs/rescue_refund.crust) | A refund: not too early, the exact sum, at most once | 24 | 4 | not run | no record | 7,744 |
| [shrincs_signer](../../examples/programs/shrincs_signer.crust) | A counter for a signer that may never use a number twice | 46 | none | not run | no record | 6,008 |
| [swap_pool](../../examples/programs/swap_pool.crust) | The books of a swap pool. It holds no tokens | 5 | none | not run | no record | 2,568 |
| [task_status](../../examples/programs/task_status.crust) | A task moves from draft to done, and only along allowed steps | 38 | 4 | not run | no record | 4,440 |
| [ticket_reservation](../../examples/programs/ticket_reservation.crust) | Seats held and sold never exceed the hall | 24 | 4 | 12,000 | no record | 2,688 |
| [token_escrow](../../examples/programs/token_escrow.crust) | The escrow for USDC and other SPL tokens | 8 | none | not run | no record | 9,880 |
| [set_scoreboard](../../examples/programs/set_scoreboard/set_scoreboard.crust) | Who won the set? Two points ahead, and then nothing changes | 18 | none | not run | no record | 1,408 |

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
| [math](../../stdlib/math.crust) | Whole-number math for money | 7 | **none** |
| [policy](../../stdlib/policy.crust) | Exactly one combination may be chosen | 5 | 1 |
| [pq](../../stdlib/pq.crust) | What a post-quantum check has to say | 3 | 1 |
| [pq_registry](../../stdlib/pq_registry.crust) | The verdict for an intent in the key registry | 3 | 1 |
| [receipt](../../stdlib/receipt.crust) | The fixed parts of a verification receipt | 7 | 1 |
| [solana_types](../../stdlib/solana_types.crust) | Solana units and sizes | 9 | **none** |
| [token](../../stdlib/token.crust) | Token arithmetic for transfers | 4 | 11 |
| [token_supply](../../stdlib/token_supply.crust) | Token arithmetic for mint and burn | 4 | 2 |
