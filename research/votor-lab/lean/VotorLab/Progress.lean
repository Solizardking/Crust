import VotorLab.Machine
/-!
# Progress, under conditions

Safety says nothing wrong becomes final. These theorems say when a slot cannot get stuck.
They are conditional on purpose: each one assumes that the votes named in it have arrived.
When that happens on a real network is not proved here, and no time is claimed.
-/
namespace CrustAfterglow.Votor
open Net
variable {V B : Type} [DecidableEq V] [DecidableEq B] {N : Net V B}

/-- Either nothing counts, or some block has exactly the largest notarize stake. -/
theorem top_attained (got : Log V B) (s : Nat) : ∀ l : Log V B,
    N.top got s l = 0 ∨ ∃ b, N.top got s l = (N.votes got).w s (Votes.isNotar (N.view got s) b) := by
  intro l
  induction l with
  | nil => exact Or.inl rfl
  | cons y l ih =>
    obtain ⟨v, x⟩ := y
    cases x <;> simp only [Net.top] <;> try exact ih
    next b =>
      by_cases h : (N.votes got).w s (Votes.isNotar (N.view got s) b) ≤ N.top got s l
      · rw [Nat.max_eq_right h]; exact ih
      · exact Or.inr ⟨b, Nat.max_eq_left (by omega)⟩

omit [DecidableEq B] in
/-- Whoever has voted in the slot is counted. -/
theorem view_of_voted {s : Nat} {v : V} : ∀ L : Log V B, N.voted L v s = true → ∃ x, N.view L s v = some x := by
  intro L h
  have key : ∀ l : Log V B, ((∃ b, (v, .notar b) ∈ l ∧ N.slot b = s) ∨ (v, .skip s) ∈ l) → ∃ x, N.firstVote s v l = some x := by
    intro l
    induction l with
    | nil => simp
    | cons y l ih =>
      intro hm
      obtain ⟨u, z⟩ := y
      unfold Net.firstVote
      by_cases hu : u = v
      · subst hu
        cases z <;> simp only [ite_true]
        case notar b =>
          by_cases hs : N.slot b = s
          · simp [hs]
          · simp only [hs, ite_false]; apply ih; simpa [show ∀ c, N.slot c = s → c ≠ b from fun c h1 h2 => hs (h2 ▸ h1)] using
              hm.imp (fun ⟨c, h1, h2⟩ => ⟨c, by
                rcases List.mem_cons.mp h1 with h1 | h1
                · cases h1; exact (hs h2).elim
                · exact h1, h2⟩) (fun h1 => by simpa using h1)
        case skip t =>
          by_cases hs : t = s
          · simp [hs]
          · simp only [hs, ite_false]; apply ih
            exact hm.imp (fun ⟨c, h1, h2⟩ => ⟨c, by simpa using h1, h2⟩)
              (fun h1 => by simpa [show s ≠ t from fun e => hs e.symm] using h1)
        all_goals exact ih (hm.imp (fun ⟨c, h1, h2⟩ => ⟨c, by simpa using h1, h2⟩) (fun h1 => by simpa using h1))
      · simp only [hu, ite_false]; apply ih
        have hu' : v ≠ u := fun e => hu e.symm
        exact hm.imp (fun ⟨c, h1, h2⟩ => ⟨c, by simpa [hu'] using h1, h2⟩) (fun h1 => by simpa [hu'] using h1)
  apply key
  simp only [Net.voted, Bool.or_eq_true, has_true] at h
  rcases h with ⟨x, hm, hx⟩ | ⟨x, hm, hx⟩
  · cases x <;> simp [Net.isNotarIn] at hx
    exact Or.inl ⟨_, hm, hx⟩
  · cases x <;> simp [Net.isSkipIn] at hx
    subst hx; exact Or.inr hm

