-- Abstract natural-number accounting model; not a machine-code theorem.
import Std
namespace Crust.AntonTrade

def limit : Nat := 2^64 - 1

def accepts (balance amount nonce expected volume count
    nextBalance nextVolume nextCount nextNonce : Nat) : Prop :=
  amount ≠ 0 ∧ nonce = expected ∧
  amount ≤ balance ∧ balance - amount = nextBalance ∧
  amount ≤ nextVolume ∧ nextVolume - amount = volume ∧
  nextCount ≠ 0 ∧ nextCount - 1 = count ∧
  nextNonce ≠ 0 ∧ nextNonce - 1 = nonce

theorem transition {b a n e v c b' v' c' n' : Nat}
    (h : accepts b a n e v c b' v' c' n') :
    b' + a = b ∧ v' = v + a ∧ c' = c + 1 ∧ n' = n + 1 := by
  unfold accepts at h
  rcases h with ⟨ha, he, hb, hsub, hv, hvsub, hc, hcsub, hn, hnsub⟩
  omega

theorem nonce_mismatch_rejects {b a n e v c b' v' c' n' : Nat}
    (h : n ≠ e) : ¬ accepts b a n e v c b' v' c' n' := by
  intro accepted
  exact h accepted.2.1

theorem next_nonce_increases {b a n e v c b' v' c' n' : Nat}
    (h : accepts b a n e v c b' v' c' n') : n < n' := by
  have ht := transition h
  omega

theorem bounded_volume_no_overflow {b a n e v c b' v' c' n' : Nat}
    (h : accepts b a n e v c b' v' c' n') (bound : v' ≤ limit) :
    v + a ≤ limit := by
  have ht := transition h
  omega

#print axioms transition
#print axioms nonce_mismatch_rejects
#print axioms next_nonce_increases
#print axioms bounded_volume_no_overflow
end Crust.AntonTrade
