/-
  Kernel-checked equivalence of all 48 build.py-matched Lean formulas in SolanaBenchMatched.lean
  to the exact Nat specification transcribed from Mycelium's run.mjs BigInt oracle.
  Zero sorry, zero native_decide, zero bv_decide. Standard Lean axioms only.
-/
import SolanaBenchMatched
open SolanaBenchMatched

namespace SolanaBenchMatched.Proofs
set_option linter.unusedVariables false

def D (x y z v : UInt64) : Prop :=
  1 ≤ x.toNat ∧ x.toNat ≤ 10000 ∧ 1 ≤ y.toNat ∧ y.toNat ≤ 10000 ∧
  1 ≤ z.toNat ∧ z.toNat ≤ 10000 ∧ v.toNat ≤ 10000

theorem mul_lt {a b : Nat} (A B : Nat) (ha : a ≤ A) (hb : b ≤ B) (h : A * B < 2 ^ 64) : a * b < 2 ^ 64 :=
  Nat.lt_of_le_of_lt (Nat.mul_le_mul ha hb) h

theorem mul_le' {a b : Nat} (A B : Nat) (ha : a ≤ A) (hb : b ≤ B) : a * b ≤ A * B := Nat.mul_le_mul ha hb

theorem ceil_div_eq {a b : Nat} (ha : 1 ≤ a) (hb : 1 ≤ b) : (a + b - 1) / b = 1 + (a - 1) / b := by
  have h1 : a + b - 1 = (a - 1) + b := by omega
  rw [h1, Nat.add_div_right _ (by omega : 0 < b)]; omega

theorem residual_eq (a b : Nat) : a - (a / b) * b = a % b := by
  have h := Nat.div_add_mod a b
  rw [Nat.mul_comm] at h
  omega

theorem interest_eq (v y : Nat) : v + v * y / 10000 = v * (10000 + y) / 10000 := by
  have h1 : v * (10000 + y) = v * y + 10000 * v := by
    rw [Nat.mul_add, Nat.mul_comm v 10000, Nat.add_comm]
  rw [h1, Nat.add_mul_div_left _ _ (by decide : 0 < 10000), Nat.add_comm]

theorem sq_diff_ge (x y : Nat) (h : x ≥ y) : x * x + y * y ≥ 2 * x * y ∧ x * x + y * y - 2 * x * y = (x - y) * (x - y) := by
  have hsub : x - y + y = x := Nat.sub_add_cancel h
  have hsq : x * x = (x - y) * (x - y) + 2 * (x - y) * y + y * y := by
    conv => lhs; rw [← hsub]
    rw [Nat.add_mul, Nat.mul_add, Nat.mul_add]
    have hc : (x - y) * y = y * (x - y) := Nat.mul_comm _ _
    have h2 : 2 * (x - y) * y = (x - y) * y + (x - y) * y := by rw [Nat.two_mul, Nat.add_mul]
    omega
  have h2xy : 2 * x * y = 2 * (x - y) * y + (y * y + y * y) := by
    conv => lhs; rw [← hsub]
    rw [Nat.mul_add, Nat.add_mul, Nat.two_mul (y), Nat.add_mul]
  omega

theorem sq_diff_lt (x y : Nat) (h : ¬ x ≥ y) : x * x + y * y ≥ 2 * x * y ∧ x * x + y * y - 2 * x * y = (y - x) * (y - x) := by
  have hge : y ≥ x := by omega
  have ⟨h1, h2⟩ := sq_diff_ge y x hge
  have hc : 2 * x * y = 2 * y * x := by rw [Nat.mul_assoc, Nat.mul_comm x y, ← Nat.mul_assoc]
  omega

