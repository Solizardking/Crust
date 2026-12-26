# Auditing Percolator

Start with the three pages of part 2, then take one program or operation: its promises, then its code. Everything else
is proofs, which a reader does not have to read.

## 1. The programs

| Program | Code | Its promises |
|---|---|---|
| Core: markets, portfolios, trades | [Program](Percolator/Core/Program.lean) | parts 2 and 3 below |
| Matcher PropAMM | [PropAmm](Percolator/PropAmm.lean) | [PropAmm](Percolator/Matchers/Audit/PropAmm.lean); [what it can cost a maker in Core](Percolator/Matchers/Audit/PropAmmWithCore.lean) |
| Matcher limit order book | [LimitBook](Percolator/LimitBook.lean) | [LimitBook](Percolator/Matchers/Audit/LimitBook.lean) |
| Insurance and buffer pools | [InsuranceModule](Percolator/InsuranceModule.lean) | [all of them](Percolator/Insurance/Audit/InsuranceAll.lean) |
| Reward auction | [Module](Percolator/Reward/Impl/Module.lean) | [each instruction](Percolator/Reward/Audit/InitReward.lean) and its neighbours, [History](Percolator/Reward/Audit/History.lean), [EveryBidderPaid](Percolator/Reward/Audit/EveryBidderPaid.lean), [Program](Percolator/Reward/Audit/Program.lean) |
| Governance | [GovernanceModule](Percolator/GovernanceModule.lean) | [the list](Percolator/Governance/Audit/Governance.lean) |
| Incentives | [Dispatch](Percolator/Incentives/Impl/Dispatch.lean) | [Audit/](Percolator/Incentives/Audit), one file per operation, [History](Percolator/Incentives/Audit/History.lean) |
| Oracle adapter | [Adapter](Percolator/Oracle/Impl/Adapter.lean) | [Init](Percolator/Oracles/Audit/AdapterInit.lean), [Record](Percolator/Oracles/Audit/AdapterRecord.lean), [Crank](Percolator/Oracles/Audit/AdapterCrank.lean), [History](Percolator/Oracles/Audit/AdapterHistory.lean), [Price from the feed](Percolator/Oracles/Audit/PriceFromTheFeed.lean) |
| EWMA oracle | [EwmaOracle](Percolator/EwmaOracle.lean) | [Init](Percolator/Oracles/Audit/EwmaInit.lean), [Crank](Percolator/Oracles/Audit/EwmaCrank.lean), [History](Percolator/Oracles/Audit/EwmaOracle.lean) |

For all of them but the two test programs: no instruction's checks read past the end of an account
([ChecksInside](Percolator/Audit/ChecksInside.lean)).

**Can a keeper cheat me?** A keeper is anybody who sends a call that you do not sign:
[Keepers](Percolator/Audit/Keepers.lean) says what such a caller can and cannot choose.

A matcher is a program that a portfolio's owner may name. `TestMatcher` and `noop` are for tests and promise nothing.

## 2. What Core promises

* [Headline](Percolator/Core/Audit/Headline.lean): what holds for capital, isolation, new markets and the pools.
* [Never](Percolator/Core/Audit/Never.lean): what never happens.
* [Exit](Percolator/Core/Audit/Exit.lean): nobody's money gets stuck, and everybody can take theirs out at the same time, also out of a dead market and out of a DEX whose markets are all over.

## 3. Core, one operation at a time

The table of operations is [`Core/Program.lean`](Percolator/Core/Program.lean): the first data byte picks a row, any other
byte is refused. For each row read the promises, then the code.

How to read `Allowed`: it lists everything that a call must meet. Every successful call meets it. A call that meets it
succeeds; where tokens move, the token program must also accept the payment (`TokensReady`). After that, a page says
what the call does. A refused call changes nothing: the runtime ensures it, because Solana takes back everything that a
failed transaction did, apart from the fee.

