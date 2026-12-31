import Std

namespace CrustAMMHooks

def fee (amount bps : Nat) : Nat := amount * bps / 10000
def net (amount bps : Nat) : Nat := amount - fee amount bps

theorem feeBound (a b : Nat) (h : b ≤ 10000) : fee a b ≤ a := by
  unfold fee
  apply Nat.div_le_of_le_mul
  simpa [Nat.mul_comm] using Nat.mul_le_mul_left a h

theorem feeConservation (a b : Nat) (h : b ≤ 10000) :
    net a b + fee a b = a := by
  unfold net
  exact Nat.sub_add_cancel (feeBound a b h)

def admit (configured requested : Nat) (trusted : Bool) : Bool :=
  (configured == requested) && trusted

def transition (state next : Nat) (configured requested : Nat) (trusted : Bool) : Nat :=
  if admit configured requested trusted then next else state

theorem wrongHookUnchanged (s n c r : Nat) (h : c ≠ r) (t : Bool) :
    transition s n c r t = s := by
  simp [transition, admit, h]

theorem absentTrustUnchanged (s n c r : Nat) :
    transition s n c r false = s := by
  simp [transition, admit]

theorem refusalUnchanged (s n c r : Nat) (t : Bool)
    (h : admit c r t = false) : transition s n c r t = s := by
  simp [transition, h]

#print axioms feeBound
#print axioms feeConservation
#print axioms wrongHookUnchanged
#print axioms absentTrustUnchanged
#print axioms refusalUnchanged
end CrustAMMHooks
