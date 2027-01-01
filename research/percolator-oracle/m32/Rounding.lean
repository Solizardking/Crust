/-!
Why rounding can never leave the vault of `lives.py` short.

A position `p` (longs positive, shorts negative) settled from price `a` to price `b` changes an account by `p * (b - a) / u`, rounded down.
`Int.ediv` with a positive divisor is that rounding. These are statements about this arithmetic, not about the compiled program.
-/
namespace Rounding

/-- What one settlement changes. -/
def change (u p a b : Int) : Int := p * (b - a) / u

/-- The changes of all positions, settled over the same price change. -/
def total (u a b : Int) : List Int → Int
  | [] => 0
  | p :: ps => change u p a b + total u a b ps

theorem change_le (u p a b : Int) (hu : 0 < u) : change u p a b * u ≤ p * (b - a) :=
  Int.ediv_mul_le _ (Int.ne_of_gt hu)

theorem change_gt (u p a b : Int) (hu : 0 < u) : p * (b - a) < (change u p a b + 1) * u :=
  Int.lt_ediv_add_one_mul_self _ hu

/-- Settling twice on the way never gives more than settling once. -/
theorem settle_twice (u p a b c : Int) (hu : 0 < u) : change u p a b + change u p b c ≤ change u p a c := by
  apply (Int.le_ediv_iff_mul_le hu).2
  have h₁ := change_le u p a b hu
  have h₂ := change_le u p b c hu
  have h₃ : p * (c - a) = p * (b - a) + p * (c - b) := by rw [← Int.mul_add]; congr 1; omega
  rw [Int.add_mul, h₃]; omega

/-- And it gives at most one unit less. -/
theorem settle_twice_loss (u p a b c : Int) (hu : 0 < u) : change u p a c ≤ change u p a b + change u p b c + 1 := by
  apply Int.le_of_lt_add_one
  have h₁ := change_gt u p a b hu
  have h₂ := change_gt u p b c hu
  have h₃ := change_le u p a c hu
  have h₄ : p * (c - a) = p * (b - a) + p * (c - b) := by rw [← Int.mul_add]; congr 1; omega
  apply Int.lt_of_mul_lt_mul_right (a := u) _ (Int.le_of_lt hu)
  have h₅ : (change u p a b + change u p b c + 1 + 1) * u = (change u p a b + 1) * u + (change u p b c + 1) * u := by
    rw [← Int.add_mul]; congr 1; omega
  rw [h₅]; omega

theorem total_le (u a b : Int) (hu : 0 < u) (ps : List Int) : total u a b ps * u ≤ ps.sum * (b - a) := by
  induction ps with
  | nil => simp [total]
  | cons p ps ih =>
    have h := change_le u p a b hu
    rw [total, List.sum_cons, Int.add_mul, Int.add_mul]; omega

theorem total_ge (u a b : Int) (hu : 0 < u) (ps : List Int) : ps.sum * (b - a) ≤ (total u a b ps + ps.length) * u := by
  induction ps with
  | nil => simp [total]
  | cons p ps ih =>
    have h := change_gt u p a b hu
    have e : (total u a b (p :: ps) + ((p :: ps).length : Int)) * u = (change u p a b + 1) * u + (total u a b ps + ps.length) * u := by
      rw [← Int.add_mul]; congr 1; simp only [total, List.length_cons]; omega
    rw [e, List.sum_cons, Int.add_mul]; omega

/-- When longs and shorts are equally large, all changes together are never more than nothing: no money appears. -/
theorem nothing_appears (u a b : Int) (hu : 0 < u) (ps : List Int) (even : ps.sum = 0) : total u a b ps ≤ 0 := by
  have h := total_le u a b hu ps
  rw [even, Int.zero_mul] at h
  exact Int.nonpos_of_mul_nonpos_left h hu

/-- And rounding keeps at most one unit per position in the vault. -/
theorem little_stays (u a b : Int) (hu : 0 < u) (ps : List Int) (even : ps.sum = 0) : -(ps.length : Int) ≤ total u a b ps := by
  have h := total_ge u a b hu ps
  rw [even, Int.zero_mul] at h
  have := Int.nonneg_of_mul_nonneg_left h hu
  omega

/-- The premise is needed: one long on its own gains out of nothing. -/
theorem uneven_gains : total 1 0 1 [1] = 1 := by decide

end Rounding

#print axioms Rounding.settle_twice
#print axioms Rounding.settle_twice_loss
#print axioms Rounding.nothing_appears
#print axioms Rounding.little_stays
#print axioms Rounding.uneven_gains