<!-- guide -->
| Operation | Promises, lines | Code, lines |
|---|---|---|
| 0 set up a DEX and its vault | [InitDex](Percolator/Core/Audit/InitDex.lean) 109 | [InitDex](Percolator/Core/Impl/InitDex.lean) 95 |
| 2 create a market | [CreateMarket](Percolator/Core/Audit/CreateMarket.lean) 146 | [CreateMarket](Percolator/Core/Impl/CreateMarket.lean) 111 |
| 4 give a market its price | [Cranks](Percolator/Core/Audit/Cranks.lean) 194 | [NewPrice](Percolator/Core/Impl/NewPrice.lean) 124 |
| 5 open a portfolio | [Cranks](Percolator/Core/Audit/Cranks.lean) 194 | [NewPortfolio](Percolator/Core/Impl/NewPortfolio.lean) 54 |
| 6, 8, 24 pay in: collateral, insurance, buffer | [PayIn](Percolator/Core/Audit/PayIn.lean) 125 | [Deposit](Percolator/Core/Impl/Deposit.lean) 99 |
| 7 withdraw collateral | [WithdrawCollateral](Percolator/Core/Audit/WithdrawCollateral.lean) 137 | [WithdrawCollateral](Percolator/Core/Impl/WithdrawCollateral.lean) 70 |
| 9, 25, 21 take out insurance, buffer or reward | [PotPayout](Percolator/Core/Audit/PotPayout.lean) 131 | [PotPayout](Percolator/Core/Impl/PotPayout.lean) 91, [ClaimReward](Percolator/Core/Impl/ClaimReward.lean) 46 |
| 10, 12 refresh a portfolio, close broke positions | [Portfolio](Percolator/Core/Audit/Portfolio.lean) 285 | [PortfolioWalk](Percolator/Core/Impl/PortfolioWalk.lean) 181, [PortfolioProgram](Percolator/Core/Impl/PortfolioProgram.lean) 12 |
| 11, 23 trade: two signers, or a matcher | [TradeOp11](Percolator/Core/Audit/TradeOp11.lean) 110, [TradeOp23](Percolator/Core/Audit/TradeOp23.lean) 197 | [Trade](Percolator/Core/Impl/Trade.lean) 138, [TradeWithMatcher](Percolator/Core/Impl/TradeWithMatcher.lean) 216 |
| 15 take a position over | [Takeover](Percolator/Core/Audit/Takeover.lean) 220 | [TakeoverProgram](Percolator/Core/Impl/TakeoverProgram.lean) 193 |
| 13 clear a dead position | [ClearPosition](Percolator/Core/Audit/ClearPosition.lean) 96 | [ClearPosition](Percolator/Core/Impl/ClearPosition.lean) 122 |
| 14 start a market's wind-down | [Cranks](Percolator/Core/Audit/Cranks.lean) 194 | [StartWindDown](Percolator/Core/Impl/StartWindDown.lean) 40 |
| 16, 17 resolve a market, claim from it | [Resolve](Percolator/Core/Audit/Resolve.lean) 111 | [Resolve](Percolator/Core/Impl/Resolve.lean) 53, [Claim](Percolator/Core/Impl/Claim.lean) 72 |
| 19 close a portfolio | [OwnerOps](Percolator/Core/Audit/OwnerOps.lean) 68 | [ClosePortfolio](Percolator/Core/Impl/ClosePortfolio.lean) 52 |
| 22 name a matcher | [OwnerOps](Percolator/Core/Audit/OwnerOps.lean) 68 | [SetMatcher](Percolator/Core/Impl/SetMatcher.lean) 34 |
| 26 close a market | [OwnerOps](Percolator/Core/Audit/OwnerOps.lean) 68 | [CloseMarket](Percolator/Core/Impl/CloseMarket.lean) 45 |

The three pages of part 1: [Exit](Percolator/Core/Audit/Exit.lean) 284, [Headline](Percolator/Core/Audit/Headline.lean) 418, [Never](Percolator/Core/Audit/Never.lean) 173.

Shared code: [Funding](Percolator/Core/Impl/Funding.lean) 51, [HandOn](Percolator/Core/Impl/HandOn.lean) 39, [Keys](Percolator/Core/Impl/Keys.lean) 33, [Portfolio](Percolator/Core/Impl/Portfolio.lean) 144, [Position](Percolator/Core/Impl/Position.lean) 151, [Settle](Percolator/Core/Impl/Settle.lean) 148, [Takeover](Percolator/Core/Impl/Takeover.lean) 113, [TakeoverProgramPointers](Percolator/Core/Impl/TakeoverProgramPointers.lean) 99, [TradeBook](Percolator/Core/Impl/TradeBook.lean) 40, [TradeFill](Percolator/Core/Impl/TradeFill.lean) 174, [TradeMoney](Percolator/Core/Impl/TradeMoney.lean) 56, [TradeRecords](Percolator/Core/Impl/TradeRecords.lean) 280, [TradeSides](Percolator/Core/Impl/TradeSides.lean) 25, [TradeStep](Percolator/Core/Impl/TradeStep.lean) 33, [TradeWithMatcherPointers](Percolator/Core/Impl/TradeWithMatcherPointers.lean) 282, [ZeroWrites](Percolator/Core/Impl/ZeroWrites.lean) 54, [Program](Percolator/Core/Program.lean) 61, [Layout](Percolator/Layout.lean) 121, [MatcherRequest](Percolator/MatcherRequest.lean) 251, [Records](Percolator/Records.lean) 104.

