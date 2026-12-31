import CrustAfterglow.Weight
/-!
# Votor safety: finalized blocks lie on one chain

The rules are read from Agave 4.5.2 (`PROOF-OBLIGATIONS.md` gives file and line for every field).
`Rules` lists only what a correct validator does *itself*. That two finalized blocks agree is
the theorem, not a premise. The stake bound is not in `Rules` either: it is a separate hypothesis,
and `VotorExamples.lean` shows the theorem fail without it.

`notar v b` and the like mean "v signed this at some time and someone may hold the signature".
Faulty validators are unrestricted: they may sign everything.
-/
namespace CrustAfterglow.Votor

/-- What one node counts as another's first vote in a slot. One entry per validator, because
the verifier drops conflicting first votes. -/
inductive First (B : Type) where
  | skip
  | notar (b : B)
deriving DecidableEq

/-- Who signed what, for all time. -/
structure Votes (V B : Type) where
  voters : List V
  /-- Stake table in force at a slot. -/
  stake : Nat → V → Nat
  correct : V → Bool
  slot : B → Nat
  parent : B → B
  genesis : B
  /-- First slot of a leader window. -/
  first : Nat → Bool
  notar : V → B → Bool
  skip : V → Nat → Bool
  notarFb : V → B → Bool
  skipFb : V → Nat → Bool
  final : V → Nat → Bool

variable {V B : Type} [DecidableEq B] (M : Votes V B)

namespace Votes
def tot (s : Nat) : Nat := total (M.stake s) M.voters
def w (s : Nat) (p : V → Bool) : Nat := wt (M.stake s) p M.voters
def faulty (s : Nat) : Nat := M.w s (fun v => !M.correct v)

/-! Certificates: the signer set reaches the threshold of `CertificateType::threshold`. -/
def CertNotar (b : B) : Prop := 3 * M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (fun v => M.notar v b)
def CertFast (b : B) : Prop := 4 * M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (fun v => M.notar v b)
/-- Notarize-fallback, or any stronger certificate for the block. -/
def Certified (b : B) : Prop :=
  3 * M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (fun v => M.notar v b || M.notarFb v b)
def CertSkip (s : Nat) : Prop := 3 * M.tot s ≤ 5 * M.w s (fun v => M.skip v s || M.skipFb v s)
def CertFinal (s : Nat) : Prop := 3 * M.tot s ≤ 5 * M.w s (fun v => M.final v s)

/-- Fast: one 80% certificate. Slow: a finalize certificate *and* a notarize certificate. -/
def Finalized (b : B) : Prop := M.CertFast b ∨ (M.CertFinal (M.slot b) ∧ M.CertNotar b)

/-- Parent-ready from certificates: the parent is certified and every slot between is skipped. -/
def Ready (s : Nat) (p : B) : Prop :=
  M.slot p < s ∧ (M.Certified p ∨ p = M.genesis) ∧ ∀ x, M.slot p < x → x < s → M.CertSkip x

def isNotar (view : V → Option (First B)) (b : B) (v : V) : Bool := decide (view v = some (.notar b))
def isSkip (view : V → Option (First B)) (v : V) : Bool := decide (view v = some .skip)
def isAnyNotar (view : V → Option (First B)) (v : V) : Bool :=
  match view v with | some (.notar _) => true | _ => false

/-- A node's view of slot `s` may leave votes out. It never invents one of a correct validator. -/
def Honest (s : Nat) (view : V → Option (First B)) : Prop :=
  ∀ v, M.correct v = true →
    (∀ b, view v = some (.notar b) → M.notar v b = true ∧ M.slot b = s) ∧
    (view v = some .skip → M.skip v s = true)

/-- `is_safe_to_notar`: 40%, or 20% with 60% together with skip. -/
def SafeToNotar (b : B) (view : V → Option (First B)) : Prop :=
  let s := M.slot b
  2 * M.tot s ≤ 5 * M.w s (isNotar view b) ∨
  (M.tot s ≤ 5 * M.w s (isNotar view b) ∧
    3 * M.tot s ≤ 5 * (M.w s (isSkip view) + M.w s (isNotar view b)))

