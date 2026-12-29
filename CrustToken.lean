import Lean

namespace Crust.Token

def allowed (max balance recipient amount nonce : Nat) : Prop :=
  0 < amount ∧ amount ≤ balance ∧ recipient + amount ≤ max ∧ nonce < max

-- Model-level arithmetic only. This is not a proof of the codec,
-- the compiler, signature verification, account authority or a Solana VM.
theorem conserves (max b r a n : Nat) (h : allowed max b r a n) :
    b - a + (r + a) = b + r := by
  unfold allowed at h
  omega

theorem credit_bounded (max b r a n : Nat) (h : allowed max b r a n) :
    r + a ≤ max := h.2.2.1

theorem nonce_bounded (max b r a n : Nat) (h : allowed max b r a n) :
    n + 1 ≤ max := by
  unfold allowed at h
  omega

theorem nonce_increases (n : Nat) : n < n + 1 := by omega

theorem old_nonce_not_current (n : Nat) : n ≠ n + 1 := by omega

theorem insufficient_denied (max b r a n : Nat) (h : b < a) :
    ¬ allowed max b r a n := by
  intro ha
  unfold allowed at ha
  omega

def hybridAccept (classical pq : Bool) : Bool := classical && pq

theorem hybrid_missing_pq (classical : Bool) :
    hybridAccept classical false = false := by cases classical <;> rfl

theorem hybrid_missing_classical (pq : Bool) :
    hybridAccept false pq = false := by rfl

#print axioms conserves
#print axioms credit_bounded
#print axioms nonce_bounded
#print axioms nonce_increases
#print axioms old_nonce_not_current
#print axioms insufficient_denied
#print axioms hybrid_missing_pq
#print axioms hybrid_missing_classical

end Crust.Token
