import Std.Tactic

/-!
# Arena AMM arithmetic lemmas

Algebraic identities behind the `sbpf-arena-amm` fast paths in
`compiler/sbpf_arena_amm.py` and the shared 3-tier divider in
`compiler/sbpf_finance_wide.py`.

These theorems are statements about natural numbers. They do **not** prove
the emitted sBPF bytes, LiteSVM traces, or the frozen corpus. Runtime
agreement is checked separately by differential replay.

Fee fast path (`a < 2^54`):
  `(997 * a + 999) / (10 ^ 3) = a - (3 * a) / (10 ^ 3)`.

Tier 2 identity, when `d > 0` and `hi < (2^64 - 1) / d`:
  let `W = 2^64`, `qb = (W - 1) / d`, `r24 = W - qb * d`,
  then `(hi * W + lo) / d = hi * qb + lo / d + (hi * r24 + lo % d) / d`.
-/

namespace Crust.ArenaAmm

def feeSpec (a : Nat) : Nat := a * 3 / (10 ^ 3)

def netIn (a : Nat) : Nat := a - feeSpec a

def feeFast (a : Nat) : Nat := (997 * a + 999) / (10 ^ 3)

/-- Spec decomposition of the 0.3% fee. -/
def feeDecomp (a : Nat) : Nat := (a / (10 ^ 3)) * 3 + ((a % (10 ^ 3)) * 3) / (10 ^ 3)

theorem fee_decomp_eq_muldiv (a : Nat) : feeDecomp a = feeSpec a := by
  unfold feeDecomp feeSpec
  have h := Nat.div_add_mod a (10 ^ 3)
  -- a = (10 ^ 3) * q + r, so 3a = 3*(10 ^ 3)*q + 3r
  omega

/-- For every `a < 2^54`, the multiply-add fee equals the exact net input. -/
theorem fee_fast_eq_net (a : Nat) (h : a < 2 ^ 54) : feeFast a = netIn a := by
  unfold feeFast netIn feeSpec
  -- 3a = (10 ^ 3) * q + r with r < (10 ^ 3), and a - q = (997a + r) / (10 ^ 3).
  -- The extra 999 covers the remainder because r ≤ 999.
  have hdiv := Nat.div_add_mod (3 * a) (10 ^ 3)
  have hr : (3 * a) % (10 ^ 3) < (10 ^ 3) := Nat.mod_lt _ (by decide)
  have hle : (3 * a) % (10 ^ 3) ≤ 999 := Nat.lt_succ_iff.mp hr
  -- Bound the fast-path numerator so the rewrite stays inside Nat.
  have hbound : 997 * a + 999 < 2 ^ 64 := by
    have : a ≤ 2 ^ 54 - 1 := Nat.lt_succ_iff.mp h
    omega
  omega

theorem fee_fast_le_input (a : Nat) (h : a < 2 ^ 54) : feeFast a ≤ a := by
  have := fee_fast_eq_net a h
  unfold netIn feeSpec at this
  omega

/-- `d * qb ≤ 2^64 - 1`, so `r24 = 2^64 - d * qb` is in `1 .. d`. -/
theorem tier2_r24_bounds (d : Nat) (hd : 0 < d) :
    d * ((2 ^ 64 - 1) / d) ≤ 2 ^ 64 - 1 ∧
      1 ≤ 2 ^ 64 - d * ((2 ^ 64 - 1) / d) ∧
      2 ^ 64 - d * ((2 ^ 64 - 1) / d) ≤ d := by
  have hle : d * ((2 ^ 64 - 1) / d) ≤ 2 ^ 64 - 1 := Nat.mul_div_le _ _
  have hmod := Nat.div_add_mod (2 ^ 64 - 1) d
  have hr : (2 ^ 64 - 1) % d < d := Nat.mod_lt _ hd
  refine ⟨hle, ?_, ?_⟩ <;> omega

/-- Tier 2 quotient identity over `Nat` (no u64 wrap). -/
theorem tier2_quotient (hi lo d : Nat) (hd : 0 < d) :
    (hi * 2 ^ 64 + lo) / d =
      hi * ((2 ^ 64 - 1) / d) + lo / d +
        (hi * (2 ^ 64 - d * ((2 ^ 64 - 1) / d)) + lo % d) / d := by
  let qb := (2 ^ 64 - 1) / d
  let r24 := 2 ^ 64 - d * qb
  have hb := tier2_r24_bounds d hd
  have hW : 2 ^ 64 = d * qb + r24 := by
    have : d * qb ≤ 2 ^ 64 - 1 := hb.1
    omega
  have hsplit : hi * 2 ^ 64 + lo = d * (hi * qb) + (hi * r24 + lo) := by
    rw [hW, Nat.mul_add, Nat.mul_left_comm hi d qb, Nat.add_assoc]
  have hsum : hi * r24 + lo = d * (lo / d) + (hi * r24 + lo % d) := by
    have := Nat.div_add_mod lo d
    omega
  have hdiv : (hi * r24 + lo) / d = lo / d + (hi * r24 + lo % d) / d := by
    rw [hsum, Nat.mul_add_div hd]
  calc (hi * 2 ^ 64 + lo) / d
      = (d * (hi * qb) + (hi * r24 + lo)) / d := by rw [hsplit]
    _ = hi * qb + (hi * r24 + lo) / d := Nat.mul_add_div hd _ _
    _ = hi * qb + lo / d + (hi * r24 + lo % d) / d := by
          rw [hdiv, Nat.add_assoc]

