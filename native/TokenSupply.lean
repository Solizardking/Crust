import Lean

namespace Crust.TokenSupply

-- Pure accounting model for a future mint account and burn instruction.
-- Authorization is an explicit input; not an executable permission proof.
def mint (auth : Bool) (cap supply balance amount : Nat) : Option (Nat × Nat) :=
  if auth && decide (0 < amount ∧ supply + amount ≤ cap ∧ balance + amount ≤ cap)
  then some (supply + amount, balance + amount) else none

def burn (auth : Bool) (supply balance amount : Nat) : Option (Nat × Nat) :=
  if auth && decide (0 < amount ∧ amount ≤ supply ∧ amount ≤ balance)
  then some (supply - amount, balance - amount) else none

theorem mint_conserves_unaffected_supply (cap supply balance amount outside : Nat)
    (h : supply = balance + outside)
    (s b : Nat) (step : mint true cap supply balance amount = some (s,b)) :
    s = b + outside := by
  unfold mint at step
  split at step
  · cases step
    omega
  · contradiction

theorem burn_conserves_unaffected_supply (supply balance amount outside : Nat)
    (h : supply = balance + outside)
    (s b : Nat) (step : burn true supply balance amount = some (s,b)) :
    s = b + outside := by
  simp only [burn, Bool.true_and, decide_eq_true_eq] at step
  split at step
  next bounds =>
    cases step
    have hb := bounds.2.2
    omega
  next => contradiction

#print axioms mint_conserves_unaffected_supply
#print axioms burn_conserves_unaffected_supply
end Crust.TokenSupply
