/-!
# The same split, rounding up

`ceildiv a b d` is the ceiling of a * b / d, refused when `d` is zero or the result passes u64.
`up` is the form that the compiler and `verify/wide_expr.py` use; `up_is_ceiling` ties it to the
ceiling. `fact_split_exact` is given to Z3 by `verify/wide_expr.py`, next to the two facts of
`FeeSplit.lean`.
-/
namespace Crust.CeilSplit

def U64 : Nat := 18446744073709551616

/-- Floor, and one more when there is a remainder. -/
def up (n d : Nat) : Nat := n / d + if n % d = 0 then 0 else 1

/-- `up` is the smallest whole number that is at least n / d. -/
theorem up_is_ceiling (n d : Nat) (hd : 0 < d) : n ≤ up n d * d ∧ ∀ m, n ≤ m * d → up n d ≤ m := by
  have h := Nat.div_add_mod n d
  have hr := Nat.mod_lt n hd
  constructor
  · unfold up; split <;> simp only [Nat.add_mul, Nat.zero_mul, Nat.one_mul, Nat.mul_comm (n / d) d] <;> omega
  · intro m hm
    have hq : n / d ≤ m := Nat.div_le_of_le_mul (by rw [Nat.mul_comm]; exact hm)
    unfold up; split
    · omega
    · next h0 =>
      have : n / d ≠ m := fun e => by rw [e, Nat.mul_comm d m] at h; omega
      omega

theorem fact_split_exact (a b d : Nat) : a * b % d = a % d * b % d := by
  rw [Nat.mul_mod, Nat.mul_mod (a % d) b d, Nat.mod_mod]

theorem split (a b d : Nat) (hd : 0 < d) : a * b / d = a / d * b + a % d * b / d := by
  have h : a * b = a % d * b + d * (a / d * b) := by
    calc a * b = (a % d + d * (a / d)) * b := by rw [Nat.mod_add_div]
      _ = _ := by rw [Nat.add_mul, Nat.mul_assoc]
  rw [h, Nat.add_mul_div_left _ _ hd, Nat.add_comm]

theorem up_split (a b d : Nat) (hd : 0 < d) : up (a * b) d = a / d * b + up (a % d * b) d := by
  unfold up
  rw [split a b d hd, ← fact_split_exact a b d, Nat.add_assoc]

def ckCeildiv (a b d : Nat) : Option Nat := if 0 < d ∧ up (a * b) d < U64 then some (up (a * b) d) else none

/-- What the compiler emits with `split` for `ceildiv`. -/
def hybridUp (a b d : Nat) : Option Nat :=
  if a * b < U64 then some (up (a * b) d)
  else if b ≤ (U64 - 1) / (d - 1) then
    if (U64 - 1) / b < a / d then none
    else if a / d * b + up (a % d * b) d < U64 then some (a / d * b + up (a % d * b) d) else none
  else ckCeildiv a b d

/-- For a divisor above one, a product below u64 rounds up to a number below u64. -/
theorem up_small (n d : Nat) (hd : 1 < d) (hn : n < U64) : up n d < U64 := by
  have h2 : n / d ≤ n / 2 := Nat.div_le_div_left hd (by decide)
  unfold up U64 at *; split <;> omega

/-- The same value, and a refusal exactly when `ceildiv` refuses, for every input. -/
theorem hybridUp_eq_ceildiv (a b d : Nat) (hd : 1 < d) : hybridUp a b d = ckCeildiv a b d := by
  have h := up_split a b d (by omega)
  have hd0 : 0 < d := by omega
  unfold hybridUp ckCeildiv
  by_cases h1 : a * b < U64
  · simp [h1, hd0, up_small _ d hd h1]
  · have hb : 0 < b := Nat.pos_of_ne_zero (fun e => h1 (by rw [e, Nat.mul_zero]; decide))
    rw [ite_eq_right h1]
    split
    · split
      · next hq =>
        have : U64 - 1 < a / d * b := (Nat.div_lt_iff_lt_mul hb).1 hq
        have : ¬ up (a * b) d < U64 := by
          rw [h]; generalize up (a % d * b) d = y; unfold U64 at *; omega
        simp [this]
      · rw [← h]; simp [hd0]
    · rfl

/-- Control: rounding up both halves, and not only the last one, can add one too many. -/
theorem rounding_both_is_wrong : up 15 10 * 5 + up (15 % 10 * 5) 10 ≠ up (15 * 5) 10 := by decide

end Crust.CeilSplit

#print axioms Crust.CeilSplit.up_is_ceiling
#print axioms Crust.CeilSplit.fact_split_exact
#print axioms Crust.CeilSplit.up_split
#print axioms Crust.CeilSplit.up_small
#print axioms Crust.CeilSplit.hybridUp_eq_ceildiv
