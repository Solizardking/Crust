/-!
# Stake weight of a set of validators

A set is a `Bool` predicate over one finite voter list, so a validator counts once however many
messages it sends. Everything is exact arithmetic on natural numbers: no rounding, no floats.
-/
namespace CrustAfterglow

variable {V : Type}

/-- Stake of the voters in `p`. -/
def wt (stake : V → Nat) (p : V → Bool) : List V → Nat
  | [] => 0
  | v :: l => (if p v then stake v else 0) + wt stake p l

/-- Stake of every voter in the list. -/
def total (stake : V → Nat) (l : List V) : Nat := wt stake (fun _ => true) l

theorem wt_congr {stake stake' : V → Nat} (h : ∀ v, stake v = stake' v) (p : V → Bool) (l : List V) :
    wt stake p l = wt stake' p l := by
  induction l with
  | nil => rfl
  | cons v l ih => simp [wt, ih, h v]

/-- A pointwise inequality between pairs of sets carries over to stake. Every bound below is a case. -/
theorem wt_pair (stake : V → Nat) (p q r t : V → Bool) (l : List V)
    (h : ∀ v ∈ l, (p v = true → q v = true → r v = true ∧ t v = true) ∧
      (p v = true ∨ q v = true → r v = true ∨ t v = true)) :
    wt stake p l + wt stake q l ≤ wt stake r l + wt stake t l := by
  induction l with
  | nil => simp [wt]
  | cons v l ih =>
    have ih := ih (fun u hu => h u (List.mem_cons_of_mem _ hu))
    have hv := h v List.mem_cons_self
    simp only [wt]
    cases hp : p v <;> cases hq : q v <;> cases hr : r v <;> cases ht : t v <;>
      simp_all <;> omega

theorem wt_false (stake : V → Nat) (l : List V) : wt stake (fun _ => false) l = 0 := by
  induction l with
  | nil => rfl
  | cons v l ih => simp [wt, ih]

theorem wt_mono (stake : V → Nat) (p q : V → Bool) (l : List V)
    (h : ∀ v ∈ l, p v = true → q v = true) : wt stake p l ≤ wt stake q l := by
  have := wt_pair stake p (fun _ => false) q (fun _ => false) l
    (fun v hv => ⟨by simp, by simpa using h v hv⟩)
  simpa [wt_false] using this

theorem wt_le_total (stake : V → Nat) (p : V → Bool) (l : List V) :
    wt stake p l ≤ total stake l := wt_mono _ _ _ _ (by simp)

/-- `p ⊆ q ∪ r` bounds stake. -/
theorem wt_union (stake : V → Nat) (p q r : V → Bool) (l : List V)
    (h : ∀ v ∈ l, p v = true → q v = true ∨ r v = true) :
    wt stake p l ≤ wt stake q l + wt stake r l := by
  have := wt_pair stake p (fun _ => false) q r l (fun v hv => ⟨by simp, by simpa using h v hv⟩)
  simpa [wt_false] using this

/-- **Weighted intersection.** `weight A + weight B ≤ total + weight C` whenever `A ∩ B ⊆ C`. -/
theorem wt_overlap (stake : V → Nat) (p q r : V → Bool) (l : List V)
    (h : ∀ v ∈ l, p v = true → q v = true → r v = true) :
    wt stake p l + wt stake q l ≤ total stake l + wt stake r l :=
  wt_pair stake p q (fun _ => true) r l (fun v hv => ⟨by simpa using h v hv, by simp⟩)

theorem wt_disjoint (stake : V → Nat) (p q : V → Bool) (l : List V)
    (h : ∀ v ∈ l, p v = true → q v = true → False) :
    wt stake p l + wt stake q l ≤ total stake l := by
  have := wt_overlap stake p q (fun _ => false) l (fun v hv a b => (h v hv a b).elim)
  simpa [wt_false] using this

/-- `weight (A ∩ B) ≥ weight A + weight B - total`, in the form of the brief. -/
theorem intersection_weight (stake : V → Nat) (p q : V → Bool) (l : List V) :
    wt stake p l + wt stake q l - total stake l ≤ wt stake (fun v => p v && q v) l := by
  have := wt_overlap stake p q (fun v => p v && q v) l (by simp_all)
  omega

theorem exists_of_wt_pos (stake : V → Nat) (p : V → Bool) (l : List V) (h : 0 < wt stake p l) :
    ∃ v ∈ l, p v = true := by
  induction l with
  | nil => simp [wt] at h
  | cons v l ih =>
    cases hp : p v with
    | true => exact ⟨v, List.mem_cons_self, hp⟩
    | false =>
      obtain ⟨u, hu, hpu⟩ := ih (by simpa [wt, hp] using h)
      exact ⟨u, List.mem_cons_of_mem _ hu, hpu⟩

end CrustAfterglow
