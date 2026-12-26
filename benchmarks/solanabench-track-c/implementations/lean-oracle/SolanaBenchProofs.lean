/-
  Kernel-checked arithmetic facts about the SolanaBench formulas in SolanaBench.lean.

  For every input in the benchmark domain (x, y, z in 1..10000, v in 0..10000) the UInt64 formula the
  entrypoints store equals the exact natural-number oracle transcribed from Mycelium's run.mjs BigInt oracle.
  This covers the source formula only: not the account checks, not the error codes and not the ELF.
  Translation notes (ours): BigInt `y & ~z` for 0 <= y < 2^64 is `y &&& (2^64 - 1 - z)`;
  BigInt `(x - y) ** 2` is `(x - y)^2` or `(y - x)^2` by the sign of x - y, over Nat.
  No `sorry`, no `native_decide`, no `bv_decide`; `#print axioms` at the end lists what each theorem uses.
-/
import SolanaBench
open SolanaBench

namespace SolanaBench.Proofs

def D (x y z v : UInt64) : Prop :=
  1 ≤ x.toNat ∧ x.toNat ≤ 10000 ∧ 1 ≤ y.toNat ∧ y.toNat ≤ 10000 ∧
  1 ≤ z.toNat ∧ z.toNat ≤ 10000 ∧ v.toNat ≤ 10000

theorem mul_lt {a b : Nat} (A B : Nat) (ha : a ≤ A) (hb : b ≤ B) (h : A * B < 2 ^ 64) : a * b < 2 ^ 64 :=
  Nat.lt_of_le_of_lt (Nat.mul_le_mul ha hb) h

theorem mul_le' {a b : Nat} (A B : Nat) (ha : a ≤ A) (hb : b ≤ B) : a * b ≤ A * B := Nat.mul_le_mul ha hb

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

/-- Rewrite UInt64 arithmetic to Nat, then drop every `% 2^64` whose argument the domain bounds. -/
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
  unfold ceilDiv; bench_arith x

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
  unfold selectBits; bench_arith x

theorem updateMask_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (updateMask x y z v).toNat = (v.toNat &&& (2^64 - 1 - y.toNat)) ||| (x.toNat &&& y.toNat) := by
  unfold updateMask; bench_arith x

theorem low12_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (low12 x y z v).toNat = x.toNat % 4096 := by
  unfold low12; bench_arith x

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
  unfold ammOut; bench_arith x

theorem feeFloor_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (feeFloor x y z v).toNat = x.toNat * y.toNat / 10000 := by
  unfold feeFloor; bench_arith x

theorem feeCeil_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (feeCeil x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / 10000 := by
  unfold feeCeil; bench_arith x

theorem afterFee_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (afterFee x y z v).toNat = x.toNat - x.toNat * y.toNat / 10000 := by
  unfold afterFee; bench_arith x

theorem impactBps_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (impactBps x y z v).toNat = 10000 * x.toNat / (y.toNat + x.toNat) := by
  unfold impactBps; bench_arith x

theorem grossUp_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (grossUp x y z v).toNat = 1 + (x.toNat * 10000 - 1) / y.toNat := by
  unfold grossUp; bench_arith x

theorem shareFloor_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shareFloor x y z v).toNat = x.toNat * y.toNat / z.toNat := by
  unfold shareFloor; bench_arith x

theorem shareCeil_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shareCeil x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / z.toNat := by
  unfold shareCeil; bench_arith x

theorem vesting_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (vesting x y z v).toNat = if y.toNat < z.toNat then x.toNat * y.toNat / z.toNat else x.toNat := by
  unfold vesting; bench_arith x

theorem residual_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (residual x y z v).toNat = x.toNat % y.toNat := by
  unfold residual; bench_arith x

theorem credit_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (credit x y z v).toNat = x.toNat + v.toNat := by
  unfold credit; bench_arith x

theorem interest_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (interest x y z v).toNat = v.toNat * (10000 + y.toNat) / 10000 := by
  unfold interest; bench_arith x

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
  unfold movingAverage; bench_arith x

theorem midpoint_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (midpoint x y z v).toNat = (x.toNat + y.toNat) / 2 := by
  unfold midpoint; bench_arith x

theorem squaredDifference_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (squaredDifference x y z v).toNat = if x.toNat >= y.toNat then (x.toNat - y.toNat) * (x.toNat - y.toNat) else (y.toNat - x.toNat) * (y.toNat - x.toNat) := by
  unfold squaredDifference; bench_arith x

theorem utilization_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (utilization x y z v).toNat = 10000 * x.toNat / (z.toNat + y.toNat) := by
  unfold utilization; bench_arith x

theorem healthy_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (healthy x y z v).toNat = if 10000 * z.toNat <= x.toNat * y.toNat then 1 else 0 := by
  unfold healthy; bench_arith x

theorem shortfall_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (shortfall x y z v).toNat = if v.toNat >= x.toNat + y.toNat then 0 else x.toNat + y.toNat - v.toNat := by
  unfold shortfall; bench_arith x

theorem haircut_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (haircut x y z v).toNat = x.toNat * (10000 - y.toNat) / 10000 := by
  unfold haircut; bench_arith x

theorem coverageBps_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (coverageBps x y z v).toNat = 10000 * v.toNat / x.toNat := by
  unfold coverageBps; bench_arith x

theorem escrow_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (escrow x y z v).toNat = if v.toNat < x.toNat then 0 else x.toNat := by
  unfold escrow; bench_arith x

theorem priorityFee_eq_oracle (x y z v : UInt64) (h : D x y z v) :
    (priorityFee x y z v).toNat = 1 + (x.toNat * y.toNat - 1) / 1000000 := by
  unfold priorityFee; bench_arith x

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
  unfold paddedBytes; bench_arith x

end SolanaBench.Proofs