/-- `is_safe_to_skip`: skip plus all notarize stake except the largest block's, at least 40%. -/
def SafeToSkip (s : Nat) (view : V → Option (First B)) : Prop :=
  ∃ top, (∀ b, M.w s (isNotar view b) ≤ top) ∧
    2 * M.tot s ≤ 5 * (M.w s (isSkip view) + (M.w s (isAnyNotar view) - top))
end Votes

/-- What a correct validator does. -/
structure Rules (when : V → B → Nat) : Prop where
  /-- One first vote per slot: a single notarize, or skip, never both. -/
  one_notar : ∀ v b b', M.correct v = true → M.notar v b = true → M.notar v b' = true →
    M.slot b = M.slot b' → b = b'
  notar_not_skip : ∀ v b, M.correct v = true → M.notar v b = true → M.skip v (M.slot b) = false
  /-- Finalize only the block it notarized, once that block has its notarize certificate. -/
  final_notar : ∀ v s, M.correct v = true → M.final v s = true →
    ∃ b, M.slot b = s ∧ M.notar v b = true ∧ M.CertNotar b
  /-- Finalize excludes skip and both fallback votes in the slot, in either order. -/
  final_only : ∀ v s, M.correct v = true → M.final v s = true →
    M.skip v s = false ∧ M.skipFb v s = false ∧ ∀ b, M.slot b = s → M.notarFb v b = false
  /-- Notarize-fallback only on safe-to-notar. Inside a window the parent must be certified. -/
  notarFb_safe : ∀ v b, M.correct v = true → M.notarFb v b = true →
    (∃ view, M.Honest (M.slot b) view ∧ M.SafeToNotar b view) ∧
    (M.first (M.slot b) = false → M.Certified (M.parent b) ∨ M.parent b = M.genesis)
  skipFb_safe : ∀ v s, M.correct v = true → M.skipFb v s = true →
    ∃ view, M.Honest s view ∧ M.SafeToSkip s view
  /-- First slot of a window: the parent is ready, from certificates or because some block with
  that parent is already finalized here. The latter needs an earlier correct vote for it. -/
  notar_first : ∀ v b, M.correct v = true → M.notar v b = true → M.first (M.slot b) = true →
    M.Ready (M.slot b) (M.parent b) ∨
    ∃ u f, M.correct u = true ∧ M.notar u f = true ∧ M.slot f = M.slot b ∧
      M.parent f = M.parent b ∧ when u f < when v b
  /-- Later slots: the parent is the block this validator notarized in the slot before. -/
  notar_later : ∀ v b, M.correct v = true → M.notar v b = true → M.first (M.slot b) = false →
    M.slot (M.parent b) + 1 = M.slot b ∧ (M.notar v (M.parent b) = true ∨ M.parent b = M.genesis)
  /-- The stake table changes only between windows. -/
  table : ∀ s, M.first (s + 1) = false → M.stake (s + 1) = M.stake s

/-- Less than 20% of the stake is faulty, in every slot's table. -/
def FaultyBelow20 : Prop := ∀ s, 5 * M.faulty s < M.tot s

variable {M} {when : V → B → Nat}

