/-! What the AMM Arena program must do, and why the arithmetic of the faster lowering
(compiler/sbpf_arena_fast.py) is exact. `ArenaFastPaths.lean` uses this for the
paths of the compiled program. No library, no `sorry`. -/

namespace ArenaFast

/-- The result of a call: error code (0 is success, `none` is an abort), the three words
of the pool, which of the four texts is logged (0 for none) and the logged numbers. -/
structure Outcome where
  code : Option Nat
  flag : Nat
  x : Nat
  y : Nat
  text : Nat
  numbers : List Nat
deriving DecidableEq

/-- The input less the 0.3% fee, as the published specification writes it. -/
def net (a : Nat) : Nat := a - (a / 1000 * 3 + a % 1000 * 3 / 1000)

/-- What a swap decides, on integers without a limit. -/
inductive Swap where
  | fail (code : Nat)
  | abort
  | slippage (out : Nat)
  | done (newIn newOut out : Nat)

def swap (rin rout a least : Nat) : Swap :=
  if a = 0 then .fail 6
  else if 2^64 ≤ rin + net a then .abort
  else
    let out := net a * rout / (rin + net a)
    if 2^64 ≤ out then .abort
    else if out = 0 ∨ rout ≤ out then .fail 7
    else if out < least then .slippage out
    else if 2^64 ≤ rin + a then .abort
    else .done (rin + a) (rout - out) out

/-- The whole program for one account of any data length, in the published order of checks. -/
def amm (accounts writable length ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : Nat) : Outcome :=
  let fail (code : Nat) : Outcome := ⟨some code, flag, x, y, 0, []⟩
  let aborted : Outcome := ⟨none, flag, x, y, 4, []⟩
  if accounts ≠ 1 ∨ writable ≠ 1 ∨ ixlen ≠ 24 then fail 8
  else if ¬ (o0 = p0 ∧ o1 = p1 ∧ o2 = p2 ∧ o3 = p3) then fail 2
  else if length < 24 then fail 8
  else if tag = 0 then
    if flag ≠ 0 then fail 3
    else if a = 0 ∨ b = 0 then fail 6
    else ⟨some 0, 1, a, b, 1, [a, b, 0, 0, 0]⟩
  else if flag = 0 then fail 4
  else if tag = 1 then
    match swap x y a b with
    | .fail code => fail code
    | .abort => aborted
    | .slippage out => ⟨some 5, flag, x, y, 3, [out, b, 0, 0, 0]⟩
    | .done newIn newOut out => ⟨some 0, flag, newIn, newOut, 2, [a, out, newIn, newOut, 0]⟩
  else if tag = 2 then
    match swap y x a b with
    | .fail code => fail code
    | .abort => aborted
    | .slippage out => ⟨some 5, flag, x, y, 3, [out, b, 0, 0, 0]⟩
    | .done newIn newOut out => ⟨some 0, flag, newOut, newIn, 2, [a, out, newIn, newOut, 0]⟩
  else fail 1

/-- 0.3% fee: the net input is one rounded-up division. -/
theorem fee_eq (a : Nat) : net a = (a * 997 + 999) / 1000 := by unfold net; omega

theorem split_le (n rout d : Nat) :
    n / 2^20 * rout / d * 2^20 * d ≤ n * rout := by
  have h1 : n / 2^20 * rout / d * d ≤ n / 2^20 * rout := Nat.div_mul_le_self _ _
  have h2 : n / 2^20 * 2^20 ≤ n := Nat.div_mul_le_self _ _
  calc n / 2^20 * rout / d * 2^20 * d = n / 2^20 * rout / d * d * 2^20 := by
        rw [Nat.mul_right_comm]
    _ ≤ n / 2^20 * rout * 2^20 := Nat.mul_le_mul_right _ h1
    _ = n / 2^20 * 2^20 * rout := by rw [Nat.mul_right_comm]
    _ ≤ n * rout := Nat.mul_le_mul_right _ h2

