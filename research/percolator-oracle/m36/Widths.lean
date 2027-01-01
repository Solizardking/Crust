import Schedules
/-!
From the model of M35 to the numbers that the engine really has.

`Schedules.lean` counts in whole numbers without limits. The engine counts in `i128` and `u128`, takes a short way when a product fits and a long way
when it does not, and refuses when an answer does not fit. Below are its functions, line by line, from `aeyakovenko/percolator` (Apache-2.0) at
7a712baa792667be0dc99bdba779effb97108508: `floor_div_signed_conservative_i128`, `scaled_adl_delta_fast`, `wide_signed_mul_div_floor_from_k_pair`,
`f_snap_after_settlement`, `f_snap_residual_is_sub_atom` and the order in which `leg_kf_delta_components_for_settlement_from_asset` calls them.

Proved: whenever this answers, it answers what the model says (`fixed_is_model`). With the engine's largest position and indexes up to 2^125 it always
answers (`fixed_answers`). So the theorems about schedules hold for these numbers too (`no_schedule_makes_money_fixed`).

Written by hand. `differential.py` runs this file beside the real Rust functions. The 256-bit division inside is taken as exact division, which upstream
has proved for its own code (C2 and E5 in its ledger). `none` stands for an error as well as for a panic.
-/
namespace Crust.Widths
open Crust.Schedules

def POS : Int := 1000000
def ONE : Int := 1000000000000000
def i128 (v : Int) : Option Int := if -2^127 ≤ v ∧ v < 2^127 then some v else none
def u128 (v : Int) : Option Int := if 0 ≤ v ∧ v < 2^128 then some v else none

/-- `floor_div_signed_conservative_i128`. The quotient and remainder of Rust are those of the size without the sign. -/
def floorDiv (n d : Int) : Int :=
  if n = 0 then 0
  else if 0 < n then n / d
  else -(if (-n) % d ≠ 0 then (-n) / d + 1 else (-n) / d)

/-- `scaled_adl_delta_fast`. Here `none` means: take the long way. Rust's `/` and `%` round toward zero, as `tdiv` and `tmod` do. -/
def fast (basis aBasis before now : Int) : Option Int :=
  if basis = 0 then some 0
  else if aBasis ≠ ONE then none
  else do
    let delta ← i128 (now - before)
    if delta.tmod ONE ≠ 0 then
      let b ← i128 basis
      let n ← i128 (delta * b)
      let den ← u128 (ONE * POS)
      some (floorDiv n den)
    else
      let b ← i128 basis
      let n ← i128 (delta.tdiv ONE * b)
      some (floorDiv n POS)

/-- The answer of the long way without its sign: one more when something is left and the index fell. -/
def size (basis d den : Int) : Int := if d < 0 ∧ basis * d.natAbs % den ≠ 0 then basis * d.natAbs / den + 1 else basis * d.natAbs / den

/-- `wide_signed_mul_div_floor_from_k_pair`. The difference and the product fit in 256 bits. -/
def wide (basis before now den : Int) : Option Int :=
  if now - before = 0 ∨ basis = 0 then some 0
  else if size basis (now - before) den < 2^127 then some (if now - before < 0 then -size basis (now - before) den else size basis (now - before) den)
  else none

/-- `f_snap_residual_is_sub_atom` -/
def subAtom (basis aBasis snap target : Int) : Option Bool :=
  if snap = target then some true
  else if basis = 0 ∨ target < snap then some false
  else do
    let gap ← i128 (target - snap)
    let den ← u128 (aBasis * POS)
    some (match u128 (gap * basis) with
      | some value => value < den
      | none => false)

/-- "Signed ceil of f_delta * den / abs_basis" in `f_snap_after_settlement`, from the quotient and whether something is left. -/
def stepOf (delta q : Int) (left : Bool) : Option Int :=
  match decide (0 ≤ delta), left with
  | true, true => (u128 (q + 1)).bind i128
  | true, false => i128 q
  | false, _ => (i128 q).bind fun q => i128 (-q)

/-- `f_snap_after_settlement` -/
def snapAfter (basis aBasis snap now delta : Int) : Option Int :=
  if basis = 0 ∨ snap = now then some now
  else do
    let den ← u128 (aBasis * POS)
    let p := (delta.natAbs : Int) * den
    let q ← u128 (p / basis)
    let step ← stepOf delta q (p % basis ≠ 0)
    let next ← i128 (snap + step)
    if now < next then none
    else if (← subAtom basis aBasis next now) then some next else none