/-- Under the Tier 2 guard the remainder term fits in u64. -/
theorem tier2_remainder_fits (hi lo d : Nat) (hd : 0 < d)
    (hhi : hi < (2 ^ 64 - 1) / d) :
    hi * (2 ^ 64 - d * ((2 ^ 64 - 1) / d)) + lo % d < 2 ^ 64 := by
  let qb := (2 ^ 64 - 1) / d
  let r24 := 2 ^ 64 - d * qb
  change hi * r24 + lo % d < 2 ^ 64
  have hb := tier2_r24_bounds d hd
  have hr24 : r24 ≤ d := hb.2.2
  have hmod : lo % d < d := Nat.mod_lt _ hd
  have hmul : hi * r24 ≤ hi * d := Nat.mul_le_mul_left hi hr24
  have hle : hi * r24 + lo % d ≤ hi * d + (d - 1) :=
    Nat.add_le_add hmul (Nat.le_pred_of_lt hmod)
  have hqb : hi + 1 ≤ qb := Nat.succ_le_of_lt hhi
  have hstep : d * (hi + 1) ≤ d * qb := Nat.mul_le_mul_left d hqb
  have hqd : d * qb ≤ 2 ^ 64 - 1 := hb.1
  have hmul_hi : d * hi + d ≤ d * qb := by
    simpa [Nat.mul_add, Nat.mul_one] using hstep
  have hsum : d * hi + d ≤ 2 ^ 64 - 1 := Nat.le_trans hmul_hi hqd
  have hbound : hi * d + (d - 1) + 1 ≤ 2 ^ 64 - 1 := by
    have : hi * d = d * hi := Nat.mul_comm _ _
    omega
  omega

/-- Tier 1 base-`2^20` identity over `Nat`. The emitter additionally checks
    `a < 2^40`, `d < 2^43` and `a ≤ d` so every intermediate fits in u64. -/
theorem tier1_quotient (a b d : Nat) (hd : 0 < d) :
    a * b / d =
      a * (b / d) + ((a / 2 ^ 20) * (b % d)) / d * 2 ^ 20
        + ((((a / 2 ^ 20) * (b % d)) % d) * 2 ^ 20 + (a % 2 ^ 20) * (b % d)) / d := by
  let bq := b / d
  let br := b % d
  let ah := a / 2 ^ 20
  let al := a % 2 ^ 20
  have hb : b = d * bq + br := by
    simpa [bq, br, Nat.mul_comm] using (Nat.div_add_mod b d).symm
  have ha : a = ah * 2 ^ 20 + al := by
    simpa [ah, al, Nat.mul_comm] using (Nat.div_add_mod a (2 ^ 20)).symm
  have hprod : a * b = d * (a * bq) + a * br := by
    rw [hb, Nat.mul_add, Nat.mul_left_comm a d bq]
  have habr : a * br = (ah * br) * 2 ^ 20 + al * br := by
    rw [ha, Nat.add_mul, Nat.mul_right_comm]
  have ht : ah * br = d * ((ah * br) / d) + (ah * br) % d := by
    simpa [Nat.mul_comm] using (Nat.div_add_mod (ah * br) d).symm
  have hsplit :
      a * br = d * (((ah * br) / d) * 2 ^ 20) + (((ah * br) % d) * 2 ^ 20 + al * br) := by
    calc a * br
        = (ah * br) * 2 ^ 20 + al * br := habr
      _ = (d * ((ah * br) / d) + (ah * br) % d) * 2 ^ 20 + al * br := by rw [← ht]
      _ = d * ((ah * br) / d) * 2 ^ 20 + (ah * br) % d * 2 ^ 20 + al * br := by
            rw [Nat.add_mul]
      _ = d * (((ah * br) / d) * 2 ^ 20) + (((ah * br) % d) * 2 ^ 20 + al * br) := by
            rw [Nat.mul_assoc, Nat.add_assoc]
  calc a * b / d
      = (d * (a * bq) + a * br) / d := by rw [hprod]
    _ = a * bq + a * br / d := Nat.mul_add_div hd _ _
    _ = a * bq + (d * (((ah * br) / d) * 2 ^ 20)
          + (((ah * br) % d) * 2 ^ 20 + al * br)) / d := by rw [hsplit]
    _ = a * bq + ((ah * br) / d) * 2 ^ 20
          + (((ah * br) % d) * 2 ^ 20 + al * br) / d := by
          rw [Nat.mul_add_div hd, Nat.add_assoc]

#print axioms fee_decomp_eq_muldiv
#print axioms fee_fast_eq_net
#print axioms fee_fast_le_input
#print axioms tier2_r24_bounds
#print axioms tier2_quotient
#print axioms tier2_remainder_fits
#print axioms tier1_quotient

end Crust.ArenaAmm