theorem select_bits_bv (x y z : UInt64) (hy : y.toNat ≤ 10000) :
    ((x &&& z) ||| (y &&& (65535 ^^^ z))).toNat = (x.toNat &&& z.toNat) ||| (y.toNat &&& (2^64 - 1 - z.toNat)) := by
  have hy65 : y &&& (65535 ^^^ z) = y &&& (~~~z) := by
    apply UInt64.toBitVec_inj.mp
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    simp only [UInt64.toBitVec_and, UInt64.toBitVec_xor, UInt64.toBitVec_not, UInt64.toBitVec_ofNat,
               BitVec.getLsbD_and, BitVec.getLsbD_xor, BitVec.getLsbD_not, hi, decide_true, Bool.true_and]
    by_cases h16 : i < 16
    · have h1 : (BitVec.ofNat 64 65535).getLsbD i = true := by
        rw [BitVec.getLsbD_ofNat]
        have : (65535 : Nat) = 2 ^ 16 - 1 := by decide
        rw [this, Nat.testBit_two_pow_sub_one]; simp [hi, h16]
      simp [h1]
    · have hy0 : y.toBitVec.getLsbD i = false := by
        rw [BitVec.getLsbD, UInt64.toNat_toBitVec]
        apply Nat.testBit_lt_two_pow
        have hp : 2 ^ 16 ≤ 2 ^ i := Nat.pow_le_pow_right (by decide) (by omega)
        omega
      simp [hy0]
  rw [hy65, UInt64.toNat_or, UInt64.toNat_and, UInt64.toNat_and, UInt64.toNat_not, UInt64.size]

theorem update_mask_bv (x y v : UInt64) :
    (v ^^^ ((v ^^^ x) &&& y)).toNat = (v.toNat &&& (2^64 - 1 - y.toNat)) ||| (x.toNat &&& y.toNat) := by
  have h : v ^^^ ((v ^^^ x) &&& y) = (v &&& ~~~y) ||| (x &&& y) := by
    apply UInt64.toBitVec_inj.mp
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    simp only [UInt64.toBitVec_and, UInt64.toBitVec_or, UInt64.toBitVec_xor, UInt64.toBitVec_not,
               BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_xor, BitVec.getLsbD_not,
               hi, decide_true, Bool.true_and]
    cases v.toBitVec.getLsbD i <;> cases x.toBitVec.getLsbD i <;> cases y.toBitVec.getLsbD i <;> rfl
  rw [h, UInt64.toNat_or, UInt64.toNat_and, UInt64.toNat_and, UInt64.toNat_not, UInt64.size]

theorem low12_eq (x : UInt64) : (x &&& 4095).toNat = x.toNat % 4096 := by
  rw [UInt64.toNat_and, UInt64.toNat_ofNat]
  exact Nat.and_two_pow_sub_one_eq_mod x.toNat 12

syntax "bench_disch" : tactic
syntax "bench_simp" : tactic
macro_rules
  | `(tactic| bench_simp) => `(tactic|
      simp (config := { contextual := true }) (disch := bench_disch)
        only [UInt64.toNat_add, UInt64.toNat_mul, UInt64.toNat_div, UInt64.toNat_mod, UInt64.toNat_ofNat,
          UInt64.toNat_and, UInt64.toNat_or, UInt64.toNat_xor, UInt64.toNat_not, UInt64.size,
          UInt64.toNat_sub_of_le, UInt64.le_iff_toNat_le, UInt64.lt_iff_toNat_lt, Nat.mod_eq_of_lt,
          apply_ite UInt64.toNat, beq_iff_eq, ← UInt64.toNat_inj, ge_iff_le, Nat.reduceMod, Nat.reducePow])
