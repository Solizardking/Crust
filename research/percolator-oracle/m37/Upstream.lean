import Widths
import Spec.KFModel
/-!
Upstream's own words for the same functions, and what follows from them.

`Spec.KFModel` is a file of `aeyakovenko/percolator` (Apache-2.0), read from the reader's own copy and not copied here. Upstream states there, in Lean, what
`scaled_adl_delta_fast` and `f_snap_after_settlement` compute, and reports proofs that the Rust bodies do exactly that, made with a tool that translates Rust.
The ones used here are `KF.delta`, `KF.carry` and `E5` of its ledger.

1. `fast_is_theirs`, `wide_is_theirs`, `snap_is_theirs`: our hand-written functions of `Widths.lean` are upstream's, for every value of the Rust types.
2. `contracts_give_the_model`: any function that keeps upstream's contracts settles like the model of M35. Nothing we wrote by hand about Rust is needed for that.
3. `panics_are_ruled_out`: for an accepted position the long way stays below the limit at which upstream says that it panics (its open rows P13 and P14).

We did not run upstream's proofs. Where a theorem needs one, it is a hypothesis here.
-/
namespace Crust.Upstream
open Crust.Widths Crust.Schedules Spec.KF

theorem pos_same : ((POS_SCALE : Nat) : Int) = POS := by decide
theorem one_same : ((ADL_ONE : Nat) : Int) = ONE := by decide
theorem den_same (a : Nat) : ((den a : Nat) : Int) = (a : Int) * POS := by simp [den, ← pos_same]

theorem i128_iff (v : Int) : i128 v = if I128 v then some v else none := by
  have e : (-2^127 ≤ v ∧ v < 2^127) ↔ I128 v := by unfold I128 I128_MIN I128_MAX; omega
  unfold i128; by_cases h : I128 v
  · rw [ite_eq_left (e.mpr h), ite_eq_left h]
  · rw [ite_eq_right (fun x => h (e.mp x)), ite_eq_right h]
theorem u128_iff (n : Nat) : u128 (n : Int) = if U128 n then some (n : Int) else none := by
  have e : (0 ≤ (n : Int) ∧ (n : Int) < 2^128) ↔ U128 n := by unfold U128 U128_MAX; omega
  unfold u128; by_cases h : U128 n
  · rw [ite_eq_left (e.mpr h), ite_eq_left h]
  · rw [ite_eq_right (fun x => h (e.mp x)), ite_eq_right h]

theorem fdiv_pos (n d : Int) (h : 0 < d) : Int.fdiv n d = n / d := Int.fdiv_eq_ediv_of_nonneg n (Int.le_of_lt h)
theorem floor_same (n d : Int) (h : 0 < d) : floorDiv n d = Int.fdiv n d := by rw [floorDiv_exact n d h, fdiv_pos n d h]

/-! ## Ours are theirs -/

