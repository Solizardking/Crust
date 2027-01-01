/-!
It does not matter much who is settled when.

In a Percolator market every position has its own moment of settling. Each time, the price part and the funding part are rounded down, and the funding part
keeps what was too small for the next time. This file is about all possible schedules, each account with its own.

It is the arithmetic of `leg_kf_delta_components_for_settlement_from_asset`, `scaled_adl_delta_fast` and `f_snap_after_settlement` in the engine
`aeyakovenko/percolator` at 7a712baa792667be0dc99bdba779effb97108508, in whole numbers without limits, while the size of the position stays the same.
It says nothing about the compiled program by itself. Upstream has its own proof for the funding part of one account (KF.cadence).
-/
namespace Crust.Schedules

/-- Rounded up, for a positive divisor. -/
def up (n d : Int) : Int := -((-n) / d)

/-- One position: its size, the two indexes it was last settled to, and all it has got so far (less than zero: paid). -/
structure Leg where
  size : Int
  k : Int
  f : Int
  got : Int := 0
  deriving Repr, DecidableEq

/-- Settle to the indexes of this moment. `d` is how many index parts times size make one atom. -/
def settle (d : Int) (x : Leg) (now : Int × Int) : Leg :=
  let price := x.size * (now.1 - x.k) / d
  let funding := x.size * (now.2 - x.f) / d
  { x with k := now.1, f := x.f + up (funding * d) x.size, got := x.got + price + funding }

/-- The indexes at each moment when somebody settled this position. -/
def run (d : Int) (x : Leg) (moments : List (Int × Int)) : Leg := moments.foldl (settle d) x

theorem up_bounds (n d : Int) (h : 0 < d) : n ≤ d * up n d ∧ d * up n d < n + d := by
  have a := Int.mul_ediv_add_emod (-n) d
  have b := Int.emod_nonneg (-n) (Int.ne_of_gt h)
  have c := Int.emod_lt_of_pos (-n) h
  have e : d * up n d = -(d * ((-n) / d)) := by simp [up, Int.mul_neg]
  omega

/-- What the two indexes are worth for this size since the start, before any rounding, in parts of an atom. -/
def worth (size : Int) (a b : Int × Int) : Int := size * (b.1 - a.1) + size * (b.2 - a.2)

theorem settle_size (d : Int) (x : Leg) (now : Int × Int) : (settle d x now).size = x.size := rfl

theorem run_size (d : Int) (moments : List (Int × Int)) : ∀ x : Leg, (run d x moments).size = x.size := by
  induction moments with
  | nil => intro x; rfl
  | cons now rest ih => intro x; exact ih (settle d x now)

/-- One settlement: what it pays and what it still keeps is together what was there, up to what rounding takes. -/
theorem settle_step (d : Int) (x : Leg) (now : Int × Int) (hd : 0 < d) (hs : 0 < x.size) :
    d * (settle d x now).got + x.size * (now.2 - (settle d x now).f) ≤ d * x.got + worth x.size (x.k, x.f) now ∧
    d * x.got + worth x.size (x.k, x.f) now ≤ d * (settle d x now).got + x.size * (now.2 - (settle d x now).f) + (d - 1) + (x.size - 1) ∧
    0 ≤ x.size * (now.2 - (settle d x now).f) ∧ x.size * (now.2 - (settle d x now).f) < d := by
  have p := Int.mul_ediv_add_emod (x.size * (now.1 - x.k)) d
  have p0 := Int.emod_nonneg (x.size * (now.1 - x.k)) (Int.ne_of_gt hd)
  have p1 := Int.emod_lt_of_pos (x.size * (now.1 - x.k)) hd
  have q := Int.mul_ediv_add_emod (x.size * (now.2 - x.f)) d
  have q0 := Int.emod_nonneg (x.size * (now.2 - x.f)) (Int.ne_of_gt hd)
  have q1 := Int.emod_lt_of_pos (x.size * (now.2 - x.f)) hd
  have u := up_bounds (x.size * (now.2 - x.f) / d * d) x.size hs
  have c : x.size * (now.2 - x.f) / d * d = d * (x.size * (now.2 - x.f) / d) := Int.mul_comm ..
  have keep : x.size * (now.2 - (settle d x now).f) = x.size * (now.2 - x.f) - x.size * up (x.size * (now.2 - x.f) / d * d) x.size := by
    rw [← Int.mul_sub]; congr 1; simp only [settle]; omega
  have got : d * (settle d x now).got = d * x.got + d * (x.size * (now.1 - x.k) / d) + d * (x.size * (now.2 - x.f) / d) := by
    simp only [settle, Int.mul_add]
  -- what waits is a whole number of index parts that is not below zero
  have whole : 0 ≤ now.2 - (settle d x now).f := by
    have : x.size * (-1) < x.size * (now.2 - (settle d x now).f) := by rw [keep]; omega
    have := Int.lt_of_mul_lt_mul_left this (Int.le_of_lt hs)
    omega
  have pos := Int.mul_nonneg (Int.le_of_lt hs) whole
  simp only [worth]
  refine ⟨?_, ?_, pos, ?_⟩ <;> omega