/-- `leg_kf_delta_components_for_settlement_from_asset`, once the two indexes of this moment are read: what the price and the funding pay, and the new mark. -/
def settleFixed (basis aBasis k f kNow fNow : Int) : Option (Int × Int × Int) := do
  let den ← u128 (aBasis * POS)
  let price ← fast basis aBasis k kNow <|> wide basis k kNow den
  let funding ← fast basis aBasis f fNow <|> wide basis f fNow den
  let net ← i128 (price + funding)
  if net = -2^127 then none
  else
    let next ← snapAfter basis aBasis f fNow funding
    some (price, funding, next)

theorem of_i128 {v w : Int} (h : i128 v = some w) : w = v ∧ -2^127 ≤ v ∧ v < 2^127 := by
  unfold i128 at h; split at h <;> simp_all
theorem of_u128 {v w : Int} (h : u128 v = some w) : w = v ∧ 0 ≤ v ∧ v < 2^128 := by
  unfold u128 at h; split at h <;> simp_all
theorem i128_ok {v : Int} (a : -2^127 ≤ v) (b : v < 2^127) : i128 v = some v := ite_eq_left ⟨a, b⟩
theorem u128_ok {v : Int} (a : 0 ≤ v) (b : v < 2^128) : u128 v = some v := ite_eq_left ⟨a, b⟩

/-- The size without the sign, divided and then turned around, is the floor. -/
theorem floor_of_neg (n d : Int) (hd : 0 < d) : -(if (-n) % d ≠ 0 then (-n) / d + 1 else (-n) / d) = n / d := by
  have a := Int.mul_ediv_add_emod (-n) d
  have b := Int.emod_nonneg (-n) (Int.ne_of_gt hd)
  have c := Int.emod_lt_of_pos (-n) hd
  have e := Int.mul_ediv_add_emod n d
  have f := Int.emod_nonneg n (Int.ne_of_gt hd)
  have g := Int.emod_lt_of_pos n hd
  have key : ∀ x y : Int, d * x < d * y + d → d * y < d * x + d → x = y := by
    intro x y h₁ h₂
    have p : d * x < d * (y + 1) := by rw [Int.mul_add]; omega
    have q : d * y < d * (x + 1) := by rw [Int.mul_add]; omega
    have := Int.lt_of_mul_lt_mul_left p (Int.le_of_lt hd)
    have := Int.lt_of_mul_lt_mul_left q (Int.le_of_lt hd)
    omega
  split
  · apply key <;> (rw [Int.mul_neg, Int.mul_add]; omega)
  · apply key <;> (rw [Int.mul_neg]; omega)

theorem floorDiv_exact (n d : Int) (hd : 0 < d) : floorDiv n d = n / d := by
  unfold floorDiv
  split
  · simp_all
  · split
    · rfl
    · exact floor_of_neg n d hd

theorem fast_exact {basis aBasis before now v : Int} (h : fast basis aBasis before now = some v) : v = basis * (now - before) / (aBasis * POS) := by
  unfold fast at h
  split at h
  · rename_i z; rw [z] at *; simpa using h.symm
  split at h
  · simp at h
  rename_i one
  have one : aBasis = ONE := by simpa using one
  subst one
  simp only [Option.bind_eq_bind, Option.bind_eq_some_iff] at h
  obtain ⟨delta, hdelta, h⟩ := h
  obtain ⟨rfl, -⟩ := of_i128 hdelta
  split at h
  · obtain ⟨b, hb, n, hn, den, hden, h⟩ := by simpa only [Option.bind_eq_some_iff] using h
    have hb := (of_i128 hb).1
    obtain ⟨rfl, -⟩ := of_i128 hn
    obtain ⟨rfl, -⟩ := of_u128 hden
    rw [floorDiv_exact _ _ (by decide)] at h
    rw [Int.mul_comm basis, ← hb]; exact (Option.some.inj h).symm
  · rename_i whole
    obtain ⟨b, hb, n, hn, h⟩ := by simpa only [Option.bind_eq_some_iff] using h
    have hb := (of_i128 hb).1
    obtain ⟨rfl, -⟩ := of_i128 hn
    rw [floorDiv_exact _ _ (by decide)] at h
    have whole : (now - before).tmod ONE = 0 := by simpa using whole
    have split := Int.mul_tdiv_add_tmod (now - before) ONE
    rw [whole, Int.add_zero] at split
    have e : basis * (now - before) = ONE * ((now - before).tdiv ONE * basis) := by
      conv => lhs; rw [← split]
      rw [Int.mul_comm basis, Int.mul_assoc]
    rw [e, Int.mul_ediv_mul_of_pos _ _ (by decide), ← hb]
    exact (Option.some.inj h).symm