/-- Two blocks of one slot cannot both be notarized. -/
theorem notar_unique (R : Rules M when) (F : FaultyBelow20 M) {b b' : B} (hs : M.slot b = M.slot b')
    (h : M.CertNotar b) (h' : M.CertNotar b') : b = b' := by
  refine Decidable.byContradiction fun hne => ?_
  have hf := F (M.slot b')
  unfold Votes.CertNotar at h h'
  rw [hs] at h
  have := wt_overlap (M.stake (M.slot b')) (fun v => M.notar v b) (fun v => M.notar v b')
    (fun v => !M.correct v) M.voters (by
      intro v _ h1 h2
      cases hc : M.correct v with
      | false => rfl
      | true => exact (hne (R.one_notar v b b' hc h1 h2 hs)).elim)
  simp only [Votes.w, Votes.tot, Votes.faulty] at *
  omega

omit [DecidableEq B] in
/-- A set of correct notarizers of `b`, heavier than what any conflicting certificate leaves. -/
private theorem fast_core (F : FaultyBelow20 M) {b : B} (h : M.CertFast b) :
    3 * M.tot (M.slot b) < 5 * M.w (M.slot b) (fun v => M.correct v && M.notar v b) := by
  have hf := F (M.slot b)
  have := wt_union (M.stake (M.slot b)) (fun v => M.notar v b) (fun v => M.correct v && M.notar v b)
    (fun v => !M.correct v) M.voters (by intro v _; cases M.correct v <;> simp)
  simp only [Votes.CertFast, Votes.w, Votes.tot, Votes.faulty] at *
  omega

omit [DecidableEq B] in
private theorem slow_core (F : FaultyBelow20 M) {s : Nat} (h : M.CertFinal s) :
    2 * M.tot s < 5 * M.w s (fun v => M.correct v && M.final v s) := by
  have hf := F s
  have := wt_union (M.stake s) (fun v => M.final v s) (fun v => M.correct v && M.final v s)
    (fun v => !M.correct v) M.voters (by intro v _; cases M.correct v <;> simp)
  simp only [Votes.CertFinal, Votes.w, Votes.tot, Votes.faulty] at *
  omega

/-- No other block of the slot gets more than 40% of correct stake once `b` is final. -/
theorem no_heavy_rival (R : Rules M when) {b b' : B} (h : M.Finalized b)
    (hs : M.slot b' = M.slot b)
    (hh : 2 * M.tot (M.slot b') < 5 * M.w (M.slot b') (fun v => M.correct v && M.notar v b')) :
    b' = b := by
  refine Decidable.byContradiction fun hne => ?_
  have hc : 3 * M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (fun v => M.notar v b) := by
    rcases h with h | ⟨_, h⟩
    · unfold Votes.CertFast at h; omega
    · exact h
  rw [hs] at hh
  have := wt_disjoint (M.stake (M.slot b)) (fun v => M.notar v b) (fun v => M.correct v && M.notar v b')
    M.voters (by
      intro v _ h1 h2
      simp only [Bool.and_eq_true] at h2
      exact hne (R.one_notar v b' b h2.1 h2.2 h1 hs))
  simp only [Votes.w, Votes.tot] at *
  omega

/-- **Slot safety, blocks.** Once `b` is final, no other block of its slot can be certified,
not even by fallback votes. -/
theorem finalized_excludes_block (R : Rules M when) (F : FaultyBelow20 M) {b b' : B}
    (h : M.Finalized b) (hs : M.slot b' = M.slot b) (hc : M.Certified b') : b' = b := by
  refine Decidable.byContradiction fun hne => ?_
  have hf := F (M.slot b)
  unfold Votes.Certified at hc
  rw [hs] at hc
  rcases h with h | ⟨hfin, hnot⟩
  · have K := fast_core F h
    -- No correct validator reaches safe-to-notar for `b'`.
    have none : ∀ v, M.correct v = true → M.notarFb v b' = false := by
      intro v hv
      cases hfb : M.notarFb v b' with
      | false => rfl
      | true =>
        obtain ⟨⟨view, hon, safe⟩, _⟩ := R.notarFb_safe v b' hv hfb
        rw [hs] at hon
        have d1 := wt_disjoint (M.stake (M.slot b)) (Votes.isNotar view b')
          (fun v => M.correct v && M.notar v b) M.voters (by
            intro u _ h1 h2
            simp only [Bool.and_eq_true, Votes.isNotar, decide_eq_true_eq] at h1 h2
            have := (hon u h2.1).1 b' h1
            exact hne (R.one_notar u b' b h2.1 this.1 h2.2 hs))
        have d2 := wt_disjoint (M.stake (M.slot b))
          (fun u => Votes.isSkip view u || Votes.isNotar view b' u)
          (fun v => M.correct v && M.notar v b) M.voters (by
            intro u _ h1 h2
            simp only [Bool.and_eq_true, Bool.or_eq_true, Votes.isNotar, Votes.isSkip, decide_eq_true_eq] at h1 h2
            rcases h1 with h1 | h1
            · have a := (hon u h2.1).2 h1
              have := R.notar_not_skip u b h2.1 h2.2
              simp_all
            · have := (hon u h2.1).1 b' h1
              exact hne (R.one_notar u b' b h2.1 this.1 h2.2 hs))
        have d3 := wt_pair (M.stake (M.slot b)) (Votes.isSkip view) (Votes.isNotar view b')
          (fun u => Votes.isSkip view u || Votes.isNotar view b' u) (fun _ => false) M.voters (by
            intro u _
            refine ⟨?_, by simp⟩
            simp only [Votes.isNotar, Votes.isSkip, decide_eq_true_eq]
            intro h1 h2; rw [h1] at h2; simp at h2)
        rw [wt_false] at d3
        unfold Votes.SafeToNotar at safe
        simp only [hs, Votes.w, Votes.tot, Votes.faulty] at *
        omega
    have d := wt_disjoint (M.stake (M.slot b)) (fun v => M.notar v b' || M.notarFb v b')
      (fun v => M.correct v && M.notar v b) M.voters (by
        intro u _ h1 h2
        simp only [Bool.and_eq_true, Bool.or_eq_true] at h1 h2
        rcases h1 with h1 | h1
        · exact hne (R.one_notar u b' b h2.1 h1 h2.2 hs)
        · simp [none u h2.1] at h1)
    simp only [Votes.w, Votes.tot, Votes.faulty] at *
    omega
  · have K := slow_core F hfin
    have d := wt_disjoint (M.stake (M.slot b)) (fun v => M.notar v b' || M.notarFb v b')
      (fun v => M.correct v && M.final v (M.slot b)) M.voters (by
        intro u _ h1 h2
        simp only [Bool.and_eq_true, Bool.or_eq_true] at h1 h2
        rcases h1 with h1 | h1
        · obtain ⟨c, hcs, hcn, hcc⟩ := R.final_notar u _ h2.1 h2.2
          have : c = b := notar_unique R F hcs hcc hnot
          subst this
          exact hne (R.one_notar u b' c h2.1 h1 hcn hs)
        · have := (R.final_only u _ h2.1 h2.2).2.2 b' hs
          simp_all)
    simp only [Votes.w, Votes.tot, Votes.faulty] at *
    omega

/-- **Slot safety, skip.** The slot of a final block can never be skip-certified. -/
theorem finalized_excludes_skip (R : Rules M when) (F : FaultyBelow20 M) {b : B}
    (h : M.Finalized b) : ¬ M.CertSkip (M.slot b) := by
  intro hc
  have hf := F (M.slot b)
  unfold Votes.CertSkip at hc
  rcases h with h | ⟨hfin, _⟩
  · have K := fast_core F h
    have none : ∀ v, M.correct v = true → M.skipFb v (M.slot b) = false := by
      intro v hv
      cases hfb : M.skipFb v (M.slot b) with
      | false => rfl
      | true =>
        obtain ⟨view, hon, top, htop, safe⟩ := R.skipFb_safe v _ hv hfb
        have ht := htop b
        have d1 := wt_disjoint (M.stake (M.slot b))
          (fun u => Votes.isSkip view u || (Votes.isAnyNotar view u && !Votes.isNotar view b u))
          (fun v => M.correct v && M.notar v b) M.voters (by
            intro u _ h1 h2
            simp only [Bool.and_eq_true, Bool.or_eq_true] at h1 h2
            rcases h1 with h1 | h1
            · have a := (hon u h2.1).2 (by simpa [Votes.isSkip] using h1)
              have := R.notar_not_skip u b h2.1 h2.2
              simp_all
            · cases hu : view u with
              | none => simp [Votes.isAnyNotar, hu] at h1
              | some x =>
                cases x with
                | skip => simp [Votes.isAnyNotar, hu] at h1
                | notar c =>
                  have a := (hon u h2.1).1 c hu
                  have : c = b := R.one_notar u c b h2.1 a.1 h2.2 a.2
                  subst this
                  simp [Votes.isNotar, hu] at h1)
        have d2 := wt_pair (M.stake (M.slot b)) (Votes.isSkip view) (Votes.isAnyNotar view)
          (fun u => Votes.isSkip view u || (Votes.isAnyNotar view u && !Votes.isNotar view b u))
          (Votes.isNotar view b) M.voters (by
            intro u _
            cases hu : view u with
            | none => simp [Votes.isSkip, Votes.isAnyNotar, hu]
            | some x =>
              cases x with
              | skip => simp [Votes.isSkip, Votes.isAnyNotar, hu]
              | notar c =>
                by_cases hcb : c = b <;> simp [Votes.isSkip, Votes.isAnyNotar, Votes.isNotar, hu, hcb])
        -- The subtraction saturates, so skip alone has to be bounded too.
        have d3 := wt_mono (M.stake (M.slot b)) (Votes.isSkip view)
          (fun u => Votes.isSkip view u || (Votes.isAnyNotar view u && !Votes.isNotar view b u)) M.voters
          (by simp_all)
        simp only [Votes.w, Votes.tot, Votes.faulty] at *
        omega
    have d := wt_disjoint (M.stake (M.slot b)) (fun v => M.skip v (M.slot b) || M.skipFb v (M.slot b))
      (fun v => M.correct v && M.notar v b) M.voters (by
        intro u _ h1 h2
        simp only [Bool.and_eq_true, Bool.or_eq_true] at h1 h2
        have a := R.notar_not_skip u b h2.1 h2.2
        have := none u h2.1
        simp_all)
    simp only [Votes.w, Votes.tot, Votes.faulty] at *
    omega
  · have K := slow_core F hfin
    have d := wt_disjoint (M.stake (M.slot b)) (fun v => M.skip v (M.slot b) || M.skipFb v (M.slot b))
      (fun v => M.correct v && M.final v (M.slot b)) M.voters (by
        intro u _ h1 h2
        simp only [Bool.and_eq_true, Bool.or_eq_true] at h1 h2
        have := R.final_only u _ h2.1 h2.2
        simp_all)
    simp only [Votes.w, Votes.tot, Votes.faulty] at *
    omega

/-- Whoever notarizes in the first slot of a window has a certificate-backed parent, also when the
node learned it from a block already finalized there: some correct validator voted before that. -/
theorem first_ready (R : Rules M when) : ∀ n, ∀ v b, when v b ≤ n → M.correct v = true →
    M.notar v b = true → M.first (M.slot b) = true → M.Ready (M.slot b) (M.parent b) := by
  intro n
  induction n with
  | zero =>
    intro v b hw hc hn hf
    rcases R.notar_first v b hc hn hf with h | ⟨u, f, _, _, _, _, hlt⟩
    · exact h
    · omega
  | succ n ih =>
    intro v b hw hc hn hf
    rcases R.notar_first v b hc hn hf with h | ⟨u, f, hu, huf, hsl, hp, hlt⟩
    · exact h
    · have := ih u f (by omega) hu huf (by rw [hsl]; exact hf)
      rwa [hsl, hp] at this

/-- `Desc M a b`: `b` is `a` or descends from it. -/
inductive Desc (M : Votes V B) (a : B) : B → Prop where
  | self : Desc M a a
  | child {b : B} : Desc M a (M.parent b) → Desc M a b

/-- Certified, or notarized by more than 40% of stake that is correct. -/
def Strong (M : Votes V B) (b : B) : Prop :=
  M.Certified b ∨ 2 * M.tot (M.slot b) < 5 * M.w (M.slot b) (fun v => M.correct v && M.notar v b)

/-- Behind every strong block there is a correct notarize vote. If no correct validator used a
fallback vote for it, more than 40% correct stake notarized it. -/
private theorem strong_cases (R : Rules M when) (F : FaultyBelow20 M) {b : B} (h : Strong M b) :
    (∃ u, M.correct u = true ∧ M.notar u b = true) ∧
    ((∃ v, M.correct v = true ∧ M.notarFb v b = true) ∨
      2 * M.tot (M.slot b) < 5 * M.w (M.slot b) (fun v => M.correct v && M.notar v b)) := by
  have hf := F (M.slot b)
  have heavy : 2 * M.tot (M.slot b) < 5 * M.w (M.slot b) (fun v => M.correct v && M.notar v b) →
      ∃ u, M.correct u = true ∧ M.notar u b = true := by
    intro hh
    obtain ⟨u, _, hu⟩ := exists_of_wt_pos (M.stake (M.slot b)) (fun v => M.correct v && M.notar v b)
      M.voters (by simp only [Votes.w] at hh; omega)
    simp only [Bool.and_eq_true] at hu
    exact ⟨u, hu⟩
  rcases h with h | h
  · cases hany : M.voters.any (fun v => M.correct v && M.notarFb v b) with
    | true =>
      obtain ⟨v, _, hv⟩ := List.any_eq_true.mp hany
      simp only [Bool.and_eq_true] at hv
      refine ⟨?_, Or.inl ⟨v, hv⟩⟩
      obtain ⟨⟨view, hon, safe⟩, _⟩ := R.notarFb_safe v b hv.1 hv.2
      have hw : M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (Votes.isNotar view b) := by
        unfold Votes.SafeToNotar at safe
        simp only at safe
        omega
      have u1 := wt_union (M.stake (M.slot b)) (Votes.isNotar view b)
        (fun u => M.correct u && Votes.isNotar view b u) (fun u => !M.correct u) M.voters
        (by intro u _; cases M.correct u <;> simp)
      obtain ⟨u, _, hu⟩ := exists_of_wt_pos (M.stake (M.slot b))
        (fun u => M.correct u && Votes.isNotar view b u) M.voters
        (by simp only [Votes.w, Votes.tot, Votes.faulty] at *; omega)
      simp only [Bool.and_eq_true, Votes.isNotar, decide_eq_true_eq] at hu
      exact ⟨u, hu.1, ((hon u hu.1).1 b hu.2).1⟩
    | false =>
      have hh : 2 * M.tot (M.slot b) < 5 * M.w (M.slot b) (fun v => M.correct v && M.notar v b) := by
        have u1 := wt_union (M.stake (M.slot b)) (fun v => M.notar v b || M.notarFb v b)
          (fun v => M.correct v && M.notar v b) (fun v => !M.correct v) M.voters (by
            intro v hv h1
            have := List.any_eq_false.mp hany v hv
            cases hc : M.correct v <;> simp_all)
        unfold Votes.Certified at h
        simp only [Votes.w, Votes.tot, Votes.faulty] at *
        omega
      exact ⟨heavy hh, Or.inr hh⟩
  · exact ⟨heavy h, Or.inr h⟩

/-- Everything strong at or above the slot of a final block descends from it. -/
theorem strong_descends (R : Rules M when) (F : FaultyBelow20 M) {b : B} (h : M.Finalized b)
    (hg : M.slot M.genesis < M.slot b) :
    ∀ n, ∀ b', M.slot b' ≤ n → M.slot b ≤ M.slot b' → Strong M b' → Desc M b b' := by
  -- One slot: the block itself.
  have same : ∀ b', M.slot b' = M.slot b → Strong M b' → Desc M b b' := by
    intro b' hs hst
    have : b' = b := by
      rcases hst with hc | hh
      · exact finalized_excludes_block R F h hs hc
      · exact no_heavy_rival R h hs hh
    subst this; exact .self
  intro n
  induction n with
  | zero => intro b' h0 hle hst; exact same b' (by omega) hst
  | succ n ih =>
    intro b' hn hle hst
    by_cases hs : M.slot b' = M.slot b
    · exact same b' hs hst
    obtain ⟨⟨u, huc, hun⟩, hcase⟩ := strong_cases R F hst
    have notGen : M.slot b ≤ M.slot (M.parent b') → M.parent b' ≠ M.genesis := by
      intro h1 h2; rw [h2] at h1; omega
    cases hfirst : M.first (M.slot b') with
    | true =>
      obtain ⟨hlt, hcert, hskips⟩ := first_ready R _ u b' (Nat.le_refl _) huc hun hfirst
      have hge : M.slot b ≤ M.slot (M.parent b') := by
        refine Decidable.byContradiction fun hlow => ?_
        exact finalized_excludes_skip R F h (hskips _ (by omega) (by omega))
      refine .child (ih _ (by omega) hge (Or.inl ?_))
      exact hcert.resolve_right (notGen hge)
    | false =>
      have hp := (R.notar_later u b' huc hun hfirst).1
      have hge : M.slot b ≤ M.slot (M.parent b') := by omega
      refine .child (ih _ (by omega) hge ?_)
      rcases hcase with ⟨v, hvc, hvf⟩ | hh
      · exact Or.inl (((R.notarFb_safe v b' hvc hvf).2 hfirst).resolve_right (notGen hge))
      · refine Or.inr ?_
        have ht : M.stake (M.slot b') = M.stake (M.slot (M.parent b')) := by
          rw [← hp] at hfirst ⊢; exact R.table _ hfirst
        have mono := wt_mono (M.stake (M.slot b')) (fun v => M.correct v && M.notar v b')
          (fun v => M.correct v && M.notar v (M.parent b')) M.voters (by
            intro v _ hv
            simp only [Bool.and_eq_true] at hv ⊢
            exact ⟨hv.1, ((R.notar_later v b' hv.1 hv.2 hfirst).2).resolve_right (notGen hge)⟩)
        simp only [Votes.w, Votes.tot, ht] at *
        omega

omit [DecidableEq B] in
private theorem finalized_strong {b : B} (h : M.Finalized b) : Strong M b := by
  refine Or.inl ?_
  have := wt_mono (M.stake (M.slot b)) (fun v => M.notar v b) (fun v => M.notar v b || M.notarFb v b)
    M.voters (by simp_all)
  rcases h with h | ⟨_, h⟩ <;>
    simp only [Votes.CertFast, Votes.CertNotar, Votes.Certified, Votes.w, Votes.tot] at * <;> omega

/-- **Votor safety.** With less than 20% faulty stake, of any two finalized blocks above genesis
the later one descends from the earlier one. -/
theorem votor_safety (R : Rules M when) (F : FaultyBelow20 M) {b b' : B}
    (h : M.Finalized b) (h' : M.Finalized b') (hg : M.slot M.genesis < M.slot b)
    (hle : M.slot b ≤ M.slot b') : Desc M b b' :=
  strong_descends R F h hg _ b' (Nat.le_refl _) hle (finalized_strong h')

/-- In one slot at most one block is ever finalized. -/
theorem finalized_unique (R : Rules M when) (F : FaultyBelow20 M) {b b' : B}
    (h : M.Finalized b) (h' : M.Finalized b') (hs : M.slot b' = M.slot b) : b' = b := by
  refine finalized_excludes_block R F h hs ?_
  rcases finalized_strong h' with hc | hh
  · exact hc
  · have := no_heavy_rival R h hs hh
    subst this
    have mono := wt_mono (M.stake (M.slot b')) (fun v => M.notar v b')
      (fun v => M.notar v b' || M.notarFb v b') M.voters (by simp_all)
    rcases h' with h' | ⟨_, h'⟩ <;>
      simp only [Votes.CertFast, Votes.CertNotar, Votes.Certified, Votes.w, Votes.tot] at * <;> omega

end CrustAfterglow.Votor