/-- Where the program refuses to settle because there is nothing to do, a settlement would indeed change nothing: the price index is the same, and less than one
atom of funding waits. -/
theorem nothing_new (d : Int) (x : Leg) (now : Int × Int) (price : now.1 = x.k) (waits : 0 ≤ x.size * (now.2 - x.f)) (less : x.size * (now.2 - x.f) < d) :
    settle d x now = x := by
  have a : x.size * (now.2 - x.f) / d = 0 := Int.ediv_eq_zero_of_lt waits less
  simp [settle, price, a, up]

theorem worth_split (s : Int) (a b c : Int × Int) : worth s a c = worth s a b + worth s b c := by
  have h₁ : s * (c.1 - a.1) = s * (b.1 - a.1) + s * (c.1 - b.1) := by rw [← Int.mul_add]; congr 1; omega
  have h₂ : s * (c.2 - a.2) = s * (b.2 - a.2) + s * (c.2 - b.2) := by rw [← Int.mul_add]; congr 1; omega
  simp only [worth]; omega

/-- All schedules of one account. `m` is how often it was settled. It never gets more than its exact share, and what rounding takes is less than one atom for
each settlement, one more, and a speck for each settlement that is as large as the size against `d`. -/
theorem account (d : Int) (hd : 0 < d) (last : Int × Int) : ∀ (moments : List (Int × Int)) (x : Leg), 0 < x.size →
    d * (run d x (moments ++ [last])).got ≤ d * x.got + worth x.size (x.k, x.f) last ∧
    d * x.got + worth x.size (x.k, x.f) last ≤ d * (run d x (moments ++ [last])).got + (d - 1) + (moments.length + 1) * ((d - 1) + (x.size - 1)) := by
  intro moments
  induction moments with
  | nil =>
    intro x hs
    have h := settle_step d x last hd hs
    have r : run d x ([] ++ [last]) = settle d x last := rfl
    simp only [r, List.length_nil]
    omega
  | cons now rest ih =>
    intro x hs
    have h := settle_step d x now hd hs
    have r := ih (settle d x now) (by rw [settle_size]; exact hs)
    have e : run d x (now :: rest ++ [last]) = run d (settle d x now) (rest ++ [last]) := rfl
    have k : ((settle d x now).k, (settle d x now).f) = (now.1, (settle d x now).f) := rfl
    rw [settle_size, k] at r
    rw [e]
    have s₁ := worth_split x.size (x.k, x.f) now last
    have s₂ : worth x.size (now.1, (settle d x now).f) last = x.size * (now.2 - (settle d x now).f) + worth x.size now last := by
      have : x.size * (last.2 - (settle d x now).f) = x.size * (now.2 - (settle d x now).f) + x.size * (last.2 - now.2) := by
        rw [← Int.mul_add]; congr 1; omega
      simp only [worth]; omega
    have n : ((now :: rest).length : Int) + 1 = (rest.length + 1) + 1 := by simp
    have m : (((now :: rest).length : Int) + 1) * ((d - 1) + (x.size - 1)) = (rest.length + 1) * ((d - 1) + (x.size - 1)) + ((d - 1) + (x.size - 1)) := by
      rw [n, Int.add_mul, Int.one_mul]
    rw [m]
    omega