theorem size_value (basis d den : Int) (hd : 0 < den) : (if d < 0 then -size basis d den else size basis d den) = basis * d / den := by
  by_cases neg : d < 0
  · have e : basis * (d.natAbs : Int) = -(basis * d) := by rw [show (d.natAbs : Int) = -d by omega, Int.mul_neg]
    simp only [size, neg, true_and, ite_true, e]
    exact floor_of_neg _ _ hd
  · have e : (d.natAbs : Int) = d := by omega
    simp only [size, neg, false_and, ite_false, e]

theorem wide_exact {basis before now den v : Int} (hd : 0 < den) (h : wide basis before now den = some v) : v = basis * (now - before) / den := by
  unfold wide at h
  split at h
  · rename_i z; rcases z with z | z <;> (rw [z]; simpa using h.symm)
  · split at h
    · rw [← size_value _ _ _ hd]; exact (Option.some.inj h).symm
    · simp at h

theorem step_exact {delta basis den step q : Int} (hb : 0 < basis) (hq : u128 ((delta.natAbs : Int) * den / basis) = some q)
    (h : stepOf delta q ((delta.natAbs : Int) * den % basis ≠ 0) = some step) : step = up (delta * den) basis := by
  obtain ⟨rfl, -⟩ := of_u128 hq
  unfold stepOf at h
  by_cases pos : 0 ≤ delta
  · rw [show ((delta.natAbs : Int)) = delta by omega] at h
    have f := floor_of_neg (-(delta * den)) basis hb
    rw [Int.neg_neg] at f
    unfold up; rw [← f, Int.neg_neg]
    by_cases r : delta * den % basis = 0
    · simp only [pos, r, ne_eq, not_true_eq_false, decide_true, decide_false, ite_false] at h ⊢
      exact (of_i128 h).1
    · simp only [pos, r, ne_eq, not_false_eq_true, decide_true, ite_true, Option.bind_eq_some_iff] at h ⊢
      obtain ⟨s, hs, h⟩ := h
      obtain ⟨rfl, -⟩ := of_u128 hs
      exact (of_i128 h).1
  · rw [show ((delta.natAbs : Int)) = -delta by omega] at h
    simp only [pos, decide_false, Option.bind_eq_some_iff] at h
    obtain ⟨s, hs, h⟩ := h
    obtain ⟨rfl, -⟩ := of_i128 hs
    obtain ⟨rfl, -⟩ := of_i128 h
    unfold up; rw [Int.neg_mul]

/-- The mark moves by exactly what the model says. -/
theorem snap_exact {basis aBasis snap now delta next : Int} (hb : 0 < basis) (exact : delta = basis * (now - snap) / (aBasis * POS))
    (h : snapAfter basis aBasis snap now delta = some next) : next = snap + up (delta * (aBasis * POS)) basis := by
  unfold snapAfter at h
  split at h
  · rename_i z
    rcases z with z | z
    · omega
    · have z0 : delta = 0 := by rw [exact, z]; simp
      simp [z0, up, z] at h ⊢; exact h.symm
  simp only [Option.bind_eq_bind, Option.bind_eq_some_iff] at h
  obtain ⟨den, hden, q, hq, step, hstep, n, hn, h⟩ := h
  obtain ⟨rfl, -⟩ := of_u128 hden
  obtain ⟨rfl, -⟩ := of_i128 hn
  have same : next = snap + step := by
    split at h
    · simp at h
    · obtain ⟨b, -, h⟩ := Option.bind_eq_some_iff.mp h
      split at h
      · exact (Option.some.inj h).symm
      · simp at h
  rw [same, step_exact hb hq hstep]

theorem way_exact {basis aBasis before now v : Int} (hd : 0 < aBasis * POS) (h : (fast basis aBasis before now <|> wide basis before now (aBasis * POS)) = some v) :
    v = basis * (now - before) / (aBasis * POS) := by
  cases f : fast basis aBasis before now with
  | some w => rw [f] at h; exact fast_exact (f.trans h)
  | none => rw [f] at h; exact wide_exact hd h