/-- **No slot gets stuck.** All correct validators voted in slot `s`, none of them to finalize, and
all of those votes arrived. Then the node program lets every correct validator complete a
certificate: all for one block, or all for skip. (Later slots of a window need certified parents.) -/
theorem slot_resolves (F : FewFaulty N) (L : Log V B) (s : Nat)
    (all : ∀ v ∈ N.voters, N.correct v = true → N.voted L v s = true)
    (open_ : ∀ v ∈ N.voters, N.correct v = true → has L v (isFinalIn s) = false)
    (parents : N.first s = false → ∀ b, N.slot b = s → N.certified L (N.parent b) = true) :
    (∃ b, N.slot b = s ∧ ∀ v ∈ N.voters, N.correct v = true →
      (v, .notar b) ∈ L ∨ N.allow v L L L (.notarFb b) = true) ∨
    (∀ v ∈ N.voters, N.correct v = true → (v, .skip s) ∈ L ∨ N.allow v L L L (.skipFb s) = true) := by
  have hf := F s
  have id' : ∀ y ∈ L, y ∈ L := fun _ => id
  by_cases ht : 2 * (N.votes L).tot s ≤ 5 * N.top L s L
  · -- One block has 40%: everybody may back it.
    have hpos : 0 < N.top L s L := by simp only [Votes.tot, Net.votes] at ht; omega
    rcases top_attained (N := N) L s L with h0 | ⟨b, hb⟩
    · omega
    · have hs : N.slot b = s := by
        obtain ⟨u, _, hu⟩ := exists_of_wt_pos (N.stake s) (Votes.isNotar (N.view L s) b) N.voters (by
          rw [hb] at hpos; exact hpos)
        simp only [Votes.isNotar, decide_eq_true_eq] at hu
        exact ((firstVote_mem id' L id' hu).1 b rfl).2
      refine Or.inl ⟨b, hs, fun v hv hc => Or.inr ?_⟩
      have safe : N.safeToNotar L b = true := by
        simp only [Net.safeToNotar, decide_eq_true_eq, Votes.SafeToNotar]
        left
        rw [hb] at ht
        simpa only [Net.votes, hs] using ht
      subst hs
      simp only [Net.allow, all v hv hc, open_ v hv hc, safe, Bool.not_false, Bool.true_and, Bool.or_eq_true]
      cases hfst : N.first (N.slot b) with
      | true => exact Or.inl rfl
      | false => exact Or.inr (parents hfst b rfl)
  · -- No block has 40%: skip and the smaller blocks do.
    have cover := wt_union (N.stake s) (fun _ => true) (fun u => Votes.isSkip (N.view L s) u || Votes.isAnyNotar (N.view L s) u)
      (fun u => !N.correct u) N.voters (by
        intro u hu _
        cases hc : N.correct u with
        | false => exact Or.inr rfl
        | true =>
          obtain ⟨x, hx⟩ := view_of_voted L (all u hu hc)
          left; cases x <;> simp [Votes.isSkip, Votes.isAnyNotar, hx])
    have split := wt_union (N.stake s) (fun u => Votes.isSkip (N.view L s) u || Votes.isAnyNotar (N.view L s) u) (Votes.isSkip (N.view L s)) (Votes.isAnyNotar (N.view L s)) N.voters
      (by intro u _ h; simpa using h)
    refine Or.inr fun v hv hc => ?_
    have hv' := all v hv hc
    cases hn : has L v (N.isNotarIn s) with
    | false =>
      left
      simp only [Net.voted, hn, Bool.false_or] at hv'
      obtain ⟨x, hm, hx⟩ := has_true.mp hv'
      cases x <;> simp [Net.isSkipIn] at hx
      subst hx; exact hm
    | true =>
      right
      simp only [Net.allow, hn, open_ v hv hc, Bool.not_false, Bool.true_and, Net.safeToSkip, decide_eq_true_eq]
      simp only [Votes.tot, Votes.w, Net.votes, total] at *
      omega

omit [DecidableEq V] [DecidableEq B] in
/-- Correct stake alone reaches every 60% certificate, and 80% too. -/
theorem correct_reach (F : FewFaulty N) (s : Nat) (p : V → Bool)
    (h : ∀ v ∈ N.voters, N.correct v = true → p v = true) :
    4 * total (N.stake s) N.voters ≤ 5 * wt (N.stake s) p N.voters := by
  have hf := F s
  have := wt_union (N.stake s) (fun _ => true) p (fun v => !N.correct v) N.voters (by
    intro v hv _
    cases hc : N.correct v with
    | false => exact Or.inr rfl
    | true => exact Or.inl (h v hv hc))
  simp only [total] at *
  omega

/-- So once they cast the votes that `slot_resolves` allows, the slot has its certificate. -/
theorem resolved_block (F : FewFaulty N) {L : Log V B} {b : B}
    (h : ∀ v ∈ N.voters, N.correct v = true → (v, .notar b) ∈ L ∨ (v, .notarFb b) ∈ L) :
    (N.votes L).Certified b := by
  have := correct_reach F (N.slot b) (fun v => (N.votes L).notar v b || (N.votes L).notarFb v b)
    (by simpa [Net.votes] using h)
  simp only [Votes.Certified, Votes.tot, Votes.w, Net.votes] at *; omega

theorem resolved_skip (F : FewFaulty N) {L : Log V B} {s : Nat}
    (h : ∀ v ∈ N.voters, N.correct v = true → (v, .skip s) ∈ L ∨ (v, .skipFb s) ∈ L) :
    (N.votes L).CertSkip s := by
  have := correct_reach F s (fun v => (N.votes L).skip v s || (N.votes L).skipFb v s)
    (by simpa [Net.votes] using h)
  simp only [Votes.CertSkip, Votes.tot, Votes.w, Net.votes] at *; omega

/-- **Fast path.** All correct validators notarized `b`: it is final after that single round. -/
theorem fast_final (F : FewFaulty N) {L : Log V B} {b : B}
    (h : ∀ v ∈ N.voters, N.correct v = true → (v, .notar b) ∈ L) : (N.votes L).Finalized b := by
  have := correct_reach F (N.slot b) (fun v => (N.votes L).notar v b) (by simpa [Net.votes] using h)
  exact Or.inl (by simpa only [Votes.CertFast, Votes.tot, Votes.w, Net.votes] using this)

/-- **Slow path, first half.** `b` has its 60% notarize certificate, `v` notarized it and cast nothing
else in the slot. Then `v` may finalize. -/
theorem slow_enabled {L : Log V B} {v : V} {b : B} (hc : (N.votes L).CertNotar b) (hn : (v, .notar b) ∈ L)
    (clean : has L v (N.isBadIn (N.slot b)) = false) : N.allow v L L L (.final (N.slot b)) = true := by
  simp only [Net.allow, clean, Bool.not_false, Bool.true_and, List.any_eq_true]
  exact ⟨_, hn, by simp [Net.certNotar, hc]⟩

/-- **Slow path, second half.** Once 60% did, `b` is final, with up to 40% of the stake away. -/
theorem slow_final {L : Log V B} {b : B} (hc : (N.votes L).CertNotar b)
    (h : (N.votes L).CertFinal (N.slot b)) : (N.votes L).Finalized b := Or.inr ⟨h, hc⟩

end CrustAfterglow.Votor