/-- The short way is the one upstream describes, for every value. -/
theorem fast_is_theirs (A a : Nat) (x y : Int) : fast A a x y = sadRes A a x y := by
  unfold fast sadRes
  by_cases z : A = 0
  · simp [z]
  · have z' : ¬((A : Int) = 0) := by omega
    by_cases o : a = ADL_ONE
    · have o' : (a : Int) = ONE := by rw [o, one_same]
      have big : u128 (ONE * POS) = some (ONE * POS) := by decide
      have big' : U128 (ADL_ONE * POS_SCALE) := by decide
      rw [ite_eq_right z', ite_eq_right (not_not_intro o'), ite_eq_right z, ite_eq_right (not_not_intro o)]
      simp only [Option.bind_eq_bind, i128_iff (y - x), i128_iff (A : Int), big, big', not_true_eq_false, ite_false, one_same, pos_same]
      by_cases r : I128 (y - x) <;> by_cases s : I128 (A : Int) <;> by_cases u : (y - x).tmod ONE = 0 <;>
        simp only [r, s, u, ne_eq, not_true_eq_false, not_false_eq_true, ite_true, ite_false, Option.bind_some, Option.bind_none]
      · rw [i128_iff]; split <;> simp [floor_same _ _ (show (0 : Int) < POS by decide), *]
      · rw [i128_iff]; split <;> simp [floor_same _ _ (show (0 : Int) < ONE * POS by decide), *]
    · have o' : ¬((a : Int) = ONE) := by rw [← one_same]; omega
      rw [ite_eq_right z', ite_eq_left o', ite_eq_right z, ite_eq_left o]

/-- The long way gives the number of `E5`, and answers exactly when upstream's list of callers says that it does not panic: a quotient below 2^127. -/
theorem wide_is_theirs (A d : Nat) (x y : Int) (hd : d ≠ 0) :
    wide A x y d = if (Int.fdiv (A * (y - x)) d).natAbs < 2^127 then some (Int.fdiv (A * (y - x)) d) else none := by
  have hd' : (0 : Int) < d := by omega
  rw [fdiv_pos _ _ hd']
  have v := size_value A (y - x) d hd'
  have nn : 0 ≤ size A (y - x) d := by
    have := Int.ediv_nonneg (Int.mul_nonneg (Int.natCast_nonneg A) (Int.natCast_nonneg (y - x).natAbs)) (Int.le_of_lt hd')
    unfold size; split <;> omega
  unfold wide
  by_cases z : y - x = 0 ∨ (A : Int) = 0
  · rw [ite_eq_left z]
    have : (A : Int) * (y - x) = 0 := by rcases z with z | z <;> simp [z]
    simp [this]
  · rw [ite_eq_right z, ← v]
    by_cases neg : y - x < 0
    · simp only [neg, ite_true]
      have : size A (y - x) d < 2^127 ↔ (-size A (y - x) d).natAbs < 2^127 := by omega
      by_cases h : size A (y - x) d < 2^127
      · rw [ite_eq_left h, ite_eq_left (this.mp h)]
      · rw [ite_eq_right h, ite_eq_right (fun q => h (this.mpr q))]
    · simp only [neg, ite_false]
      have : size A (y - x) d < 2^127 ↔ (size A (y - x) d).natAbs < 2^127 := by omega
      by_cases h : size A (y - x) d < 2^127
      · rw [ite_eq_left h, ite_eq_left (this.mp h)]
      · rw [ite_eq_right h, ite_eq_right (fun q => h (this.mpr q))]

section Steps
/-! The same steps with any range checks. The kernel then never opens the big limits, which it would do by counting. -/
variable (I : Int → Prop) (U : Nat → Prop) [DecidablePred I] [DecidablePred U] (M : Int) (ci cu : Int → Option Int)
  (hi : ∀ v, ci v = if I v then some v else none) (hu : ∀ n : Nat, cu n = if U n then some (n : Int) else none)
include hi hu

theorem sub_atom_any (A D : Nat) (x y : Int) :
    (if x = y then some true
     else if (A : Int) = 0 ∨ y < x then some false
     else (ci (y - x)).bind fun gap => (cu D).bind fun den =>
      some (match cu (gap * A) with
        | some value => decide (value < den)
        | none => false)) =
    (if x = y then Except.ok true
     else if A = 0 ∨ x > y then .ok false
     else if ¬I (y - x) then .error ArithmeticOverflow
     else if ¬U D then .error ArithmeticOverflow
     else if U ((y - x).natAbs * A) then .ok (decide ((y - x).natAbs * A < D))
     else .ok false : Except Nat Bool).toOption := by
  by_cases e : x = y
  · simp [e, Except.toOption]
  by_cases z : A = 0 ∨ x > y
  · have z' : (A : Int) = 0 ∨ y < x := by omega
    rw [ite_eq_right e, ite_eq_left z', ite_eq_right e, ite_eq_left z]; simp [Except.toOption]
  have z' : ¬((A : Int) = 0 ∨ y < x) := by omega
  rw [ite_eq_right e, ite_eq_right z', ite_eq_right e, ite_eq_right z]
  have g : (y - x) * (A : Int) = (((y - x).natAbs * A : Nat) : Int) := by
    rw [Int.natCast_mul, show ((y - x).natAbs : Int) = y - x by omega]
  by_cases r : I (y - x) <;> by_cases s : U D <;>
    simp only [hi, hu, r, s, ite_true, ite_false, not_true_eq_false, not_false_eq_true, Option.bind_some, Option.bind_none, Except.toOption]
  rw [g, hu]
  by_cases u : U ((y - x).natAbs * A) <;> simp only [u, ite_true, ite_false]
  exact congrArg some (decide_eq_decide.mpr Int.ofNat_lt)

theorem step_any (low : ∀ n : Nat, (n : Int) > M ↔ ¬I n) (q r : Nat) (delta : Int) :
    (match decide (0 ≤ delta), decide ((r : Int) ≠ 0) with
      | true, true => (cu (q + 1)).bind ci
      | true, false => ci q
      | false, _ => (ci q).bind fun q => ci (-q)) =
    (if delta ≥ 0 then
        if r ≠ 0 ∧ ¬U (q + 1) then Except.error ArithmeticOverflow
        else if ((if r ≠ 0 then q + 1 else q : Nat) : Int) > M then .error ArithmeticOverflow else .ok ((if r ≠ 0 then q + 1 else q : Nat) : Int)
      else if (q : Int) > M then .error ArithmeticOverflow
      else if ¬I (-(q : Int)) then .error ArithmeticOverflow
      else .ok (-(q : Int)) : Except Nat Int).toOption := by
  have cast : cu ((q : Int) + 1) = if U (q + 1) then some ((q + 1 : Nat) : Int) else none := hu (q + 1)
  by_cases d : 0 ≤ delta <;> by_cases r0 : r = 0 <;>
    simp only [d, r0, ne_eq, Int.natCast_zero, Int.natCast_eq_zero, not_true_eq_false, not_false_eq_true, decide_true, decide_false, ite_true, ite_false, true_and, false_and, low, cast, hi]
  · by_cases m : I q <;> simp [m, Except.toOption]
  · by_cases m : U (q + 1) <;> by_cases n : I (q + 1 : Nat) <;> simp only [m, n, hi, Except.toOption, Option.bind_some, Option.bind_none, ite_true, ite_false, not_true_eq_false, not_false_eq_true]
  all_goals by_cases m : I q <;> by_cases n : I (-(q : Int)) <;> simp [m, n, Except.toOption]
theorem snap_any (low : ∀ n : Nat, (n : Int) > M ↔ ¬I n) (down : ∀ m n : Nat, m ≤ n → U n → U m) (A D : Nat) (x y delta : Int) (hA : U A)
    (ours : Int → Option Bool) (theirs : Int → Except Nat Bool) (same : ∀ n, ours n = (theirs n).toOption) :
    (if (A : Int) = 0 ∨ x = y then some y
     else (cu D).bind fun den =>
      (cu ((delta.natAbs : Int) * den / A)).bind fun q =>
      ((match decide (0 ≤ delta), decide ((delta.natAbs : Int) * den % A ≠ 0) with
        | true, true => (cu (q + 1)).bind ci
        | true, false => ci q
        | false, _ => (ci q).bind fun q => ci (-q)) : Option Int).bind fun step =>
      (ci (x + step)).bind fun next =>
      if y < next then none else (ours next).bind fun b => if b = true then some next else none) =
    (if A = 0 ∨ x = y then Except.ok y
     else if ¬U D then .error ArithmeticOverflow
     else if ¬U (delta.natAbs * D) ∧ ¬(U (delta.natAbs * D / A) ∧ U (delta.natAbs * D % A)) then .error ArithmeticOverflow
     else match (if delta ≥ 0 then
          if delta.natAbs * D % A ≠ 0 ∧ ¬U (delta.natAbs * D / A + 1) then Except.error ArithmeticOverflow
          else if ((if delta.natAbs * D % A ≠ 0 then delta.natAbs * D / A + 1 else delta.natAbs * D / A : Nat) : Int) > M then .error ArithmeticOverflow
            else .ok ((if delta.natAbs * D % A ≠ 0 then delta.natAbs * D / A + 1 else delta.natAbs * D / A : Nat) : Int)
        else if ((delta.natAbs * D / A : Nat) : Int) > M then .error ArithmeticOverflow
        else if ¬I (-((delta.natAbs * D / A : Nat) : Int)) then .error ArithmeticOverflow
        else .ok (-((delta.natAbs * D / A : Nat) : Int)) : Except Nat Int) with
      | .error e => .error e
      | .ok step =>
        if ¬I (x + step) then .error ArithmeticOverflow
        else if x + step > y then .error ArithmeticOverflow
        else match theirs (x + step) with
          | .error e => .error e
          | .ok false => .error ArithmeticOverflow
          | .ok true => .ok (x + step) : Except Nat Int).toOption := by
  by_cases z : A = 0 ∨ x = y
  · have z' : (A : Int) = 0 ∨ x = y := by omega
    rw [ite_eq_left z', ite_eq_left z]; simp [Except.toOption]
  have z' : ¬((A : Int) = 0 ∨ x = y) := by omega
  have pos : 0 < A := by omega
  rw [ite_eq_right z', ite_eq_right z]
  by_cases s : U D
  case neg => simp [hu, s, Except.toOption]
  have eq : (delta.natAbs : Int) * (D : Int) / (A : Int) = ((delta.natAbs * D / A : Nat) : Int) := by simp
  have er : (delta.natAbs : Int) * (D : Int) % (A : Int) = ((delta.natAbs * D % A : Nat) : Int) := by simp
  simp only [hu D, s, not_true_eq_false, ite_true, ite_false, Option.bind_some, eq, er, hu (delta.natAbs * D / A)]
  have small : delta.natAbs * D / A ≤ delta.natAbs * D := Nat.div_le_self _ _
  have rest : delta.natAbs * D % A < A := Nat.mod_lt _ pos
  generalize delta.natAbs * D = p at *
  generalize p / A = q at *
  generalize p % A = r at *
  by_cases u : U q
  case neg =>
    have v : ¬U p ∧ ¬(U q ∧ U r) := ⟨fun h => u (down _ _ small h), fun h => u h.1⟩
    rw [ite_eq_left v]; simp [u, Except.toOption]
  have v : ¬(¬U p ∧ ¬(U q ∧ U r)) := fun h => h.2 ⟨u, down _ _ (Nat.le_of_lt rest) hA⟩
  rw [ite_eq_right v]
  simp only [u, ite_true, Option.bind_some]
  rw [step_any I U M ci cu hi hu low q r delta]
  generalize (if delta ≥ 0 then _ else _ : Except Nat Int) = st
  cases st with
  | error e => simp [Except.toOption]
  | ok w =>
    simp only [Except.toOption, Option.bind_some, hi]
    by_cases m : I (x + w)
    case neg => simp [m]
    simp only [m, not_true_eq_false, ite_true, ite_false, Option.bind_some]
    by_cases n : x + w > y
    · rw [ite_eq_left (show y < x + w from n), ite_eq_left n]
    rw [ite_eq_right (show ¬(y < x + w) from n), ite_eq_right n, same]
    cases theirs (x + w) with
    | error e => simp [Except.toOption]
    | ok b => cases b <;> simp [Except.toOption]
end Steps

theorem sub_atom_is_theirs (A a : Nat) (x y : Int) : subAtom A a x y = (subAtomRes A a x y).toOption := by
  have h := sub_atom_any I128 U128 i128 u128 i128_iff u128_iff A (den a) x y
  rw [den_same] at h
  exact h

/-- The new mark is the one of upstream's model, and we refuse exactly where it gives an error. The size is a `u128`, as in Rust. -/
theorem snap_is_theirs (A a : Nat) (x y delta : Int) (hA : U128 A) : snapAfter A a x y delta = (fsnapRes A a x y delta).toOption := by
  have h := snap_any I128 U128 I128_MAX i128 u128 i128_iff u128_iff
    (by intro n; unfold I128 I128_MIN I128_MAX; omega) (by intro m n; unfold U128; omega) A (den a) x y delta hA _ _ (fun n => sub_atom_is_theirs A a n y)
  rw [den_same] at h
  exact h

/-- What the long way is asked for an accepted position can always be answered: upstream's rows P13 and P14, from `E5`. -/
theorem panics_are_ruled_out (A : Nat) (x y : Int) (limit : A ≤ 10^14) (hx : I128 x) (hy : I128 y) :
    (den ADL_ONE ≠ 0) ∧ (Int.fdiv (A * (y - x)) (den ADL_ONE)).natAbs < 2^127 := by
  refine ⟨by decide, ?_⟩
  have e : ((den ADL_ONE : Nat) : Int) = 1000000000000000000000 := by decide
  rw [e, fdiv_pos _ _ (by decide)]
  unfold I128 I128_MIN I128_MAX at hx hy
  have m : (A : Int) * ((y - x).natAbs : Int) ≤ 100000000000000 * 2^128 := Int.mul_le_mul (by omega) (by omega) (by omega) (by decide)
  have s : ((A : Int) * (y - x)).natAbs = A * (y - x).natAbs := by rw [Int.natAbs_mul, Int.natAbs_natCast]
  rw [← Int.natCast_mul, ← s] at m
  generalize (A : Int) * (y - x) = n at m ⊢
  omega

/-! ## Any code that keeps upstream's contracts is the model -/

/-- `KF.carry` leaves no choice: the new mark is the one of the model. -/
theorem mark_is_fixed {A a : Nat} {f delta s : Int} (hA : 0 < A) (h : carry_ii A a f delta s) : s = f + up (delta * (a * POS)) A := by
  unfold carry_ii at h
  rw [den_same] at h
  have hA' : (0 : Int) < A := by omega
  have p := Int.mul_ediv_add_emod (-(delta * (a * POS))) A
  have q := Int.emod_nonneg (-(delta * (a * POS))) (Int.ne_of_gt hA')
  have r := Int.emod_lt_of_pos (-(delta * (a * POS))) hA'
  have u : (A : Int) * up (delta * (a * POS)) A = -(A * (-(delta * (a * POS)) / A)) := by unfold up; rw [Int.mul_neg]
  generalize delta * (a * POS) = n at *
  generalize up n A = w at *
  have one : (A : Int) * (s - f) < A * (w + 1) := by rw [Int.mul_add]; omega
  have two : (A : Int) * w < A * (s - f + 1) := by rw [Int.mul_add]; omega
  have := Int.lt_of_mul_lt_mul_left one (Int.le_of_lt hA')
  have := Int.lt_of_mul_lt_mul_left two (Int.le_of_lt hA')
  omega

/-- Something that settles one position: size, both marks, both indexes of now. It answers with the price part, the funding part and the new mark, or refuses. -/
abbrev Code := Int → Int → Int → Int → Int → Option (Int × Int × Int)

/-- Whenever it answers, both parts are the floors of `E5` and `KF.delta`, and the new mark is as `KF.carry` says. -/
def Keeps (code : Code) (a : Nat) : Prop := ∀ (A : Nat) (k f kNow fNow price funding next : Int), 0 < A → code A k f kNow fNow = some (price, funding, next) →
  price = fl A a k kNow ∧ funding = fl A a f fNow ∧ carry_post A a f fNow funding next

theorem contracts_give_the_model {code : Code} {a : Nat} (ha : 0 < a) (keeps : Keeps code a) {A : Nat} {k f kNow fNow price funding next : Int} (hA : 0 < A)
    (h : code A k f kNow fNow = some (price, funding, next)) (got : Int) :
    settle (a * POS) ⟨A, k, f, got⟩ (kNow, fNow) = ⟨A, kNow, next, got + price + funding⟩ := by
  obtain ⟨p, q, -, c⟩ := keeps A k f kNow fNow price funding next hA h
  have hd : (0 : Int) < a * POS := Int.mul_pos (by omega) (by decide)
  have m := mark_is_fixed hA c
  unfold fl at p q
  rw [den_same, fdiv_pos _ _ hd] at p q
  simp only [settle]
  rw [← p, ← q, ← m]

theorem way_parts {basis aBasis k f kNow fNow price funding next : Int} (ha : 0 < aBasis)
    (h : settleFixed basis aBasis k f kNow fNow = some (price, funding, next)) :
    price = basis * (kNow - k) / (aBasis * POS) ∧ funding = basis * (fNow - f) / (aBasis * POS) := by
  have hd : 0 < aBasis * POS := Int.mul_pos ha (by decide)
  simp only [settleFixed, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
  obtain ⟨den, hden, p, hp, q, hq, net, -, h⟩ := h
  obtain ⟨rfl, -⟩ := of_u128 hden
  split at h
  · simp at h
  obtain ⟨n, hn, h⟩ := by simpa only [Option.bind_eq_some_iff] using h
  obtain ⟨rfl, rfl, rfl⟩ : p = price ∧ q = funding ∧ n = next := by simpa using h
  exact ⟨way_exact hd hp, way_exact hd hq⟩

/-- The contracts ask for nothing impossible: the functions of `Widths.lean`, put together, keep them. -/
theorem ours_keeps {a : Nat} (ha : 0 < a) : Keeps (fun A k f kNow fNow => settleFixed A a k f kNow fNow) a := by
  intro A k f kNow fNow price funding next hA h
  have hA' : (0 : Int) < A := by omega
  have hd : (0 : Int) < a * POS := Int.mul_pos (by omega) (by decide)
  have m := fixed_is_model hA' (by omega) h 0
  have g := (settle_step (a * POS) ⟨A, k, f, 0⟩ (kNow, fNow) hd hA').2.2
  have parts := way_parts (by omega) h
  rw [m] at g
  simp only at g
  simp only [settle, Leg.mk.injEq] at m
  obtain ⟨-, -, mark, -⟩ := m
  refine ⟨?_, ?_, ?_, ?_⟩
  · unfold fl; rw [den_same, fdiv_pos _ _ hd]; exact parts.1
  · unfold fl; rw [den_same, fdiv_pos _ _ hd]; exact parts.2
  · unfold carry_i; rw [den_same]
    refine ⟨?_, g.2⟩
    have := Int.nonneg_of_mul_nonneg_right g.1 hA'
    omega
  · unfold carry_ii; rw [den_same]
    rw [← parts.2] at mark
    have p := Int.mul_ediv_add_emod (-(funding * (a * POS))) A
    have q := Int.emod_nonneg (-(funding * (a * POS))) (Int.ne_of_gt hA')
    have r := Int.emod_lt_of_pos (-(funding * (a * POS))) hA'
    have e : next - f = -(-(funding * (a * POS)) / A) := by unfold up at mark; omega
    rw [e, Int.mul_neg]
    omega

/-- One position through all its settlements with this code. Any refusal ends it. -/
def runCode (code : Code) (x : Leg) : List (Int × Int) → Option Leg
  | [] => some x
  | now :: rest => do
    let (price, funding, next) ← code x.size x.k x.f now.1 now.2
    runCode code { x with k := now.1, f := next, got := x.got + price + funding } rest

theorem run_code_is_model {code : Code} {a : Nat} (ha : 0 < a) (keeps : Keeps code a) : ∀ (moments : List (Int × Int)) (x y : Leg), 0 < x.size →
    runCode code x moments = some y → y = run (a * POS) x moments := by
  intro moments
  induction moments with
  | nil => intro x y _ h; simpa [runCode, run] using h.symm
  | cons now rest ih =>
    intro x y hs h
    obtain ⟨size, k, f, got⟩ := x
    obtain ⟨A, rfl⟩ := Int.eq_ofNat_of_zero_le (Int.le_of_lt hs)
    simp only [runCode, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
    obtain ⟨⟨price, funding, next⟩, one, h⟩ := h
    have m := contracts_give_the_model ha keeps (by have : (0 : Int) < A := hs; omega) one got
    rw [ih ⟨A, now.1, next, got + price + funding⟩ y hs h]
    show _ = run (a * POS) (settle (a * POS) ⟨A, k, f, got⟩ (now.1, now.2)) rest
    rw [m]

def totalCode (code : Code) (first last : Int × Int) : List Place → Option Int
  | [] => some 0
  | p :: rest => do
    let y ← runCode code ⟨p.size, (turned p.side first).1, (turned p.side first).2, 0⟩ (p.moments ++ [turned p.side last])
    let others ← totalCode code first last rest
    some (y.got + others)

/-- **No schedule makes money, for any code that keeps upstream's contracts.** -/
theorem no_schedule_makes_money_by_contract {code : Code} {a : Nat} (ha : 0 < a) (keeps : Keeps code a) (first last : Int × Int) (all : List Place) (sum : Int)
    (sizes : ∀ p ∈ all, 0 < p.size) (even : openInterest all = 0) (h : totalCode code first last all = some sum) : sum ≤ 0 := by
  have same : ∀ (all : List Place) (sum : Int), (∀ p ∈ all, 0 < p.size) → totalCode code first last all = some sum → sum = total (a * POS) first last all := by
    intro all
    induction all with
    | nil => intro sum _ h; simpa [totalCode, total] using h.symm
    | cons p rest ih =>
      intro sum sizes h
      simp only [totalCode, Option.bind_eq_bind, Option.bind_eq_some_iff] at h
      obtain ⟨y, hy, others, ho, h⟩ := h
      rw [← Option.some.inj h, run_code_is_model ha keeps _ _ y (sizes p List.mem_cons_self) hy, ih others (fun q m => sizes q (List.mem_cons_of_mem _ m)) ho]
      rfl
  rw [same all sum sizes h]
  exact no_schedule_makes_money _ (Int.mul_pos (by omega) (by decide)) first last all sizes even

end Crust.Upstream

#print axioms Crust.Upstream.fast_is_theirs
#print axioms Crust.Upstream.wide_is_theirs
#print axioms Crust.Upstream.snap_is_theirs
#print axioms Crust.Upstream.ours_keeps
#print axioms Crust.Upstream.panics_are_ruled_out
#print axioms Crust.Upstream.contracts_give_the_model
#print axioms Crust.Upstream.no_schedule_makes_money_by_contract