/-- **Whenever the engine's numbers give an answer, it is the answer of the model.** -/
theorem fixed_is_model {basis aBasis k f kNow fNow price funding next : Int} (hb : 0 < basis) (ha : 0 < aBasis)
    (h : settleFixed basis aBasis k f kNow fNow = some (price, funding, next)) (got : Int) :
    settle (aBasis * POS) ⟨basis, k, f, got⟩ (kNow, fNow) = ⟨basis, kNow, next, got + price + funding⟩ := by
  have hd : 0 < aBasis * POS := Int.mul_pos ha (by decide)
  simp only [settleFixed, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
  obtain ⟨den, hden, p, hp, q, hq, net, -, h⟩ := h
  obtain ⟨rfl, -⟩ := of_u128 hden
  split at h
  · simp at h
  obtain ⟨n, hn, h⟩ := by simpa only [Option.bind_eq_some_iff] using h
  obtain ⟨rfl, rfl, rfl⟩ : p = price ∧ q = funding ∧ n = next := by simpa using h
  have a := way_exact hd hp
  have b := way_exact hd hq
  have c := snap_exact hb b hn
  simp only [settle, ← a, ← b, ← c]

/-- The most that one position and two far-apart indexes can give is far from the limit. Upstream lists this as P13 and P14, attempted. -/
theorem way_answers {basis before now : Int} (hb : 0 ≤ basis) (limit : basis ≤ 100000000000000) (far : (now - before).natAbs < 2^128) :
    (fast basis ONE before now <|> wide basis before now (ONE * POS)) = some (basis * (now - before) / (ONE * POS)) := by
  have hd : 0 < ONE * POS := by decide
  cases f : fast basis ONE before now with
  | some w => rw [fast_exact f]; rfl
  | none =>
    have top : basis * ((now - before).natAbs : Int) ≤ 100000000000000 * 2^128 :=
      Int.mul_le_mul limit (by omega) (by omega) (by decide)
    have low : 0 ≤ basis * ((now - before).natAbs : Int) := Int.mul_nonneg hb (by omega)
    have fits : size basis (now - before) (ONE * POS) < 2^127 := by
      have := Int.ediv_le_ediv hd top
      have : (100000000000000 * 2^128 : Int) / (ONE * POS) + 1 < 2^127 := by decide
      unfold size; split <;> omega
    show wide basis before now (ONE * POS) = _
    unfold wide
    split
    · rename_i z; rcases z with z | z <;> simp [z]
    · rw [size_value _ _ _ hd]

theorem small {basis d : Int} (hb : 0 ≤ basis) (limit : basis ≤ 100000000000000) (far : d.natAbs < 2^128) : (basis * d / (ONE * POS)).natAbs < 2^110 := by
  have hd : 0 < ONE * POS := by decide
  have top : basis * d ≤ 100000000000000 * 2^128 := by
    have : basis * d ≤ basis * 2^128 := Int.mul_le_mul_of_nonneg_left (by omega) hb
    have : basis * 2^128 ≤ 100000000000000 * 2^128 := Int.mul_le_mul_of_nonneg_right limit (by decide)
    omega
  have low : -(100000000000000 * 2^128) ≤ basis * d := by
    have : basis * (-2^128) ≤ basis * d := Int.mul_le_mul_of_nonneg_left (by omega) hb
    have : basis * 2^128 ≤ 100000000000000 * 2^128 := Int.mul_le_mul_of_nonneg_right limit (by decide)
    omega
  have a := Int.ediv_le_ediv hd top
  have b := Int.ediv_le_ediv hd low
  have c : (100000000000000 * 2^128 : Int) / (ONE * POS) < 2^110 := by decide
  have e : -2^110 < -(100000000000000 * 2^128 : Int) / (ONE * POS) := by decide
  omega

/-- **For every position that the engine allows, and indexes up to 2^125, the settlement gives an answer.** Nothing refuses, nothing overflows. -/
theorem fixed_answers {basis k f kNow fNow : Int} (hb : 0 < basis) (limit : basis ≤ 100000000000000)
    (hk : (kNow - k).natAbs < 2^128) (hf : f.natAbs ≤ 2^125) (hn : fNow.natAbs ≤ 2^125) :
    ∃ price funding next, settleFixed basis ONE k f kNow fNow = some (price, funding, next) := by
  have hd : 0 < ONE * POS := by decide
  have p := way_answers (Int.le_of_lt hb) limit hk
  have q := way_answers (basis := basis) (before := f) (now := fNow) (Int.le_of_lt hb) limit (by omega)
  have ps := small (Int.le_of_lt hb) limit hk
  have qs := small (basis := basis) (d := fNow - f) (Int.le_of_lt hb) limit (by omega)
  have step := settle_step (ONE * POS) ⟨basis, k, f, 0⟩ (kNow, fNow) hd hb
  obtain ⟨-, -, keep, less⟩ := step
  simp only [settle] at keep less
  generalize hdelta : basis * (fNow - f) / (ONE * POS) = delta at *
  have u := up_bounds (delta * (ONE * POS)) basis hb
  generalize hup : up (delta * (ONE * POS)) basis = s at *
  have gap0 : 0 ≤ fNow - (f + s) := by
    have : basis * (-1) < basis * (fNow - (f + s)) := by omega
    have := Int.lt_of_mul_lt_mul_left this (Int.le_of_lt hb); omega
  have gap1 : fNow - (f + s) < ONE * POS := by
    have : 1 * (fNow - (f + s)) ≤ basis * (fNow - (f + s)) := Int.mul_le_mul_of_nonneg_right (by omega) gap0
    omega
  have den : (ONE * POS : Int) < 2^70 := by decide
  have snap : snapAfter basis ONE f fNow delta = some (f + s) := by
    unfold snapAfter
    split
    · rename_i z
      rcases z with z | z
      · omega
      · have z0 : delta = 0 := by rw [← hdelta, z]; simp
        rw [z0] at hup; simp [up] at hup; rw [z, ← hup]; simp
    have den' : u128 (ONE * POS) = some (ONE * POS) := by decide
    have tail : (do
        let next ← i128 (f + s)
        if fNow < next then none
        else if (← subAtom basis ONE next fNow) then some next else none : Option Int) = some (f + s) := by
      rw [i128_ok (by omega) (by omega)]
      simp only [Option.bind_eq_bind, Option.bind_some]
      rw [ite_eq_right (by omega)]
      have sub : subAtom basis ONE (f + s) fNow = some true := by
        unfold subAtom
        split
        · rfl
        · rw [ite_eq_right (by omega), i128_ok (by omega) (by omega), den']
          simp only [Option.bind_eq_bind, Option.bind_some]
          rw [Int.mul_comm, u128_ok keep (by omega)]
          simp [less]
      rw [sub]; rfl
    rw [den']
    simp only [Option.bind_eq_bind, Option.bind_some]
    have q0 : 0 ≤ (delta.natAbs : Int) * (ONE * POS) / basis := Int.ediv_nonneg (Int.mul_nonneg (by omega) (by decide)) (Int.le_of_lt hb)
    have both : ∃ q, u128 ((delta.natAbs : Int) * (ONE * POS) / basis) = some q ∧ stepOf delta q ((delta.natAbs : Int) * (ONE * POS) % basis ≠ 0) = some s := by
      by_cases pos : 0 ≤ delta
      · rw [show ((delta.natAbs : Int)) = delta by omega] at q0 ⊢
        have fl := floor_of_neg (-(delta * (ONE * POS))) basis hb
        rw [Int.neg_neg] at fl
        have s' : s = if delta * (ONE * POS) % basis ≠ 0 then delta * (ONE * POS) / basis + 1 else delta * (ONE * POS) / basis := by
          rw [← hup]; unfold up; rw [← fl, Int.neg_neg]
        refine ⟨_, u128_ok q0 (by split at s' <;> omega), ?_⟩
        unfold stepOf
        by_cases r : delta * (ONE * POS) % basis = 0
        · simp only [pos, r, ne_eq, not_true_eq_false, decide_true, decide_false, ite_false] at s' ⊢
          rw [← s', i128_ok (by omega) (by omega)]
        · simp only [pos, r, ne_eq, not_false_eq_true, decide_true, ite_true] at s' ⊢
          rw [← s', u128_ok (by omega) (by omega)]
          exact i128_ok (by omega) (by omega)
      · rw [show ((delta.natAbs : Int)) = -delta by omega] at q0 ⊢
        have s' : s = -(-delta * (ONE * POS) / basis) := by rw [← hup]; unfold up; rw [Int.neg_mul]
        refine ⟨_, u128_ok q0 (by omega), ?_⟩
        unfold stepOf
        simp only [pos, decide_false]
        rw [i128_ok (by omega) (by omega)]
        simp only [Option.bind_some]
        rw [← s']
        exact i128_ok (by omega) (by omega)
    obtain ⟨q, hq, hs⟩ := both
    rw [hq]
    simp only [Option.bind_some]
    rw [hs]
    exact tail
  refine ⟨basis * (kNow - k) / (ONE * POS), delta, f + s, ?_⟩
  unfold settleFixed
  rw [show u128 (ONE * POS) = some (ONE * POS) by decide]
  simp only [Option.bind_eq_bind, Option.bind_some]
  rw [p]
  simp only [Option.bind_some]
  rw [q]
  simp only [Option.bind_some]
  rw [i128_ok (by omega) (by omega)]
  simp only [Option.bind_some]
  rw [ite_eq_right (by omega), snap]
  rfl

/-- One position through all its settlements, in the engine's numbers. Any refusal ends it. -/
def runFixed (aBasis : Int) (x : Leg) : List (Int × Int) → Option Leg
  | [] => some x
  | now :: rest => do
    let (price, funding, next) ← settleFixed x.size aBasis x.k x.f now.1 now.2
    runFixed aBasis { x with k := now.1, f := next, got := x.got + price + funding } rest

theorem run_fixed_is_model {aBasis : Int} (ha : 0 < aBasis) : ∀ (moments : List (Int × Int)) (x y : Leg), 0 < x.size →
    runFixed aBasis x moments = some y → y = run (aBasis * POS) x moments := by
  intro moments
  induction moments with
  | nil => intro x y _ h; simpa [runFixed, run] using h.symm
  | cons now rest ih =>
    intro x y hs h
    simp only [runFixed, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
    obtain ⟨⟨price, funding, next⟩, one, h⟩ := h
    have m := fixed_is_model hs ha one x.got
    have r := ih ⟨x.size, now.1, next, x.got + price + funding⟩ y hs h
    rw [r]
    show _ = run (aBasis * POS) (settle (aBasis * POS) x now) rest
    rw [show settle (aBasis * POS) x now = settle (aBasis * POS) ⟨x.size, x.k, x.f, x.got⟩ (now.1, now.2) from rfl, m]

/-- What all positions got in the engine's numbers, or `none` if any settlement refused. -/
def totalFixed (aBasis : Int) (first last : Int × Int) : List Place → Option Int
  | [] => some 0
  | p :: rest => do
    let y ← runFixed aBasis ⟨p.size, (turned p.side first).1, (turned p.side first).2, 0⟩ (p.moments ++ [turned p.side last])
    let others ← totalFixed aBasis first last rest
    some (y.got + others)

theorem total_fixed_is_model {aBasis : Int} (ha : 0 < aBasis) (first last : Int × Int) : ∀ (all : List Place) (sum : Int), (∀ p ∈ all, 0 < p.size) →
    totalFixed aBasis first last all = some sum → sum = total (aBasis * POS) first last all := by
  intro all
  induction all with
  | nil => intro sum _ h; simpa [totalFixed, total] using h.symm
  | cons p rest ih =>
    intro sum sizes h
    simp only [totalFixed, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
    obtain ⟨y, hy, others, ho, h⟩ := h
    have a := run_fixed_is_model ha _ _ y (sizes p List.mem_cons_self) hy
    have b := ih others (fun q m => sizes q (List.mem_cons_of_mem _ m)) ho
    rw [← Option.some.inj h, a, b]; rfl

/-- **No schedule makes money, in the engine's numbers.** -/
theorem no_schedule_makes_money_fixed {aBasis : Int} (ha : 0 < aBasis) (first last : Int × Int) (all : List Place) (sum : Int)
    (sizes : ∀ p ∈ all, 0 < p.size) (even : openInterest all = 0) (h : totalFixed aBasis first last all = some sum) : sum ≤ 0 := by
  rw [total_fixed_is_model ha first last all sum sizes h]
  exact no_schedule_makes_money _ (Int.mul_pos ha (by decide)) first last all sizes even

/-- The limit on the index is needed: with a funding index that moved by more than an `i128` holds, the engine refuses. -/
theorem too_far_refuses : settleFixed 1 ONE 0 (-2^127) 0 (2^127 - 1) = none := by decide

end Crust.Widths

#print axioms Crust.Widths.fixed_is_model
#print axioms Crust.Widths.fixed_answers
#print axioms Crust.Widths.run_fixed_is_model
#print axioms Crust.Widths.no_schedule_makes_money_fixed
#print axioms Crust.Widths.too_far_refuses
