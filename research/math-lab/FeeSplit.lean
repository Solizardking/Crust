/-!
# Splitting a fee keeps its value and its refusals

`muldiv a b d` is floor(a * b / d), refused when `d` is zero or the result passes u64. For a small
`d` the 128-bit product isn't needed: split `a` into `a / d` and `a % d`. The two `fact_*` theorems
are given to Z3 by `verify/wide_expr.py` when it proves the compiled bytes.
-/
namespace Crust.FeeSplit

def U64 : Nat := 18446744073709551616

/-! Crust's checked operations: `none` is a refusal. -/
def ckAdd (a b : Nat) : Option Nat := if a + b < U64 then some (a + b) else none
def ckMul (a b : Nat) : Option Nat := if a * b < U64 then some (a * b) else none
def ckMuldiv (a b d : Nat) : Option Nat :=
  if 0 < d ∧ a * b / d < U64 then some (a * b / d) else none

theorem fact_split (a b d : Nat) (hd : 0 < d) : a * b / d = a / d * b + a % d * b / d := by
  have h : a * b = a % d * b + d * (a / d * b) := by
    calc a * b = (a % d + d * (a / d)) * b := by rw [Nat.mod_add_div]
      _ = _ := by rw [Nat.add_mul, Nat.mul_assoc]
  rw [h, Nat.add_mul_div_left _ _ hd, Nat.add_comm]

theorem fact_remainder_fits (a b d : Nat) (hd : 0 < d) : a % d * b ≤ (d - 1) * b :=
  Nat.mul_le_mul_right b (Nat.le_sub_one_of_lt (Nat.mod_lt a hd))

/-- `fee_split.crust` as a checked expression, for any divisor. -/
def feeSplit (a b d : Nat) : Option Nat := do
  ckAdd (← ckMul (a / d) b) (← ckMuldiv (a % d) b d)

/-- The split is `muldiv` on every input: the same value, and a refusal exactly when it refuses. -/
theorem feeSplit_eq_muldiv (a b d : Nat) (hd : 0 < d) : feeSplit a b d = ckMuldiv a b d := by
  have h := fact_split a b d hd
  simp only [feeSplit, ckMuldiv, ckMul, ckAdd, hd, true_and]
  rw [h]
  generalize a / d * b = x
  generalize a % d * b / d = y
  by_cases hx : x < U64 <;> by_cases hy : y < U64 <;> simp [hx, hy] <;> omega

/-- What the compiler emits with `split`: the plain product while it fits, then the split, and the
128-bit helper only when `b` is too large for the remainder product. -/
def hybrid (a b d : Nat) : Option Nat :=
  if a * b < U64 then some (a * b / d)
  else if b ≤ (U64 - 1) / (d - 1) then
    if (U64 - 1) / b < a / d then none
    else if a / d * b + a % d * b / d < U64 then some (a / d * b + a % d * b / d) else none
  else ckMuldiv a b d

theorem hybrid_eq_muldiv (a b d : Nat) (hd : 0 < d) : hybrid a b d = ckMuldiv a b d := by
  have h := fact_split a b d hd
  unfold hybrid ckMuldiv
  by_cases h1 : a * b < U64
  · have : a * b / d < U64 := Nat.lt_of_le_of_lt (Nat.div_le_self _ _) h1
    simp [h1, hd, this]
  · have hb : 0 < b := Nat.pos_of_ne_zero (fun e => h1 (by rw [e, Nat.mul_zero]; decide))
    rw [ite_eq_right h1]
    split
    · split
      · next hq =>
        have : U64 - 1 < a / d * b := (Nat.div_lt_iff_lt_mul hb).1 hq
        have : ¬ a * b / d < U64 := by
          rw [h]; generalize a % d * b / d = y; unfold U64 at *; omega
        simp [this]
      · rw [← h]; simp [hd]
    · rfl

/-- While `b` is in range, the remainder product fits u64, so the emitted `mul` cannot wrap. -/
theorem remainder_product_fits (a b d : Nat) (hd : 1 < d) (hb : b ≤ (U64 - 1) / (d - 1)) :
    a % d * b < U64 := by
  have h1 := fact_remainder_fits a b d (by omega)
  have h2 : b * (d - 1) ≤ U64 - 1 := (Nat.le_div_iff_mul_le (by omega)).1 hb
  rw [Nat.mul_comm] at h2
  unfold U64 at *; omega

/-! Controls: dropping either guard gives a wrong answer, so the guards are needed. -/

/-- Without the range check on `b`, the remainder product passes u64. -/
theorem remainder_can_pass : ¬ 9999 % 10000 * (U64 - 1) < U64 := by decide
/-- Rounding each half down separately is the reason that the remainder term is needed. -/
theorem quotient_alone_is_wrong : 19999 / 10000 * 5000 ≠ 19999 * 5000 / 10000 := by decide

end Crust.FeeSplit

#print axioms Crust.FeeSplit.fact_split
#print axioms Crust.FeeSplit.fact_remainder_fits
#print axioms Crust.FeeSplit.feeSplit_eq_muldiv
#print axioms Crust.FeeSplit.hybrid_eq_muldiv
#print axioms Crust.FeeSplit.remainder_product_fits
