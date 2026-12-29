import Lean

namespace Crust.SupplyGuards

-- The native image checks subtraction-form guards so no u64 addition can wrap.
-- These lemmas connect those guards to the model in native/TokenSupply.lean.
-- Guard equivalence only: this is not a refinement proof of the sBPF bytes.

def U64_MAX : Nat := 2 ^ 64 - 1

def nativeMintGuard (cap supply balance amount : Nat) : Prop :=
  0 < amount ∧ supply ≤ cap ∧ amount ≤ cap - supply ∧ balance ≤ cap ∧ amount ≤ cap - balance

def nativeBurnGuard (supply balance amount : Nat) : Prop :=
  0 < amount ∧ amount ≤ balance ∧ amount ≤ supply

theorem mint_guard_iff (cap supply balance amount : Nat) (hs : supply ≤ cap) (hb : balance ≤ cap) :
    nativeMintGuard cap supply balance amount ↔
      (0 < amount ∧ supply + amount ≤ cap ∧ balance + amount ≤ cap) := by
  unfold nativeMintGuard; omega

theorem burn_guard_iff (supply balance amount : Nat) :
    nativeBurnGuard supply balance amount ↔
      (0 < amount ∧ amount ≤ supply ∧ amount ≤ balance) := by
  unfold nativeBurnGuard; omega

theorem mint_no_wrap (cap supply balance amount : Nat) (hc : cap ≤ U64_MAX)
    (g : nativeMintGuard cap supply balance amount) :
    supply + amount ≤ U64_MAX ∧ balance + amount ≤ U64_MAX := by
  unfold nativeMintGuard at g; omega

#print axioms mint_guard_iff
#print axioms burn_guard_iff
#print axioms mint_no_wrap
end Crust.SupplyGuards