/-- The same account under two schedules that end at the same indexes. Settled `m` times it gets at most `m + 1` atoms less than under any other one,
as long as its size times `m` is not more than `d`. In the engine `d` is 10^21. -/
theorem two_schedules (d : Int) (hd : 0 < d) (last : Int × Int) (often seldom : List (Int × Int)) (x : Leg) (hs : 0 < x.size)
    (small : ((often.length : Int) + 1) * x.size ≤ d) :
    (run d x (seldom ++ [last])).got ≤ (run d x (often ++ [last])).got + (often.length + 1) + 1 := by
  have a := (account d hd last seldom x hs).1
  have b := (account d hd last often x hs).2
  have m : ((often.length : Int) + 1) * ((d - 1) + (x.size - 1)) = (often.length + 1) * d + (often.length + 1) * x.size - 2 * (often.length + 1) := by
    rw [show (d - 1) + (x.size - 1) = d + x.size - 2 from by omega, Int.mul_sub, Int.mul_add, Int.mul_comm _ 2]
  rw [m] at b
  have c : d * (run d x (seldom ++ [last])).got < d * ((run d x (often ++ [last])).got + (often.length + 1) + 1 + 1) := by
    have e : d * ((run d x (often ++ [last])).got + (often.length + 1) + 1 + 1) = d * (run d x (often ++ [last])).got + (often.length + 1) * d + d + d := by
      rw [Int.mul_add, Int.mul_add, Int.mul_add, Int.mul_one, Int.mul_comm d (_ + 1)]
    rw [e]; omega
  have := Int.lt_of_mul_lt_mul_left c (Int.le_of_lt hd)
  omega

/-- A position in a market: long (`1`) or short (`-1`), and when it was settled before the last time. The moments are its own. -/
structure Place where
  side : Int
  size : Int
  moments : List (Int × Int)

/-- Longs gain what shorts lose: both indexes of the short side are those of the long side, turned around. -/
def turned (side : Int) (moment : Int × Int) : Int × Int := (side * moment.1, side * moment.2)

/-- What this position got, from the first moment to the last, which are the same for everybody. -/
def got (d : Int) (first last : Int × Int) (p : Place) : Int :=
  (run d ⟨p.size, (turned p.side first).1, (turned p.side first).2, 0⟩ (p.moments ++ [turned p.side last])).got

def total (d : Int) (first last : Int × Int) : List Place → Int
  | [] => 0
  | p :: rest => got d first last p + total d first last rest

/-- Longs less shorts. -/
def openInterest : List Place → Int
  | [] => 0
  | p :: rest => p.side * p.size + openInterest rest

/-- The most that rounding can take from everybody together, in parts of an atom. -/
def dust (d : Int) : List Place → Int
  | [] => 0
  | p :: rest => (d - 1) + (p.moments.length + 1) * ((d - 1) + (p.size - 1)) + dust d rest

/-- How far both indexes of the long side went together. -/
def way (first last : Int × Int) : Int := (last.1 - first.1) + (last.2 - first.2)

theorem worth_turned (side size : Int) (first last : Int × Int) : worth size (turned side first) (turned side last) = side * size * way first last := by
  simp only [worth, turned, way]
  rw [← Int.mul_sub, ← Int.mul_sub, ← Int.mul_add, ← Int.mul_add, ← Int.mul_assoc, Int.mul_comm size side]