Shared words of the promises: [Accounts](Percolator/Core/Audit/Accounts.lean) 107, [ExactCounts](Percolator/Core/Audit/ExactCounts.lean) 31, [Funding](Percolator/Core/Audit/Funding.lean) 60, [Payment](Percolator/Core/Audit/Payment.lean) 48, [Plain](Percolator/Core/Audit/Plain.lean) 35, [Positions](Percolator/Core/Audit/Positions.lean) 154, [TakeoverWords](Percolator/Core/Audit/TakeoverWords.lean) 67, [Trade](Percolator/Core/Audit/Trade.lean) 252, [TradeWords](Percolator/Core/Audit/TradeWords.lean) 190.

**In all: promises 3,748 lines, code 4,107 lines, each file counted once.**
<!-- end guide -->

## 4. What is assumed about Solana

* Lean's kernel, with the axioms `propext`, `Classical.choice`, `Quot.sound` and no others.
* [lean-svm](https://github.com/aeyakovenko/lean-svm) at the commit in `lakefile.toml`, as a model of the runtime
  ([what it does not reach](https://github.com/aeyakovenko/lean-svm/issues/197)):
  account serialization, what a transaction may commit, calls between programs, program addresses, the Clock sysvar,
  SPL Token and the System program.
* A transaction and its accounts are within Agave's limits. No account is larger than Solana allows. A vault holds fewer
  than 2^64 - 1 tokens. No program here is itself SPL Token or Token-2022, and nobody can upgrade a deployed program.
* Only the program can sign for an address that it derives: nobody has a private key for it, and no other program
  passes it on as a signer ([`OnlyItSigns`](Percolator/OnlyItSigns.lean), used by the pages of Core and Governance;
  the pages of the other programs say what they ask).
* No two rewards on the chain have the same authority address (that would be a SHA-256 collision). The promises about
  the money of one reward ([History](Percolator/Reward/Audit/History.lean), `OwnAuthority`) assume it.
* No two oracle adapters sign with the same address (that would be a SHA-256 collision). The promises that a market's
  price comes from its adapter only ([PriceFromTheFeed](Percolator/Oracles/Audit/PriceFromTheFeed.lean), `own`) assume it.
* A call into Percolator Core that would succeed does succeed (`CoreAnswers`). The sentences that a call works with the
  real Core assume this: a pool's withdrawal ([InsuranceWithdraw](Percolator/Insurance/Audit/InsuranceWithdraw.lean)),
  the reward's `StartEpoch` ([ClaimArrives](Percolator/Reward/Audit/ClaimArrives.lean)) and the cranks of both oracles
  ([adapter](Percolator/Oracles/Audit/AdapterCrank.lean), [EWMA](Percolator/Oracles/Audit/EwmaCrank.lean)).
* Only the owner of an account changes its data or takes lamports from it. So the promises of each program over a
  history assume that every other program leaves its accounts alone, also the other programs here: that Insurance,
  Reward, Governance, Incentives, the oracles and the matchers change no account of Core is Solana's rule, not proved
  from their code. When one of them calls Core, Core's own promises say what Core does.
* The balance of a wrapped SOL account changes only by transfers, wrapping, unwrapping and closing: the rent minimum
  does not rise. The promises about a reward whose bids are in wrapped SOL
  ([History](Percolator/Reward/Audit/History.lean)) rest on it.
* Nobody holds the key of the incinerator: it is no bidder of a reward and no receipt
  ([EveryBidderPaid](Percolator/Reward/Audit/EveryBidderPaid.lean)).
* The token program does what p-token@v1.0.0 does: it has `UnwrapLamports`, and it ignores bytes after a `Burn`'s
  amount.
* The deployed bytes are the compiled Lean program. The build runs a validator on each compiled program; the Lean
  theorem that carries a promise over to the bytes is in `Percolator/Verify/TypedCertified*.lean`, with the pinned sizes
  and hashes in [TypedCertifiedIndex](Percolator/Verify/TypedCertifiedIndex.lean). It takes the checked program file as a
  premise: Lean does not construct it ([what exactly](README.md#certification--tcb-boundary)).
* A failed transaction changes no account, except the fee that Solana takes. This is how Solana works, and the model
  defines it so (`committed`), so no program has a theorem for it. No code controls which transactions reach a block.

## 5. What is not covered

* **Reading past the end of data** (the model gives 0, Solana fails). Proved: no instruction's checks do
  ([ChecksInside](Percolator/Audit/ChecksInside.lean)). Not: address checks, loops after the checks, matcher quotes,
  calls, compiled code ([lean-svm#136](https://github.com/aeyakovenko/lean-svm/issues/136)); `TestMatcher` alone has a
  compiled certificate, for a call with at least one account and none passed twice.
* **Frozen token accounts.** The promises that money arrives assume that nobody freezes a token account. A mint with a
  freeze authority, as USDC has, can. A DEX says at setup whether it takes such a mint
  ([`allowFreeze`](Percolator/Core/Audit/InitDex.lean)).
* **Other tokens.** Core, Insurance, Reward and Governance refuse Token-2022. Core also refuses wrapped SOL.
* **Honest outsiders.** Nothing promises that a price feed or a matcher's quote is good, that somebody will trade
  with you, or what a token is worth. Who sends prices to an oracle chooses which publications count ([record](Percolator/Oracles/Audit/AdapterRecord.lean), [EWMA](Percolator/Oracles/Audit/EwmaInit.lean)).
* **Which Core.** An insurance pool ([`InitPool`](Percolator/Insurance/Audit/InsuranceInitPool.lean)) and a reward accept
  any program as their Core: read it in the account before you deposit or bid.
  The pool's pages take Core's acceptance of a deposit or payout as a condition. What a share is worth over time
  ([ShareValue](Percolator/Insurance/Audit/ShareValue.lean)) is proved for pools whose Core is the real one.
* **Only tested.** That Core's call of the limit order book goes through
  ([lean-svm#217](https://github.com/aeyakovenko/lean-svm/issues/217)), and compute units: the model does not count them.

## 6. How to check

From the repository root, with the toolchain in [`lean-toolchain`](lean-toolchain) and Cargo:

```bash
# every program, promise and proof, with the axiom audit
lake build --wfail Percolator Percolator.Verify.TypedHygieneCheck
# every sentence of the pages has a proof, on the three axioms
lake env lean -DwarningAsError=true scripts/AxiomAudit.lean
# a second, fresh kernel on the Core theorems
./scripts/check-kernel.sh
# no file left out, the pins of the compiled programs, the links, the list of operations in OPS.md
python3 -B scripts/check_orphans.py && python3 -B scripts/check_certified_artifacts.py --no-build-dir
python3 -B scripts/check_docs.py && python3 -B scripts/ops_table.py
# compile the programs with --certify and run the stories on LiteSVM
./scripts/build-and-test.sh
python3 -B scripts/check_certified_artifacts.py --check-build-dir build
```

## 7. Warnings

**A trader** should read:

* [a stranger can choose the moment a refresh or a takeover happens](Percolator/Core/Audit/Portfolio.lean) (`OnlyTheStateDecides`)
* [a market may not be able to pay its winners in full](Percolator/Core/Audit/Headline.lean) (point 4, SAFE POOLS)
* [a refresh of somebody else can end it](Percolator/Core/Audit/Portfolio.lean) (`UpToDateMeansNothingToDo`)
* [older markets are paid from your free money first, and a hedge can lose one side while your worth is positive](Percolator/Core/Audit/Portfolio.lean) (`ClosesExactlyTheBroke`)
* [a gain elsewhere protects a position only down to three fifths of its own margin](Percolator/Core/Audit/Takeover.lean) (`CanBeTaken`)
* [how old a "young" price can be](Percolator/Core/Audit/Portfolio.lean) (`ClosedAtAYoungPrice`)
* [a stranger may choose when a dead position ends](Percolator/Core/Audit/ClearPosition.lean) (`OnlyDeadOrWindingDown`)
* [credit for unpaid gains is an estimate, not a reservation](Percolator/Core/Audit/TradeWords.lean) (`credit`)
* [a second market with an old price can hold up your exit](Percolator/Core/Audit/Exit.lean) (`OthersAreYoung`)
* [what is left of cross margin](Percolator/Core/Audit/Headline.lean) ("WHAT IS LEFT" at the top)

**A pool investor** (insurance or buffer) should read the trader's list and:

* [the price key decides the price](Percolator/Core/Audit/Cranks.lean) (`Price.new`)
* [when insurance is lent and when it is lost](Percolator/Core/Audit/Headline.lean) (point 4, SAFE POOLS)
* [when a share loses value, and why you can be paid less than it is worth](Percolator/Insurance/Audit/ShareValue.lean): a deposit does not stay whole

**A market creator** should read:

* [what your price key can do, and when the index runs out](Percolator/Core/Audit/Cranks.lean) (`Price.new`)
* [the program does not judge your settings](Percolator/Core/Audit/Headline.lean) ("NOT OURS"), and they never change

**A bidder** of a reward should read [the risk of a bidder](Percolator/Reward/Audit/InitReward.lean): which Core the
reward trusts is the choice of whoever set it up, the target token's issuer can print more, and a mint that can be
frozen can stop all claims. A bid cannot be taken back, later bids lower what it gets, and a small bid can get
nothing. **A voter:** the tally of a proposal is exactly the coins of the votes cast on it, and a proposal that
failed has no stored result; it looks like one that is still open
([History](Percolator/Governance/Audit/History.lean)).
