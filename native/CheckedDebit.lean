namespace Crust.Native

def accepts (balance amount expected : Nat) : Bool :=
  if balance < amount then false else decide (balance - amount = expected)

theorem accepts_iff (b a z : Nat) :
    accepts b a z = true ↔ a ≤ b ∧ b - a = z := by
  unfold accepts
  split
  · rename_i h
    simp [show ¬ a ≤ b by omega]
  · rename_i h
    simp [show a ≤ b by omega]

theorem rejects_overdraft (b a z : Nat) (h : b < a) :
    accepts b a z = false := by simp [accepts, h]

theorem rejects_wrong_result (b a z : Nat) (h : b - a ≠ z) :
    accepts b a z = false := by
  unfold accepts
  split <;> simp_all

theorem accepted_preserves_value (b a z : Nat) (h : accepts b a z = true) :
    z + a = b := by
  have hp := (accepts_iff b a z).mp h
  omega

#print axioms accepts_iff
#print axioms rejects_overdraft
#print axioms rejects_wrong_result
#print axioms accepted_preserves_value
end Crust.Native