theorem everybody (d : Int) (hd : 0 < d) (first last : Int × Int) (all : List Place) (sizes : ∀ p ∈ all, 0 < p.size) :
    d * total d first last all ≤ openInterest all * way first last ∧ openInterest all * way first last ≤ d * total d first last all + dust d all := by
  induction all with
  | nil => simp [total, openInterest, dust]
  | cons p rest ih =>
    have h := account d hd (turned p.side last) p.moments ⟨p.size, (turned p.side first).1, (turned p.side first).2, 0⟩ (sizes p List.mem_cons_self)
    have r := ih fun q m => sizes q (List.mem_cons_of_mem _ m)
    have w := worth_turned p.side p.size first last
    simp only [Prod.eta, w, Int.mul_zero, Int.zero_add] at h
    have t : d * total d first last (p :: rest) = d * got d first last p + d * total d first last rest := Int.mul_add ..
    have o : openInterest (p :: rest) * way first last = p.side * p.size * way first last + openInterest rest * way first last := Int.add_mul ..
    have u : dust d (p :: rest) = (d - 1) + (p.moments.length + 1) * ((d - 1) + (p.size - 1)) + dust d rest := rfl
    rw [t, o, u]
    simp only [got]
    omega

/-- **No schedule makes money.** Longs and shorts are equally large, each account is settled whenever somebody likes, as often as they like, and at any index. When
all are settled to the same last moment, everybody together has got nothing or less. -/
theorem no_schedule_makes_money (d : Int) (hd : 0 < d) (first last : Int × Int) (all : List Place) (sizes : ∀ p ∈ all, 0 < p.size) (even : openInterest all = 0) :
    total d first last all ≤ 0 := by
  have h := (everybody d hd first last all sizes).1
  rw [even, Int.zero_mul] at h
  exact Int.nonpos_of_mul_nonpos_right h hd

/-- And what rounding leaves in the vault is never more than the dust. -/
theorem little_is_left (d : Int) (hd : 0 < d) (first last : Int × Int) (all : List Place) (sizes : ∀ p ∈ all, 0 < p.size) (even : openInterest all = 0) :
    d * -(total d first last all) ≤ dust d all := by
  have h := (everybody d hd first last all sizes).2
  rw [even, Int.zero_mul] at h
  rw [Int.mul_neg]; omega

/-- The premise is needed: with more longs than shorts, a move makes money out of nothing. -/
theorem uneven_gains : total 1 (0, 0) (1, 0) [⟨1, 1, []⟩] = 1 := by decide

/-- Settling more often can really cost an atom. Price: twice a half is nothing, one whole is one. -/
theorem often_costs : (run 2 ⟨1, 0, 0, 0⟩ [(2, 0)]).got = 1 ∧ (run 2 ⟨1, 0, 0, 0⟩ [(1, 0), (2, 0)]).got = 0 := by decide

/-- Funding waits, so here the half is not lost. -/
theorem funding_waits : (run 2 ⟨1, 0, 0, 0⟩ [(0, 2)]).got = 1 ∧ (run 2 ⟨1, 0, 0, 0⟩ [(0, 1), (0, 2)]).got = 1 := by decide

/-- But "invariant" is not quite exact for funding either: three parts for an atom, size two. -/
theorem funding_can_differ : (run 3 ⟨2, 0, 0, 0⟩ [(0, 3)]).got = 2 ∧ (run 3 ⟨2, 0, 0, 0⟩ [(0, 2), (0, 3)]).got = 1 := by decide

end Crust.Schedules

#print axioms Crust.Schedules.settle_step
#print axioms Crust.Schedules.nothing_new
#print axioms Crust.Schedules.account
#print axioms Crust.Schedules.two_schedules
#print axioms Crust.Schedules.no_schedule_makes_money
#print axioms Crust.Schedules.little_is_left
#print axioms Crust.Schedules.uneven_gains
#print axioms Crust.Schedules.often_costs
#print axioms Crust.Schedules.funding_waits
#print axioms Crust.Schedules.funding_can_differ