theorem split_rest (n rout d : Nat) (hd : 0 < d) :
    n * rout < n / 2^20 * rout / d * 2^20 * d + 2^20 * (rout + d) := by
  have h1 : n / 2^20 * rout < n / 2^20 * rout / d * d + d := by
    have h := Nat.div_add_mod (n / 2^20 * rout) d
    have := Nat.mod_lt (n / 2^20 * rout) hd
    rw [Nat.mul_comm d] at h; omega
  have h2 : n ≤ n / 2^20 * 2^20 + 2^20 := by omega
  have h3 : n * rout ≤ (n / 2^20 * 2^20 + 2^20) * rout := Nat.mul_le_mul_right _ h2
  have e1 : (n / 2^20 * 2^20 + 2^20) * rout = n / 2^20 * rout * 2^20 + 2^20 * rout := by
    rw [Nat.add_mul, Nat.mul_right_comm]
  have e2 : n / 2^20 * rout / d * 2^20 * d = n / 2^20 * rout / d * d * 2^20 := by
    rw [Nat.mul_right_comm]
  rw [e2]; rw [e1] at h3
  have h4 := Nat.mul_lt_mul_of_pos_right h1 (show 0 < 2^20 by decide)
  rw [Nat.add_mul] at h4
  rw [Nat.mul_add, Nat.mul_comm (2^20) d]; omega

/-- The two-division quote on wrapping words, exact below two bounds. -/
theorem quote_eq (n rout d : UInt64) (hd : 0 < d.toNat) (hn : n.toNat ≤ d.toNat)
    (hp : n.toNat / 2^20 * rout.toNat < 2^64) (hs : rout.toNat + d.toNat ≤ 2^44) :
    (((n >>> (20 : UInt64)) * rout / d) <<< (20 : UInt64) + (n * rout - ((n >>> (20 : UInt64)) * rout / d) <<< (20 : UInt64) * d) / d).toNat
      = n.toNat * rout.toNat / d.toNat := by
  have hle := split_le n.toNat rout.toNat d.toNat
  have hlt := split_rest n.toNat rout.toNat d.toNat hd
  have hq : n.toNat * rout.toNat / d.toNat ≤ rout.toNat := by
    apply Nat.div_le_of_le_mul; exact Nat.mul_le_mul_right _ hn
  have hr := rout.toNat_lt
  have hTq : n.toNat / 2^20 * rout.toNat / d.toNat * 2^20 ≤ n.toNat * rout.toNat / d.toNat :=
    (Nat.le_div_iff_mul_le hd).2 hle
  have ht : (((n >>> (20 : UInt64)) * rout / d) <<< (20 : UInt64)).toNat = n.toNat / 2^20 * rout.toNat / d.toNat * 2^20 := by
    rw [UInt64.toNat_shiftLeft, UInt64.toNat_div, UInt64.toNat_mul, UInt64.toNat_shiftRight]
    simp only [show (20 : UInt64).toNat % 64 = 20 from rfl, Nat.shiftRight_eq_div_pow, Nat.shiftLeft_eq]
    rw [Nat.mod_eq_of_lt hp]
    exact Nat.mod_eq_of_lt (by omega)
  rw [UInt64.toNat_add, UInt64.toNat_div, UInt64.toNat_sub, UInt64.toNat_mul, UInt64.toNat_mul, ht]
  generalize n.toNat / 2^20 * rout.toNat / d.toNat * 2^20 = T at *
  generalize n.toNat * rout.toNat = P at *
  have hsub : (2^64 - T * d.toNat % 2^64 + P % 2^64) % 2^64 = P - T * d.toNat := by
    generalize T * d.toNat = E at *; omega
  rw [hsub]
  have hsum : T + (P - T * d.toNat) / d.toNat = P / d.toNat := by
    have : P = (P - T * d.toNat) + T * d.toNat := by omega
    conv => rhs; rw [this, Nat.add_mul_div_right _ _ hd]
    omega
  rw [hsum]; exact Nat.mod_eq_of_lt (by omega)

/-- The bound of the hot path gives both bounds of `quote_eq`. -/
theorem sum_bound (n rout s : Nat) (h : n + rout ≤ s) (hs : s < 2^43) : n / 2^20 * rout < 2^64 := by
  have h1 : n / 2^20 * 2^20 ≤ n := Nat.div_mul_le_self _ _
  have h2 : n / 2^20 * rout * 2^20 ≤ n * rout := by
    rw [Nat.mul_right_comm]; exact Nat.mul_le_mul_right _ h1
  have h3 : n * rout < 2^84 := by
    have key : 4 * (n * rout) ≤ (n + rout) * (n + rout) := by
      rcases Nat.le_total n rout with hl | hl <;> obtain ⟨k, rfl⟩ := Nat.exists_eq_add_of_le hl <;>
        simp only [Nat.add_mul, Nat.mul_add, Nat.mul_comm k] <;> have := Nat.zero_le (k * k) <;> omega
    have : (n + rout) * (n + rout) < 2^43 * 2^43 := Nat.mul_lt_mul'' (by omega) (by omega)
    omega
  omega

theorem net_pos (a : Nat) (h : a ≠ 0) : 0 < net a := by unfold net; omega
theorem net_le (a : Nat) : net a ≤ a := by unfold net; omega

