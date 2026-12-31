import CrustDas.Model

/-! What a page of a secondary index says about the accounts, and what has to hold for that.

`range_query_sound_and_complete` speaks of the index alone: no entry of it is left out of the page. An account that never got an entry is
not its subject. `Follows` is the missing link. No receipt for one question can show it; whoever seals or audits the checkpoint has to go
through all the accounts (`crust_das/audit.py`). -/

namespace CrustDas

/-- The index has an entry for each live account, and no other. -/
def Follows (index : List (Nat × Nat)) (accts : List AccountRecord) : Prop :=
  ∀ p, p ∈ index ↔ p ∈ deriveOwnerIndex accts

/-- With it, a page that passes the range checks has exactly the live accounts of that owner. -/
theorem page_complete_for_accounts (index : List (Nat × Nat)) (accts : List AccountRecord) (hFollows : Follows index accts)
    (hSort : SortedByOwner index) (owner lo hi : Nat) (hBounds : lo ≤ hi ∧ hi ≤ index.length)
    (hInSlice : ∀ k (hk : k < index.length), lo ≤ k → k < hi → index[k].1 = owner)
    (hLeft : ∀ (_ : 0 < lo) (hidx : lo - 1 < index.length), (index[lo - 1]'hidx).1 < owner)
    (hRight : ∀ (hhi : hi < index.length), owner < (index[hi]'hhi).1) (pk : Nat) :
    (∃ k, ∃ hk : k < index.length, lo ≤ k ∧ k < hi ∧ index[k] = (owner, pk)) ↔
      ∃ r ∈ accts, r.isTombstone = false ∧ r.owner = owner ∧ r.pubkey = pk := by
  rw [← secondary_index_sound_and_complete, ← hFollows]
  constructor
  · rintro ⟨k, hk, _, _, h⟩
    exact h ▸ List.getElem_mem hk
  · intro h
    obtain ⟨k, hk, h⟩ := List.getElem_of_mem h
    have := (range_query_sound_and_complete index hSort owner lo hi hBounds hInSlice hLeft hRight k hk).1 (by rw [h])
    exact ⟨k, hk, this.1, this.2, h⟩

/-- Without it they can all pass, and a live account is on no page. -/
theorem range_checks_do_not_see_a_missing_entry :
    ∃ (index : List (Nat × Nat)) (accts : List AccountRecord) (owner lo hi : Nat),
      SortedByOwner index ∧ (lo ≤ hi ∧ hi ≤ index.length) ∧
      (∀ k (hk : k < index.length), lo ≤ k → k < hi → index[k].1 = owner) ∧
      (∀ (_ : 0 < lo) (hidx : lo - 1 < index.length), (index[lo - 1]'hidx).1 < owner) ∧
      (∀ (hhi : hi < index.length), owner < (index[hi]'hhi).1) ∧
      ∃ r ∈ accts, r.isTombstone = false ∧ r.owner = owner ∧ (owner, r.pubkey) ∉ index := by
  refine ⟨[], [⟨1, 0, 0, 0, false, 7, 0, 0⟩], 7, 0, 0, trivial, ⟨Nat.le_refl _, Nat.le_refl _⟩, ?_, ?_, ?_,
    ⟨1, 0, 0, 0, false, 7, 0, 0⟩, by simp, rfl, rfl, by simp⟩
  · intro k hk; exact absurd hk (by simp)
  · intro h; exact absurd h (by simp)
  · intro h; exact absurd h (by simp)

/-! `replay_idempotent` in `Model.lean` says that a value equals itself. This is the statement that its name promises. -/

theorem seen_stays {st st' : IndexState} {ev : Event} (h : applyEvent st ev = some st') {k : EventKey} {d : Nat}
    (hs : lookupSeen k st.seen = some d) : lookupSeen k st'.seen = some d := by
  unfold applyEvent at h
  split at h
  · injection h with h; exact h ▸ hs
  · split at h
    · split at h
      · injection h with h; exact h ▸ hs
      · cases h
    · next hn =>
      have hne : (k == ev.key) = false := by
        cases hk : k == ev.key with
        | false => rfl
        | true => rw [eq_of_beq hk, hn] at hs; cases hs
      dsimp only at h
      split at h
      · split at h <;> (injection h with h; subst h; simp [lookupSeen, hne, hs])
      · injection h with h; subst h; simp [lookupSeen, hne, hs]

theorem seen_after {st st' : IndexState} {ev : Event} (h : applyEvent st ev = some st') (hr : ev.rooted = true) :
    lookupSeen ev.key st'.seen = some ev.payloadDigest := by
  have again := fold_duplicate_idempotent st st' ev h
  unfold applyEvent at h
  simp only [hr, Bool.not_true, Bool.false_eq_true, ite_false] at h
  split at h
  · next d hd =>
    split at h
    · next he => injection h with h; subst h; rw [hd, eq_of_beq he]
    · cases h
  · split at h
    · split at h <;> (injection h with h; subst h; simp [lookupSeen])
    · injection h with h; subst h; simp [lookupSeen]

theorem seen_through {log : List Event} : ∀ {st st' : IndexState}, replayEvents st log = some st' → ∀ {k : EventKey} {d : Nat},
    lookupSeen k st.seen = some d → lookupSeen k st'.seen = some d := by
  induction log with
  | nil => intro st st' h k d hs; injection h with h; exact h ▸ hs
  | cons e rest ih =>
    intro st st' h k d hs
    unfold replayEvents at h
    split at h
    · next hm => exact ih h (seen_stays hm hs)
    · cases h

theorem known_changes_nothing (st : IndexState) : ∀ log : List Event,
    (∀ e ∈ log, e.rooted = true → lookupSeen e.key st.seen = some e.payloadDigest) → replayEvents st log = some st
  | [], _ => rfl
  | e :: rest, h => by
    have he : applyEvent st e = some st := by
      unfold applyEvent
      cases hr : e.rooted with
      | false => simp
      | true => simp [h e (by simp) hr]
    unfold replayEvents
    rw [he]
    exact known_changes_nothing st rest fun x hx => h x (by simp [hx])

/-- A journal that was taken once can be given again as a whole, or any part of it in any order: nothing changes. -/
theorem replay_again_changes_nothing (st st' : IndexState) (log again : List Event) (h : replayEvents st log = some st')
    (hpart : ∀ e ∈ again, e ∈ log) : replayEvents st' again = some st' := by
  apply known_changes_nothing
  intro e he hr
  have hm := hpart e he
  clear he hpart
  induction log generalizing st with
  | nil => cases hm
  | cons x rest ih =>
    unfold replayEvents at h
    split at h
    · next mid hx =>
      rcases List.mem_cons.1 hm with rfl | hm
      · exact seen_through h (seen_after hx hr)
      · exact ih mid h hm
    · cases h

end CrustDas
