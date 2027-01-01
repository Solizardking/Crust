import Std
-- Mathematical bookkeeping only, no assertion about epoch scheduling or CPI.
structure Position where
  principal : Nat
  shares : Nat
  phase : Nat
  deriving DecidableEq
def deposit (p : Nat) : Position := ⟨p,p,0⟩
def delegate (p : Position) : Position := {p with phase := 1}
def deactivate (p : Position) : Position := {p with phase := 2}
def redeem (p : Position) : Position := {p with phase := 3, shares := 0}
def valid (p : Position) : Prop := p.shares ≤ p.principal ∧ p.phase ≤ 3
theorem deposit_valid (p : Nat) : valid (deposit p) := by simp [valid, deposit]
theorem delegate_valid (p : Position) (h : valid p) : valid (delegate p) := by
  exact ⟨h.1, by simp [delegate]⟩
theorem deactivate_valid (p : Position) (h : valid p) : valid (deactivate p) := by
  exact ⟨h.1, by simp [deactivate]⟩
theorem redeemed_valid (p : Position) : valid (redeem p) := by simp [valid, redeem]
theorem full_cycle (p : Nat) : redeem (deactivate (delegate (deposit p))) = ⟨p,0,3⟩ := rfl
#print axioms deposit_valid
#print axioms delegate_valid
#print axioms deactivate_valid
#print axioms redeemed_valid
#print axioms full_cycle
