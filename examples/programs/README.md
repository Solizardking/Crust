# Example programs

Each file holds a Solana program and the rules it must keep. Open one in Studio to prove it in your browser, or run `crust program FILE --out-dir build`.

| Program | What it does | Studio |
| --- | --- | --- |
| [piggy_bank](piggy_bank.crust) | A beginner piggy bank: add coins, but never past the cap you chose | [Open](https://studio.crust.trade/#program=piggy_bank), or [beginner mode](https://studio.crust.trade/#beginner) |
| [agent_budget](agent_budget.crust) | An AI agent can never spend past the limit its owner set | [Open](https://studio.crust.trade/#program=agent_budget) |
| [escrow](escrow.crust) | A buyer's SOL goes to the seller or back to the buyer | [Open](https://studio.crust.trade/#program=escrow) |
| [token_escrow](token_escrow.crust) | The same for USDC and other SPL tokens | [Open](https://studio.crust.trade/#program=token_escrow) |
| [rescue_refund](rescue_refund.crust) | A synthetic position refund: not before the deadline, exact collateral, only to the owner's escrow, at most once | Prove it on your machine |
| [key_vault](key_vault.crust) | A record of a wallet's post-quantum key set, where no epoch works twice | [Open](https://studio.crust.trade/#program=key_vault) |
| [swap_pool](swap_pool.crust) | The accounting of a swap pool. It holds no tokens | Prove it on your machine |
| [launch_curve](launch_curve.crust) | A token launchpad with a bonding curve | [Open](https://studio.crust.trade/#program=launch_curve), and prove it on your machine |
| [pay_once](pay_once.crust) | A fund that pays each invoice once, by random ID | Prove it on your machine |
| [shrincs_signer](shrincs_signer.crust) | A stateful signer counter two copies race on; no value is released twice, and an uncertain copy can only take the stateless path | Prove it on your machine |
| [counter](counter.crust) | Counts up. Only its owner can, and a reset is counted too | [Open in Studio](https://studio.crust.trade/#program=counter) |
| [attendance](attendance.crust) | Each person checks in once per session, and never more than the seats | [Open in Studio](https://studio.crust.trade/#program=attendance) |
| [document_versions](document_versions.crust) | The newest hash of a text. Nobody overwrites a version they did not see | [Open in Studio](https://studio.crust.trade/#program=document_versions) |
| [evidence_status](evidence_status.crust) | Recorded, repeated or withdrawn. The author can never be the reviewer | [Open in Studio](https://studio.crust.trade/#program=evidence_status) |
| [library_loan](library_loan.crust) | One thing that is with one person or with nobody | [Open in Studio](https://studio.crust.trade/#program=library_loan) |
| [two_person_rule](two_person_rule.crust) | Nothing is agreed until a second person says yes to the same text | [Open in Studio](https://studio.crust.trade/#program=two_person_rule) |
| [tournament](tournament.crust) | A knockout for four. Only winners get to the last match | [Open in Studio](https://studio.crust.trade/#program=tournament) |
| [classroom_poll](classroom_poll.crust) | One wallet, one ballot. For a classroom, not for elections | [Open in Studio](https://studio.crust.trade/#program=classroom_poll) |
| [lab_quota](lab_quota.crust) | Minutes on a shared machine, never more than the cap in one window | [Open in Studio](https://studio.crust.trade/#program=lab_quota) |
| [unit_converter](unit_converter.crust) | Changes the decimals of an amount, and keeps what does not fit | [Open in Studio](https://studio.crust.trade/#program=unit_converter) |
| [price_quote](price_quote.crust) | Amount times price, rounded down and up. No orders, no market | [Open in Studio](https://studio.crust.trade/#program=price_quote) |
| [score_card](score_card.crust) | Count, sum, best, worst and mean of some marks. Fictional | [Open in Studio](https://studio.crust.trade/#program=score_card) |

To write your own, see [Write a program](../../docs/write-a-program.md). These examples are unaudited, so don't use them with real funds.

Every program with its proofs, its tests and what is missing: [catalog](../catalog/README.md).
