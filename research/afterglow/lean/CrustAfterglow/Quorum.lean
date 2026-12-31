import CrustAfterglow.Weight
/-!
# Quorum intersection at the exact boundaries

Percentages are cross-multiplied integers, as in `votor-messages/src/fraction.rs`. These are facts
about stake only. None of them says that a block is final.
-/
namespace CrustAfterglow
variable {V : Type} (stake : V → Nat) (l : List V)

/-- Votor thresholds are inclusive: `weight ≥ pct %`. -/
def AtLeast (pct : Nat) (p : V → Bool) : Prop := pct * total stake l ≤ 100 * wt stake p l
/-- TowerBFT's supermajority is strict: `weight > 2/3`. -/
def TowerSuper (p : V → Bool) : Prop := 2 * total stake l < 3 * wt stake p l

instance (pct : Nat) (p : V → Bool) : Decidable (AtLeast stake l pct p) := by unfold AtLeast; infer_instance
instance (p : V → Bool) : Decidable (TowerSuper stake l p) := by unfold TowerSuper; infer_instance

theorem atLeast_intersect (a b : Nat) (p q : V → Bool)
    (hp : AtLeast stake l a p) (hq : AtLeast stake l b q) :
    AtLeast stake l (a + b - 100) (fun v => p v && q v) := by
  have h := wt_overlap stake p q (fun v => p v && q v) l (by simp_all)
  unfold AtLeast at *
  generalize total stake l = T at *
  rcases Nat.le_total 100 (a + b) with hab | hab
  · obtain ⟨c, hc⟩ := Nat.exists_eq_add_of_le hab
    have : a * T + b * T = 100 * T + c * T := by rw [← Nat.add_mul, hc, Nat.add_mul]
    rw [hc, Nat.add_sub_cancel_left]; omega
  · rw [Nat.sub_eq_zero_of_le hab]; omega

theorem votor_80_80 (p q : V → Bool) (hp : AtLeast stake l 80 p) (hq : AtLeast stake l 80 q) :
    AtLeast stake l 60 (fun v => p v && q v) := atLeast_intersect stake l 80 80 p q hp hq
theorem votor_80_60 (p q : V → Bool) (hp : AtLeast stake l 80 p) (hq : AtLeast stake l 60 q) :
    AtLeast stake l 40 (fun v => p v && q v) := atLeast_intersect stake l 80 60 p q hp hq
theorem votor_60_60 (p q : V → Bool) (hp : AtLeast stake l 60 p) (hq : AtLeast stake l 60 q) :
    AtLeast stake l 20 (fun v => p v && q v) := atLeast_intersect stake l 60 60 p q hp hq
theorem genesis_82_82 (p q : V → Bool) (hp : AtLeast stake l 82 p) (hq : AtLeast stake l 82 q) :
    AtLeast stake l 64 (fun v => p v && q v) := atLeast_intersect stake l 82 82 p q hp hq
/-- Undoing an 82% genesis block through a 38% switch proof takes 20% that voted both ways. -/
theorem genesis_switch_38 (p q : V → Bool) (hp : AtLeast stake l 82 p) (hq : AtLeast stake l 38 q) :
    AtLeast stake l 20 (fun v => p v && q v) := atLeast_intersect stake l 82 38 p q hp hq

/-- Two strict two-thirds quorums share strictly more than one third. -/
theorem tower_quorums_intersect (p q : V → Bool) (hp : TowerSuper stake l p) (hq : TowerSuper stake l q) :
    total stake l < 3 * wt stake (fun v => p v && q v) l := by
  have h := wt_overlap stake p q (fun v => p v && q v) l (by simp_all)
  unfold TowerSuper at *; omega

/-- So with at most a third faulty, some non-faulty voter is in both. -/
theorem tower_common_correct (p q bad : V → Bool) (hp : TowerSuper stake l p) (hq : TowerSuper stake l q)
    (hb : 3 * wt stake bad l ≤ total stake l) :
    ∃ v ∈ l, p v = true ∧ q v = true ∧ bad v = false := by
  have h := tower_quorums_intersect stake l p q hp hq
  have u := wt_union stake (fun v => p v && q v) bad (fun v => p v && q v && !bad v) l
    (by intro v _; cases bad v <;> simp_all)
  obtain ⟨v, hv, hx⟩ := exists_of_wt_pos stake (fun v => p v && q v && !bad v) l (by omega)
  exact ⟨v, hv, by simp_all⟩

/-! ## Counterexamples: what breaks at the edge or when an assumption is dropped -/

def one : Nat → Nat := fun _ => 1

/-- An inclusive two-thirds rule meets in exactly one third, which may be all faulty. -/
theorem inclusive_two_thirds_is_weaker :
    let l := [0, 1, 2]; let p := fun v => v != 2; let q := fun v => v != 0
    2 * total one l ≤ 3 * wt one p l ∧ 2 * total one l ≤ 3 * wt one q l ∧
      3 * wt one (fun v => p v && q v) l = total one l ∧ ¬ TowerSuper one l p := by decide

/-- 60% + 60% may meet in exactly 20%, so 20% faulty stake is already too much. -/
theorem sixty_sixty_is_tight :
    let l := [0, 1, 2, 3, 4]; let p := fun v => decide (v ≤ 2); let q := fun v => decide (v ≥ 2)
    AtLeast one l 60 p ∧ AtLeast one l 60 q ∧ 5 * wt one (fun v => p v && q v) l = total one l := by decide

/-- Two sets just below 60% need not meet at all. -/
theorem below_threshold_no_intersection :
    let l := List.range 100; let p := fun v => decide (v < 50); let q := fun v => decide (v ≥ 50)
    AtLeast one l 50 p ∧ AtLeast one l 50 q ∧ wt one (fun v => p v && q v) l = 0 := by decide

/-- Counting a repeated voter twice turns 1 of 2 into "two thirds": voter lists must not repeat. -/
theorem duplicates_break_weight :
    ¬ TowerSuper one [0, 1] (fun v => v == 0) ∧ TowerSuper one [0, 0, 0, 1] (fun v => v == 0) := by decide

/-- Weights from two different epochs do not compare: 60% of each may be disjoint. -/
theorem epochs_do_not_mix :
    let old : Nat → Nat := fun v => if v = 0 then 60 else 40
    let new : Nat → Nat := fun v => if v = 0 then 40 else 60
    AtLeast old [0, 1] 60 (fun v => v == 0) ∧ AtLeast new [0, 1] 60 (fun v => v == 1) ∧
      ∀ v, ¬((v == 0) = true ∧ (v == 1) = true) := by
  refine ⟨by decide, by decide, ?_⟩
  intro v; simp only [beq_iff_eq]; omega

end CrustAfterglow