theorem fee_word (a : UInt64) (h : a.toNat < 2^54) : ((a * 997 + 999) / 1000).toNat = net a.toNat := by
  rw [fee_eq, UInt64.toNat_div, UInt64.toNat_add, UInt64.toNat_mul]
  simp only [show (997 : UInt64).toNat = 997 from rfl, show (999 : UInt64).toNat = 999 from rfl,
    show (1000 : UInt64).toNat = 1000 from rfl]
  rw [show (a.toNat * 997 % 2^64 + 999) % 2^64 = a.toNat * 997 + 999 by omega]

/-- The fee as the slow path computes it, for every word. -/
theorem fee_slow (a : UInt64) : (a - (a / 1000 * 3 + a % 1000 * 3 / 1000)).toNat = net a.toNat := by
  have := a.toNat_lt
  unfold net
  simp only [UInt64.toNat_sub, UInt64.toNat_add, UInt64.toNat_div, UInt64.toNat_mul, UInt64.toNat_mod,
    show (3 : UInt64).toNat = 3 from rfl, show (1000 : UInt64).toNat = 1000 from rfl]
  rw [show a.toNat / 1000 * 3 % 2^64 = a.toNat / 1000 * 3 by omega,
    show a.toNat % 1000 * 3 % 2^64 = a.toNat % 1000 * 3 by omega,
    show (a.toNat / 1000 * 3 + a.toNat % 1000 * 3 / 1000) % 2^64
      = a.toNat / 1000 * 3 + a.toNat % 1000 * 3 / 1000 by omega]
  omega

