import Std.Tactic

namespace Crust.AmmModel

def quote (reserveIn reserveOut input : Nat) : Nat :=
  reserveOut * input / (reserveIn + input)

def swap (authorized : Bool) (x y input minOut : Nat) : Option (Nat × Nat × Nat) :=
  let out := quote x y input
  if authorized && decide (0 < x ∧ 0 < y ∧ 0 < input ∧
                            0 < out ∧ out < y ∧ minOut ≤ out)
  then some (x + input, y - out, out)
  else none

theorem unauthorized (x y input minOut : Nat) :
    swap false x y input minOut = none := by simp [swap]

theorem accepted (x y input minOut x' y' out : Nat)
    (h : swap true x y input minOut = some (x', y', out)) :
    x' = x + input ∧ y' + out = y ∧ minOut ≤ out ∧
    out = quote x y input ∧ 0 < out ∧ out < y := by
  simp only [swap, Bool.true_and, decide_eq_true_eq] at h
  split at h
  next hguard =>
    cases h
    rcases hguard with ⟨_, _, _, hp, hb, hm⟩
    exact ⟨rfl, Nat.sub_add_cancel (Nat.le_of_lt hb), hm, rfl, hp, hb⟩
  next => contradiction

theorem slippage_rejected (auth : Bool) (x y input limit : Nat)
    (h : quote x y input < limit) : swap auth x y input limit = none := by
  cases auth
  · exact unauthorized x y input limit
  · simp [swap, Nat.not_le_of_gt h]

#print axioms unauthorized
#print axioms accepted
#print axioms slippage_rejected
end Crust.AmmModel
