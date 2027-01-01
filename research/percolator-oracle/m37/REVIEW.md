# For upstream: one theorem on top of `KFModel.lean`, and one question

**A draft. Not sent. It needs the owner's yes first.** Independent work, no affiliation.

Your `KFModel.lean` says what each settlement function computes, and `KF.cadence` says what many settlements do to the funding of one account. We took your file as it is, at `afdadeca`, and proved
what follows for a whole market:

> Take any code whose every answer keeps `E5` for the price part, `KF.delta` for the funding part and `KF.carry` for the new mark. Longs and shorts are equally large. Each position is settled as
> often as anybody likes, each on its own schedule. If nothing refuses, then all positions together receive nothing or less.

In `Upstream.lean` that is `no_schedule_makes_money_by_contract`. It imports `Spec.KFModel` and no other file of yours. It is 360 lines, core Lean 4.36.0, no mathlib, the three usual axioms.

**Also there, if it is useful to you**

- `panics_are_ruled_out`: for a size up to 10^14, `a_basis = ADL_ONE` and any two `i128` indexes, the quotient in `E5` stays below 2^127. That is the arithmetic of `P13` and `P14`. It does not close them:
  `PL2` and the body of `leg_kf_delta_components_for_settlement_from_asset` are still needed.
- `mark_is_fixed`: `carry_ii` alone leaves exactly one possible new mark.

**What we did not do.** We did not run your proofs. We assume your contracts, and our theorem says so as a hypothesis. We prove nothing about the compiled program, fees, liquidations, a cut side, or
prices. No other person has repeated this yet.

**The question.** Is `Keeps` the right reading of your three contracts for one answer of `leg_kf_delta_components_for_settlement_from_asset`? If yes, then `PL2` and that one body are all that is
missing between your ledger and this theorem.

```lean
def Keeps (code : Code) (a : Nat) : Prop := ∀ (A : Nat) (k f kNow fNow price funding next : Int), 0 < A → code A k f kNow fNow = some (price, funding, next) →
  price = fl A a k kNow ∧ funding = fl A a f fNow ∧ carry_post A a f fNow funding next
```

**To repeat it**, with Lean 4.36.0 and two minutes: the commands at the end of [README.md](README.md#for-a-reviewer).

**What we looked for first**, on January 1, 2027, so as not to send you something you have: the ledger at `afdadeca`, and the open pull requests and issues of `percolator`. We found the single functions
and one account, and no theorem about all accounts together.