/-- What the checks of the hot path establish: every number is the exact one. -/
theorem hot (rin rout a : UInt64) (h1 : ¬ (rin + a).toNat ≤ a.toNat)
    (h2 : ¬ (rin + a + rout).toNat < rout.toNat) (h3 : ((rin + a + rout) >>> (43 : UInt64)).toNat = 0) :
    (rin + a).toNat = rin.toNat + a.toNat ∧ 0 < rin.toNat ∧ rin.toNat + a.toNat < 2^64
    ∧ (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat
    ∧ (((((a * 997 + 999) / 1000) >>> (20 : UInt64)) * rout / (rin + (a * 997 + 999) / 1000)) <<< (20 : UInt64)
        + (((a * 997 + 999) / 1000) * rout
          - ((((a * 997 + 999) / 1000) >>> (20 : UInt64)) * rout / (rin + (a * 997 + 999) / 1000)) <<< (20 : UInt64)
            * (rin + (a * 997 + 999) / 1000)) / (rin + (a * 997 + 999) / 1000)).toNat
      = net a.toNat * rout.toNat / (rin.toNat + net a.toNat) := by
  have := rin.toNat_lt; have := rout.toNat_lt; have := a.toNat_lt; have hn := net_le a.toNat
  rw [UInt64.toNat_add] at h1 h2
  rw [UInt64.toNat_add] at h2
  rw [UInt64.toNat_shiftRight, UInt64.toNat_add, UInt64.toNat_add] at h3
  simp only [show (43 : UInt64).toNat % 64 = 43 from rfl, Nat.shiftRight_eq_div_pow] at h3
  have hs : rin.toNat + a.toNat + rout.toNat < 2^43 := by omega
  have hf := fee_word a (by omega)
  have hd : (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat := by
    rw [UInt64.toNat_add, hf]; omega
  refine ⟨by rw [UInt64.toNat_add]; omega, by omega, by omega, hd, ?_⟩
  rw [← hd, ← hf]
  exact quote_eq _ _ _ (by omega) (by omega)
    (sum_bound _ _ (rin.toNat + a.toNat + rout.toNat) (by omega) hs) (by omega)

/-- The same for the larger pools, where the quote runs on `rout % d`. -/
theorem wide (rin rout a : UInt64) (h0 : (a >>> (54 : UInt64)).toNat = 0) (h1 : ¬ (rin + a).toNat ≤ a.toNat)
    (h2 : ((((rin + (a * 997 + 999) / 1000) >>> (3 : UInt64)) ||| ((a * 997 + 999) / 1000)) >>> (40 : UInt64)).toNat = 0) :
    (rin + a).toNat = rin.toNat + a.toNat ∧ 0 < rin.toNat ∧ rin.toNat + a.toNat < 2^64
    ∧ (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat
    ∧ (((((a * 997 + 999) / 1000) >>> (20 : UInt64)) * (rout % (rin + (a * 997 + 999) / 1000))
            / (rin + (a * 997 + 999) / 1000)) <<< (20 : UInt64)
        + (((a * 997 + 999) / 1000) * (rout % (rin + (a * 997 + 999) / 1000))
          - ((((a * 997 + 999) / 1000) >>> (20 : UInt64)) * (rout % (rin + (a * 997 + 999) / 1000))
              / (rin + (a * 997 + 999) / 1000)) <<< (20 : UInt64)
            * (rin + (a * 997 + 999) / 1000)) / (rin + (a * 997 + 999) / 1000)
        + rout / (rin + (a * 997 + 999) / 1000) * ((a * 997 + 999) / 1000)).toNat
      = net a.toNat * rout.toNat / (rin.toNat + net a.toNat) := by
  have := rin.toNat_lt; have := rout.toNat_lt; have := a.toNat_lt; have hnl := net_le a.toNat
  rw [UInt64.toNat_add] at h1
  rw [UInt64.toNat_shiftRight] at h0
  simp only [show (54 : UInt64).toNat % 64 = 54 from rfl, Nat.shiftRight_eq_div_pow] at h0
  have hf := fee_word a (by omega)
  have hd : (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat := by
    rw [UInt64.toNat_add, hf]; omega
  generalize hN : (a * 997 + 999) / 1000 = n at *
  generalize hD : rin + n = d at *
  have hor : (d.toNat / 2^3 ||| n.toNat) < 2^40 := by
    have := h2
    rw [UInt64.toNat_shiftRight, UInt64.toNat_or, UInt64.toNat_shiftRight] at this
    simp only [show (40 : UInt64).toNat % 64 = 40 from rfl, show (3 : UInt64).toNat % 64 = 3 from rfl,
      Nat.shiftRight_eq_div_pow] at this
    omega
  have hn40 : n.toNat < 2^40 := Nat.lt_of_le_of_lt Nat.right_le_or hor
  have hd43 : d.toNat < 2^43 := by
    have : d.toNat / 2^3 < 2^40 := Nat.lt_of_le_of_lt Nat.left_le_or hor
    omega
  have hdp : 0 < d.toNat := by omega
  have hr : (rout % d).toNat = rout.toNat % d.toNat := UInt64.toNat_mod _ _
  have hrl := Nat.mod_lt rout.toNat hdp
  have hq := quote_eq n (rout % d) d hdp (by omega)
    (by rw [hr]
        calc n.toNat / 2^20 * (rout.toNat % d.toNat) < 2^20 * 2^43 :=
              Nat.mul_lt_mul'' (by omega) (by omega)
          _ < 2^64 := by decide)
    (by rw [hr]; omega)
  refine ⟨by rw [UInt64.toNat_add]; omega, by omega, by omega, hd, ?_⟩
  rw [UInt64.toNat_add, hq, hr, UInt64.toNat_mul, UInt64.toNat_div, ← hd, ← hf]
  have key : n.toNat * (rout.toNat % d.toNat) / d.toNat + rout.toNat / d.toNat * n.toNat
      = n.toNat * rout.toNat / d.toNat := by
    have e : n.toNat * rout.toNat
        = n.toNat * (rout.toNat % d.toNat) + (rout.toNat / d.toNat * n.toNat) * d.toNat := by
      conv => lhs; rw [← Nat.div_add_mod rout.toNat d.toNat]
      rw [Nat.mul_add, Nat.add_comm]; congr 1
      rw [Nat.mul_comm d.toNat, ← Nat.mul_assoc, Nat.mul_comm n.toNat]
    rw [e, Nat.add_mul_div_right _ _ hdp]
  have hle : n.toNat * rout.toNat / d.toNat ≤ rout.toNat := by
    apply Nat.div_le_of_le_mul; exact Nat.mul_le_mul_right _ (by omega)
  have : rout.toNat / d.toNat * n.toNat < 2^64 :=
    Nat.lt_of_le_of_lt (Nat.le_trans (Nat.le_add_left _ _) (Nat.le_of_eq key))
      (Nat.lt_of_le_of_lt hle rout.toNat_lt)
  rw [Nat.mod_eq_of_lt this, key]; exact Nat.mod_eq_of_lt (by omega)

/-- With something in the input reserve, a quote is below the output reserve. -/
theorem below (n rin rout : Nat) (hr : 0 < rin) (ho : 0 < rout) : n * rout / (rin + n) < rout := by
  rw [Nat.div_lt_iff_lt_mul (by omega), Nat.mul_comm rout]
  exact Nat.mul_lt_mul_of_pos_right (by omega) ho

theorem empty (n rin rout : Nat) (h : n = 0 ∨ rout = 0) : n * rout / (rin + n) = 0 := by
  rcases h with h | h <;> simp [h]

/-- What the slow path knows before it divides. -/
theorem slow (rin a : UInt64) :
    (rin + (a - (a / 1000 * 3 + a % 1000 * 3 / 1000))).toNat = (rin.toNat + net a.toNat) % 2^64
    ∧ (a - (a / 1000 * 3 + a % 1000 * 3 / 1000)).toNat = net a.toNat :=
  ⟨by rw [UInt64.toNat_add, fee_slow], fee_slow a⟩

theorem sub_word (a b : UInt64) (h : b.toNat ≤ a.toNat) : (a - b).toNat = a.toNat - b.toNat := by
  have := a.toNat_lt; have := b.toNat_lt; rw [UInt64.toNat_sub]; omega

/-- Compares one path with the specification, once its numbers are known: `omega` decides
each test of the specification from the branches that the path took. -/
macro "arena_path" : tactic => `(tactic| (
  first
  | (exfalso; omega)
  | (repeat (first | rw [ite_eq_left (by omega)] | rw [ite_eq_right (by omega)])
     all_goals simp only [Outcome.mk.injEq, List.cons.injEq, and_true, true_and]
     all_goals omega)))


/-- Exact 128-bit quotient helper contract for the pinned `slow_muldiv` subroutine. -/
def muldivQ (n rout d : UInt64) : UInt64 :=
  UInt64.ofNat (n.toNat * rout.toNat / d.toNat)

theorem muldivQ_toNat (n rout d : UInt64) (h : n.toNat * rout.toNat / d.toNat < 2^64) :
    (muldivQ n rout d).toNat = n.toNat * rout.toNat / d.toNat := by
  simp only [muldivQ, UInt64.toNat_ofNat', Nat.mod_eq_of_lt h]

/-- Arithmetic proof for Tier 2a of `slow_muldiv` (when the high 64 bits of `a * b` are 0). -/
theorem muldiv_tier2a_eq (lo d : Nat) : (0 * 2^64 + lo) / d = lo / d := by simp

/-- Arithmetic proof for Tier 2b of `slow_muldiv` (when `hi < qb = (2^64 - 1) / d`). -/
theorem muldiv_tier2b_eq (hi lo d : Nat) (hd : 0 < d) :
    (hi * 2^64 + lo) / d =
      hi * ((2^64 - 1) / d) + lo / d + (hi * (2^64 - (2^64 - 1) / d * d) + lo % d) / d := by
  have hqle : (2^64 - 1) / d * d ≤ 2^64 :=
    Nat.le_trans (Nat.div_mul_le_self (2^64 - 1) d) (by decide)
  have hsplit : 2^64 = (2^64 - 1) / d * d + (2^64 - (2^64 - 1) / d * d) := by omega
  have hlo : lo = lo / d * d + lo % d := by
    have := Nat.div_add_mod lo d
    rw [Nat.mul_comm] at this; omega
  have hnum : hi * 2^64 + lo =
      (hi * (2^64 - (2^64 - 1) / d * d) + lo % d) + (hi * ((2^64 - 1) / d) + lo / d) * d := by
    conv => lhs; rw [hsplit, hlo]
    rw [Nat.mul_add, Nat.add_mul, Nat.mul_assoc]
    omega
  rw [hnum, Nat.add_mul_div_right _ _ hd]
  omega

/-- What the wide-to-slow-divide path knows before calling `slow_muldiv`. -/
theorem wide_slow (rin a : UInt64) (h0 : (a >>> (54 : UInt64)).toNat = 0)
    (h1 : ¬ (rin + a).toNat ≤ a.toNat) :
    (rin + a).toNat = rin.toNat + a.toNat ∧ 0 < rin.toNat ∧ rin.toNat + a.toNat < 2^64
    ∧ ((a * 997 + 999) / 1000).toNat = net a.toNat
    ∧ (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat := by
  have := rin.toNat_lt; have := a.toNat_lt; have hn := net_le a.toNat
  rw [UInt64.toNat_add] at h1
  rw [UInt64.toNat_shiftRight] at h0
  simp only [show (54 : UInt64).toNat % 64 = 54 from rfl, Nat.shiftRight_eq_div_pow] at h0
  have hf := fee_word a (by omega)
  have hd : (rin + (a * 997 + 999) / 1000).toNat = rin.toNat + net a.toNat := by
    rw [UInt64.toNat_add, hf]; omega
  exact ⟨by rw [UInt64.toNat_add]; omega, by omega, by omega, hf, hd⟩

end ArenaFast