macro_rules
  | `(tactic| bench_disch) => `(tactic| first
      | omega
      | exact mul_lt 10000 10000 (by omega) (by omega) (by decide)
      | exact mul_lt 10000 20000 (by omega) (by omega) (by decide)
      | exact mul_lt 20000 10000 (by omega) (by omega) (by decide)
      | exact mul_lt 100000000 10000 (by omega) (by omega) (by decide)
      | (have := mul_le' 10000 10000 (by omega : _ ≤ 10000) (by omega : _ ≤ 10000); omega)
      | exact Nat.lt_of_le_of_lt (Nat.add_le_add_left (Nat.div_le_self _ _) _) (by omega)
      | (rw [UInt64.le_iff_toNat_le]; omega)
      | (rw [UInt64.le_iff_toNat_le]; (try bench_simp); apply Nat.div_le_of_le_mul; omega)
      | (rw [UInt64.le_iff_toNat_le]; (try bench_simp); omega))

macro "bench_arith" x:ident : tactic => `(tactic| (
  obtain ⟨hx1, hx2, hy1, hy2, hz1, hz2, hv2⟩ := ‹D _ _ _ _›
  have := Nat.mul_le_mul hx2 hx2; have := Nat.mul_le_mul hx2 hy2; have := Nat.mul_le_mul hx2 hz2
  have := Nat.mul_le_mul hx2 hv2; have := Nat.mul_le_mul hy2 hx2; have := Nat.mul_le_mul hy2 hy2
  have := Nat.mul_le_mul hy2 hz2; have := Nat.mul_le_mul hy2 hv2; have := Nat.mul_le_mul hz2 hx2
  have := Nat.mul_le_mul hz2 hy2; have := Nat.mul_le_mul hz2 hz2; have := Nat.mul_le_mul hz2 hv2
  have := Nat.mul_le_mul hv2 hx2; have := Nat.mul_le_mul hv2 hy2; have := Nat.mul_le_mul hv2 hz2
  have := Nat.mul_le_mul hv2 hv2
  have := Nat.mul_le_mul hx1 hy1; have := Nat.mul_le_mul hx1 hz1; have := Nat.mul_le_mul hy1 hz1
  have := Nat.mul_le_mul_left ($x).toNat hy2
  bench_simp
  all_goals (try split) <;> (try split) <;> (try bench_simp) <;> omega))

theorem sum_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (sum x y z v).toNat = x.toNat + y.toNat := by
  unfold sum; bench_arith x

theorem multiply_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (multiply x y z v).toNat = x.toNat * y.toNat := by
  unfold multiply; bench_arith x

theorem divide_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (divide x y z v).toNat = x.toNat / y.toNat := by
  unfold divide; bench_arith x

theorem remainder_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (remainder x y z v).toNat = x.toNat % y.toNat := by
  unfold remainder; bench_arith x

theorem distance_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (distance x y z v).toNat = if x.toNat >= y.toNat then x.toNat - y.toNat else y.toNat - x.toNat := by
  unfold distance; bench_arith x

theorem ceilDiv_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (ceilDiv x y z v).toNat = 1 + (x.toNat - 1) / y.toNat := by
  unfold ceilDiv; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; bench_simp; exact ceil_div_eq hx1 hy1

theorem andMask_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (andMask x y z v).toNat = x.toNat &&& y.toNat := by
  unfold andMask; bench_arith x

theorem orMask_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (orMask x y z v).toNat = x.toNat ||| y.toNat := by
  unfold orMask; bench_arith x

theorem toggle_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (toggle x y z v).toNat = x.toNat ^^^ y.toNat := by
  unfold toggle; bench_arith x

theorem selectBits_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (selectBits x y z v).toNat = (x.toNat &&& z.toNat) ||| (y.toNat &&& (2^64 - 1 - z.toNat)) := by
  unfold selectBits; exact select_bits_bv x y z h.2.2.2.1

theorem updateMask_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (updateMask x y z v).toNat = (v.toNat &&& (2^64 - 1 - y.toNat)) ||| (x.toNat &&& y.toNat) := by
  unfold updateMask; exact update_mask_bv x y v

theorem low12_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (low12 x y z v).toNat = x.toNat % 4096 := by
  unfold low12; exact low12_eq x

theorem minimum_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (minimum x y z v).toNat = if x.toNat <= y.toNat then x.toNat else y.toNat := by
  unfold minimum; bench_arith x

theorem maximum_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (maximum x y z v).toNat = if x.toNat >= y.toNat then x.toNat else y.toNat := by
  unfold maximum; bench_arith x

theorem capSum_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (capSum x y z v).toNat = if z.toNat < x.toNat + y.toNat then z.toNat else x.toNat + y.toNat := by
  unfold capSum; bench_arith x

theorem floorSub_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (floorSub x y z v).toNat = if x.toNat >= v.toNat then 0 else v.toNat - x.toNat := by
  unfold floorSub; bench_arith x

theorem aboveLimit_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (aboveLimit x y z v).toNat = if z.toNat < x.toNat + y.toNat then 1 else 0 := by
  unfold aboveLimit; bench_arith x

theorem equal_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (equal x y z v).toNat = if x.toNat = y.toNat then 1 else 0 := by
  unfold equal; bench_arith x

theorem ammOut_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (ammOut x y z v).toNat = x.toNat * y.toNat / (x.toNat + z.toNat) := by
  unfold ammOut; obtain ⟨hx1, hx2, hy1, hy2, hz1, hz2, _⟩ := h; have := Nat.mul_le_mul hx2 hy2; bench_simp; rw [Nat.add_comm]

theorem feeFloor_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (feeFloor x y z v).toNat = x.toNat * y.toNat / 10000 := by
  unfold feeFloor; bench_arith x

theorem feeCeil_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (feeCeil x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / 10000 := by
  unfold feeCeil; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; have h1 := Nat.mul_le_mul hx1 hy1; have h2 := Nat.mul_le_mul hx2 hy2; bench_simp; rw [show x.toNat * y.toNat + 9999 = x.toNat * y.toNat + 10000 - 1 by omega]; exact ceil_div_eq (by omega) (by decide)

theorem afterFee_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (afterFee x y z v).toNat = x.toNat - x.toNat * y.toNat / 10000 := by
  unfold afterFee; bench_arith x

theorem impactBps_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (impactBps x y z v).toNat = 10000 * x.toNat / (y.toNat + x.toNat) := by
  unfold impactBps; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; bench_simp; rw [Nat.mul_comm x.toNat 10000, Nat.add_comm]

theorem grossUp_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (grossUp x y z v).toNat = 1 + (x.toNat * 10000 - 1) / y.toNat := by
  unfold grossUp; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; bench_simp; exact ceil_div_eq (by omega) hy1

theorem shareFloor_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shareFloor x y z v).toNat = x.toNat * y.toNat / z.toNat := by
  unfold shareFloor; bench_arith x

theorem shareCeil_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shareCeil x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / z.toNat := by
  unfold shareCeil; obtain ⟨hx1, hx2, hy1, hy2, hz1, hz2, _⟩ := h; have h1 := Nat.mul_le_mul hx1 hy1; have h2 := Nat.mul_le_mul hx2 hy2; bench_simp; exact ceil_div_eq (by omega) hz1

theorem vesting_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (vesting x y z v).toNat = if y.toNat < z.toNat then x.toNat * y.toNat / z.toNat else x.toNat := by
  unfold vesting; bench_arith x

theorem residual_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (residual x y z v).toNat = x.toNat % y.toNat := by
  unfold residual; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; have hle : (x.toNat / y.toNat) * y.toNat ≤ x.toNat := by rw [Nat.mul_comm]; exact Nat.mul_div_le x.toNat y.toNat
  rw [UInt64.toNat_sub_of_le]
  · rw [UInt64.toNat_mul, UInt64.toNat_div, Nat.mod_eq_of_lt (by omega)]; exact residual_eq x.toNat y.toNat
  · rw [UInt64.le_iff_toNat_le, UInt64.toNat_mul, UInt64.toNat_div, Nat.mod_eq_of_lt (by omega)]; exact hle

theorem credit_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (credit x y z v).toNat = x.toNat + v.toNat := by
  unfold credit; bench_arith x

theorem interest_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (interest x y z v).toNat = v.toNat * (10000 + y.toNat) / 10000 := by
  unfold interest; obtain ⟨_, _, _, hy2, _, _, hv2⟩ := h; have := Nat.mul_le_mul hv2 hy2; bench_simp; exact interest_eq v.toNat y.toNat

theorem mean3_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (mean3 x y z v).toNat = (x.toNat + y.toNat + z.toNat) / 3 := by
  unfold mean3; bench_arith x

theorem weightedMean_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (weightedMean x y z v).toNat = (x.toNat * y.toNat + v.toNat * z.toNat) / (y.toNat + z.toNat) := by
  unfold weightedMean; bench_arith x

theorem norm2_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (norm2 x y z v).toNat = x.toNat * x.toNat + y.toNat * y.toNat + z.toNat * z.toNat := by
  unfold norm2; bench_arith x

theorem movingAverage_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (movingAverage x y z v).toNat = (x.toNat + 3 * v.toNat) / 4 := by
  unfold movingAverage; obtain ⟨_, hx2, _, _, _, _, hv2⟩ := h; bench_simp; omega

theorem midpoint_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (midpoint x y z v).toNat = (x.toNat + y.toNat) / 2 := by
  unfold midpoint; bench_arith x

theorem squaredDifference_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (squaredDifference x y z v).toNat = if x.toNat >= y.toNat then (x.toNat - y.toNat) * (x.toNat - y.toNat) else (y.toNat - x.toNat) * (y.toNat - x.toNat) := by
  unfold squaredDifference; obtain ⟨_, hx2, _, hy2, _⟩ := h; have := Nat.mul_le_mul hx2 hx2; have := Nat.mul_le_mul hy2 hy2; have := Nat.mul_le_mul hx2 hy2; by_cases hxy : x.toNat ≥ y.toNat
  · have ⟨hge, heq⟩ := sq_diff_ge x.toNat y.toNat hxy; simp only [hxy, ↓reduceIte]; rw [UInt64.toNat_sub_of_le]; bench_simp; exact heq; rw [UInt64.le_iff_toNat_le]; bench_simp; exact hge
  · have ⟨hge, heq⟩ := sq_diff_lt x.toNat y.toNat hxy; simp only [hxy, ↓reduceIte]; rw [UInt64.toNat_sub_of_le]; bench_simp; exact heq; rw [UInt64.le_iff_toNat_le]; bench_simp; exact hge

theorem utilization_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (utilization x y z v).toNat = 10000 * x.toNat / (z.toNat + y.toNat) := by
  unfold utilization; obtain ⟨hx1, hx2, hy1, hy2, hz1, hz2, _⟩ := h; bench_simp; rw [Nat.mul_comm x.toNat 10000, Nat.add_comm]

theorem healthy_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (healthy x y z v).toNat = if 10000 * z.toNat <= x.toNat * y.toNat then 1 else 0 := by
  unfold healthy; obtain ⟨_, hx2, _, hy2, _, hz2, _⟩ := h; have := Nat.mul_le_mul hx2 hy2; bench_simp; split <;> split <;> omega

theorem shortfall_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shortfall x y z v).toNat = if v.toNat >= x.toNat + y.toNat then 0 else x.toNat + y.toNat - v.toNat := by
  unfold shortfall; bench_arith x

theorem haircut_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (haircut x y z v).toNat = x.toNat * (10000 - y.toNat) / 10000 := by
  unfold haircut; bench_arith x

theorem coverageBps_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (coverageBps x y z v).toNat = 10000 * v.toNat / x.toNat := by
  unfold coverageBps; obtain ⟨hx1, hx2, _, _, _, _, hv2⟩ := h; bench_simp; rw [Nat.mul_comm v.toNat 10000]

theorem escrow_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (escrow x y z v).toNat = if v.toNat < x.toNat then 0 else x.toNat := by
  unfold escrow; bench_arith x

theorem priorityFee_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (priorityFee x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / 1000000 := by
  unfold priorityFee; obtain ⟨hx1, hx2, hy1, hy2, _⟩ := h; have h1 := Nat.mul_le_mul hx1 hy1; have h2 := Nat.mul_le_mul hx2 hy2; bench_simp; rw [show x.toNat * y.toNat + 999999 = x.toNat * y.toNat + 1000000 - 1 by omega]; exact ceil_div_eq (by omega) (by decide)

theorem cuHeadroom_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (cuHeadroom x y z v).toNat = if x.toNat >= y.toNat then 0 else y.toNat - x.toNat := by
  unfold cuHeadroom; bench_arith x

theorem fitsBudget_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (fitsBudget x y z v).toNat = if z.toNat >= x.toNat + y.toNat then 1 else 0 := by
  unfold fitsBudget; bench_arith x

theorem epochIndex_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (epochIndex x y z v).toNat = v.toNat / y.toNat := by
  unfold epochIndex; bench_arith x

theorem slotInEpoch_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (slotInEpoch x y z v).toNat = v.toNat % y.toNat := by
  unfold slotInEpoch; bench_arith x

theorem paddedBytes_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (paddedBytes x y z v).toNat = ((x.toNat - 1) / 8 + 1) * 8 := by
  unfold paddedBytes; obtain ⟨hx1, hx2, _⟩ := h; bench_simp; have := ceil_div_eq hx1 (by decide : 1 ≤ 8); omega

end SolanaBenchMatched.Proofs
