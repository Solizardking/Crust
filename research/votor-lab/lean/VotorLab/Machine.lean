import CrustAfterglow.Votor
/-!
# A node that runs, and a proof that it keeps the rules

`Votor.lean` proves safety for validators that keep `Rules`. Here a validator is a program: `allow`
looks at what the node signed and at the votes it has received, and answers whether it may sign one more.

The network is an adversary. A node has received *some* of the votes signed so far: any part, in any
order, however late. So loss, delay, reordering, repeats, partitions and restarts are all covered.
Faulty validators sign anything. The one thing a correct node must not lose is its own history.

`run_safety`: with less than 20% faulty stake, every such run is safe. `Rules` is no longer assumed.
-/
namespace CrustAfterglow.Votor

/-- What can be signed. -/
inductive Ballot (B : Type) where
  | notar (b : B)
  | skip (s : Nat)
  | notarFb (b : B)
  | skipFb (s : Nat)
  | final (s : Nat)
deriving DecidableEq, Repr

/-- The parts that don't change during a run. A block fixes its slot and its parent. -/
structure Net (V B : Type) where
  voters : List V
  stake : Nat → V → Nat
  correct : V → Bool
  slot : B → Nat
  parent : B → B
  genesis : B
  first : Nat → Bool

variable {V B : Type} [DecidableEq V] [DecidableEq B] (N : Net V B)

abbrev Log (V B : Type) := List (V × Ballot B)

namespace Net

/-- The votes of a log, in the terms of `Votor.lean`. -/
def votes (L : Log V B) : Votes V B where
  voters := N.voters
  stake := N.stake
  correct := N.correct
  slot := N.slot
  parent := N.parent
  genesis := N.genesis
  first := N.first
  notar := fun v b => decide ((v, .notar b) ∈ L)
  skip := fun v s => decide ((v, .skip s) ∈ L)
  notarFb := fun v b => decide ((v, .notarFb b) ∈ L)
  skipFb := fun v s => decide ((v, .skipFb s) ∈ L)
  final := fun v s => decide ((v, .final s) ∈ L)

section
variable (M : Votes V B)
instance (b : B) : Decidable (M.CertNotar b) := by unfold Votes.CertNotar; infer_instance
instance (b : B) : Decidable (M.CertFast b) := by unfold Votes.CertFast; infer_instance
instance (b : B) : Decidable (M.Certified b) := by unfold Votes.Certified; infer_instance
instance (s : Nat) : Decidable (M.CertSkip s) := by unfold Votes.CertSkip; infer_instance
instance (s : Nat) : Decidable (M.CertFinal s) := by unfold Votes.CertFinal; infer_instance
instance (b : B) (view : V → Option (First B)) : Decidable (M.SafeToNotar b view) := by
  unfold Votes.SafeToNotar; infer_instance
end

/-! What a node works out from the votes it has. Every line is a check that runs. -/
def certNotar (got : Log V B) (b : B) : Bool := decide (Votes.CertNotar (N.votes got) b)
def certified (got : Log V B) (b : B) : Bool :=
  decide (b = N.genesis) || decide (Votes.Certified (N.votes got) b)
def certSkip (got : Log V B) (s : Nat) : Bool := decide (Votes.CertSkip (N.votes got) s)
def finalized (got : Log V B) (b : B) : Bool :=
  decide (Votes.CertFast (N.votes got) b) ||
    (decide (Votes.CertFinal (N.votes got) (N.slot b)) && decide (Votes.CertNotar (N.votes got) b))
/-- Every slot from `p + 1` to `p + n` has a skip certificate. -/
def skips (got : Log V B) (p : Nat) : Nat → Bool
  | 0 => true
  | n + 1 => N.certSkip got (p + n + 1) && skips got p n
def ready (got : Log V B) (s : Nat) (p : B) : Bool :=
  decide (N.slot p < s) && N.certified got p && N.skips got (N.slot p) (s - N.slot p - 1)

/-- The first notarize or skip vote of `v` for slot `s` that the node has. -/
def firstVote (s : Nat) (v : V) : Log V B → Option (First B)
  | [] => none
  | (u, x) :: l =>
    if u = v then
      match x with
      | .notar b => if N.slot b = s then some (.notar b) else firstVote s v l
      | .skip t => if t = s then some .skip else firstVote s v l
      | _ => firstVote s v l
    else firstVote s v l
def view (got : Log V B) (s : Nat) (v : V) : Option (First B) := N.firstVote s v got

/-- Notarize stake of the largest block, among those that the node has votes for. -/
def top (got : Log V B) (s : Nat) : Log V B → Nat
  | [] => 0
  | (_, .notar b) :: l => max (Votes.w (N.votes got) s (Votes.isNotar (N.view got s) b)) (top got s l)
  | _ :: l => top got s l

def safeToNotar (got : Log V B) (b : B) : Bool :=
  decide (Votes.SafeToNotar (N.votes got) b (N.view got (N.slot b)))
def safeToSkip (got : Log V B) (s : Nat) : Bool :=
  let M := N.votes got
  decide (2 * M.tot s ≤ 5 * (M.w s (Votes.isSkip (N.view got s)) +
    (M.w s (Votes.isAnyNotar (N.view got s)) - N.top got s got)))

/-- Does `v` have a vote `p` in the log? -/
def has (L : Log V B) (v : V) (p : Ballot B → Bool) : Bool := L.any fun x => decide (x.1 = v) && p x.2
def isNotarIn (s : Nat) : Ballot B → Bool | .notar b => decide (N.slot b = s) | _ => false
def isSkipIn (s : Nat) : Ballot B → Bool | .skip t => decide (t = s) | _ => false
def isBadIn (s : Nat) : Ballot B → Bool
  | .skip t => decide (t = s) | .skipFb t => decide (t = s) | .notarFb b => decide (N.slot b = s) | _ => false
def isFinalIn (s : Nat) : Ballot B → Bool | .final t => decide (t = s) | _ => false
/-- `VoteHistory::voted`: a notarize or skip vote in the slot. -/
def voted (L : Log V B) (v : V) (s : Nat) : Bool := has L v (N.isNotarIn s) || has L v (isSkipIn s)

/-- **The node.** May `v` sign this, given its own votes in `own`? `got` holds the votes it
has received. `seen` holds the votes behind the certificates it has: those and any that a peer's
certificate brought. Fallback votes look at `got` only, as in Agave. -/
def allow (v : V) (own got seen : Log V B) : Ballot B → Bool
  -- `try_notar`
  | .notar b => !N.voted own v (N.slot b) &&
      if N.first (N.slot b) then
        N.ready seen (N.slot b) (N.parent b) ||
          -- `add_missing_parent_ready`: a block with this parent is already final here
          seen.any fun x => match x.2 with
            | .notar f => decide (N.slot f = N.slot b) && decide (N.parent f = N.parent b) && N.finalized seen f
            | _ => false
      else decide (N.slot (N.parent b) + 1 = N.slot b) &&
        (decide (N.parent b = N.genesis) || has own v (fun x => decide (x = .notar (N.parent b))))
  -- `try_skip_window`
  | .skip s => !N.voted own v s
  -- `SafeToNotar`
  | .notarFb b => N.voted own v (N.slot b) && !has own v (isFinalIn (N.slot b)) && N.safeToNotar got b &&
      (N.first (N.slot b) || N.certified seen (N.parent b))
  -- `SafeToSkip`
  | .skipFb s => has own v (N.isNotarIn s) && !has own v (isFinalIn s) && N.safeToSkip got s
  -- `try_final`
  | .final s => !has own v (N.isBadIn s) &&
      own.any fun x => decide (x.1 = v) && match x.2 with
        | .notar b => decide (N.slot b = s) && N.certNotar seen b
        | _ => false

/-- Every log that a run can lead to, newest vote first. -/
inductive Run : Log V B → Prop where
  | start : Run []
  /-- A faulty validator signs anything. -/
  | faulty {L} (v : V) (x : Ballot B) : Run L → N.correct v = false → Run ((v, x) :: L)
  /-- A correct one asks `allow`, with its whole history and any parts of what was ever signed. -/
  | node {L} (v : V) (x : Ballot B) (got seen : Log V B) : Run L → (∀ y ∈ got, y ∈ L) → (∀ y ∈ seen, y ∈ L) →
      N.allow v L got seen x = true → Run ((v, x) :: L)

end Net

/-! ## Facts about the pieces -/
variable {N}

omit [DecidableEq B] in
theorem has_true {L : Log V B} {v : V} {p : Ballot B → Bool} :
    Net.has L v p = true ↔ ∃ x, (v, x) ∈ L ∧ p x = true := by
  simp only [Net.has, List.any_eq_true, Bool.and_eq_true, decide_eq_true_eq]
  constructor
  · rintro ⟨⟨u, x⟩, hm, rfl, hp⟩; exact ⟨x, hm, hp⟩
  · rintro ⟨x, hm, hp⟩; exact ⟨(v, x), hm, rfl, hp⟩

omit [DecidableEq B] in
theorem has_false {L : Log V B} {v : V} {p : Ballot B → Bool} (h : Net.has L v p = false)
    {x : Ballot B} (hm : (v, x) ∈ L) : p x = false := by
  cases hp : p x with
  | false => rfl
  | true => rw [has_true.mpr ⟨x, hm, hp⟩] at h; cases h

/-- Fewer votes, less stake. -/
theorem w_mono (got L : Log V B) (s : Nat) (p q : V → Bool) (h : ∀ v, p v = true → q v = true) :
    (N.votes got).w s p ≤ (N.votes L).w s q := wt_mono _ _ _ _ fun v _ => h v

section Mono
variable {got L : Log V B} (h : ∀ y ∈ got, y ∈ L)
include h

theorem certNotar_mono {b : B} (c : (N.votes got).CertNotar b) : (N.votes L).CertNotar b := by
  have := w_mono (N := N) got L (N.slot b) (fun v => (N.votes got).notar v b) (fun v => (N.votes L).notar v b)
    (by simp only [Net.votes, decide_eq_true_eq]; exact fun v => h _)
  unfold Votes.CertNotar Votes.tot at *; simp only [Net.votes, Votes.w] at *; omega

theorem certFast_mono {b : B} (c : (N.votes got).CertFast b) : (N.votes L).CertFast b := by
  have := w_mono (N := N) got L (N.slot b) (fun v => (N.votes got).notar v b) (fun v => (N.votes L).notar v b)
    (by simp only [Net.votes, decide_eq_true_eq]; exact fun v => h _)
  unfold Votes.CertFast Votes.tot at *; simp only [Net.votes, Votes.w] at *; omega

theorem certFinal_mono {s : Nat} (c : (N.votes got).CertFinal s) : (N.votes L).CertFinal s := by
  have := w_mono (N := N) got L s (fun v => (N.votes got).final v s) (fun v => (N.votes L).final v s)
    (by simp only [Net.votes, decide_eq_true_eq]; exact fun v => h _)
  unfold Votes.CertFinal Votes.tot at *; simp only [Net.votes, Votes.w] at *; omega

theorem certSkip_mono {s : Nat} (c : (N.votes got).CertSkip s) : (N.votes L).CertSkip s := by
  have := w_mono (N := N) got L s (fun v => (N.votes got).skip v s || (N.votes got).skipFb v s)
    (fun v => (N.votes L).skip v s || (N.votes L).skipFb v s)
    (by simp only [Net.votes, Bool.or_eq_true, decide_eq_true_eq]; exact fun v => Or.imp (h _) (h _))
  unfold Votes.CertSkip Votes.tot at *; simp only [Net.votes, Votes.w] at *; omega

theorem certified_mono {b : B} (c : (N.votes got).Certified b) : (N.votes L).Certified b := by
  have := w_mono (N := N) got L (N.slot b) (fun v => (N.votes got).notar v b || (N.votes got).notarFb v b)
    (fun v => (N.votes L).notar v b || (N.votes L).notarFb v b)
    (by simp only [Net.votes, Bool.or_eq_true, decide_eq_true_eq]; exact fun v => Or.imp (h _) (h _))
  unfold Votes.Certified Votes.tot at *; simp only [Net.votes, Votes.w] at *; omega

theorem finalized_mono {b : B} (c : (N.votes got).Finalized b) : (N.votes L).Finalized b :=
  c.imp (certFast_mono h) (And.imp (certFinal_mono h) (certNotar_mono h))

theorem ready_mono {s : Nat} {p : B} (c : (N.votes got).Ready s p) : (N.votes L).Ready s p :=
  ⟨c.1, c.2.1.imp (certified_mono h) id, fun x h1 h2 => certSkip_mono h (c.2.2 x h1 h2)⟩

omit [DecidableEq B] in
theorem firstVote_mem {s : Nat} {v : V} {x : First B} :
    ∀ l : Log V B, (∀ y ∈ l, y ∈ got) → N.firstVote s v l = some x →
      (∀ b, x = .notar b → (v, .notar b) ∈ L ∧ N.slot b = s) ∧ (x = .skip → (v, .skip s) ∈ L) := by
  intro l
  induction l with
  | nil => intro _ hx; simp [Net.firstVote] at hx
  | cons y l ih =>
    intro hl hx
    have hrest := ih (fun z hz => hl z (List.mem_cons_of_mem _ hz))
    have hy : y ∈ L := h _ (hl y List.mem_cons_self)
    obtain ⟨u, z⟩ := y
    unfold Net.firstVote at hx
    split at hx
    next hu =>
      subst hu
      cases z <;> simp only at hx
      case notar b =>
        split at hx
        next hs => cases hx; exact ⟨fun c hc => by injection hc with hc; subst hc; exact ⟨hy, hs⟩, fun hc => by cases hc⟩
        next => exact hrest hx
      case skip t =>
        split at hx
        next hs => cases hx; subst hs; exact ⟨fun c hc => (by cases hc), fun _ => hy⟩
        next => exact hrest hx
      all_goals exact hrest hx
    next => exact hrest hx

theorem view_honest (s : Nat) : (N.votes L).Honest s (N.view got s) := by
  intro v _
  refine ⟨fun b hb => ?_, fun hs => ?_⟩
  · have := (firstVote_mem h got (fun _ => id) hb).1 b rfl
    exact ⟨by simpa [Net.votes] using this.1, this.2⟩
  · simpa [Net.votes] using (firstVote_mem h got (fun _ => id) hs).2 rfl
end Mono

theorem top_ge (got : Log V B) (s : Nat) (v : V) (b : B) :
    ∀ l : Log V B, (v, .notar b) ∈ l →
      (N.votes got).w s (Votes.isNotar (N.view got s) b) ≤ N.top got s l := by
  intro l
  induction l with
  | nil => simp
  | cons y l ih =>
    intro hm
    obtain ⟨u, x⟩ := y
    rcases List.mem_cons.mp hm with hm | hm
    · cases hm; simp only [Net.top]; exact Nat.le_max_left _ _
    · have := ih hm
      cases x <;> simp only [Net.top] <;> first | exact this | exact Nat.le_trans this (Nat.le_max_right _ _)

/-- `top` really is the largest, also for blocks the node never heard of. -/
theorem top_bounds (got : Log V B) (s : Nat) (b : B) :
    (N.votes got).w s (Votes.isNotar (N.view got s) b) ≤ N.top got s got := by
  refine Decidable.byContradiction fun hlt => ?_
  obtain ⟨v, _, hv⟩ := exists_of_wt_pos (N.stake s) (Votes.isNotar (N.view got s) b) N.voters (by
    simp only [Votes.w, Net.votes] at hlt; omega)
  simp only [Votes.isNotar, decide_eq_true_eq] at hv
  exact hlt (top_ge got s v b got ((firstVote_mem (L := got) (fun _ => id) got (fun _ => id) hv).1 b rfl).1)

theorem skips_spec {got : Log V B} {p : Nat} : ∀ n, N.skips got p n = true →
    ∀ x, p < x → x ≤ p + n → (N.votes got).CertSkip x := by
  intro n
  induction n with
  | zero => intro _ x h1 h2; omega
  | succ n ih =>
    intro h x h1 h2
    simp only [Net.skips, Bool.and_eq_true, Net.certSkip, decide_eq_true_eq] at h
    by_cases hx : x = p + n + 1
    · subst hx; exact h.1
    · exact ih h.2 x h1 (by omega)

theorem certified_spec {got : Log V B} {b : B} (h : N.certified got b = true) :
    (N.votes got).Certified b ∨ b = N.genesis := by
  simp only [Net.certified, Bool.or_eq_true, decide_eq_true_eq] at h
  exact h.symm

theorem ready_spec {got : Log V B} {s : Nat} {p : B} (h : N.ready got s p = true) : (N.votes got).Ready s p := by
  simp only [Net.ready, Bool.and_eq_true, decide_eq_true_eq] at h
  exact ⟨h.1.1, certified_spec h.1.2, fun x h1 h2 => skips_spec _ h.2 x h1 (by simp only [Net.votes] at h2 h1; omega)⟩

theorem finalized_spec {got : Log V B} {b : B} (h : N.finalized got b = true) : (N.votes got).Finalized b := by
  simp only [Net.finalized, Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq] at h
  exact h

/-- When a vote was first signed: its place in the log, counted from the oldest. -/
def place (x : V × Ballot B) : Log V B → Nat
  | [] => 0
  | y :: l => if x ∈ l then place x l else if x = y then l.length + 1 else 0

theorem place_le (x : V × Ballot B) (l : Log V B) : place x l ≤ l.length := by
  induction l with
  | nil => simp [place]
  | cons y l ih => simp only [place, List.length_cons]; split; omega; split <;> omega

theorem place_old {x y : V × Ballot B} {l : Log V B} (h : x ∈ l) : place x (y :: l) = place x l := by
  simp [place, h]

theorem place_new {y : V × Ballot B} {l : Log V B} (h : y ∉ l) : place y (y :: l) = l.length + 1 := by
  simp [place, h]

omit [DecidableEq V] [DecidableEq B] in
/-- A final block has a notarize vote of a correct validator. -/
theorem finalized_voter {M : Votes V B} (F : FaultyBelow20 M) {b : B} (h : M.Finalized b) :
    ∃ u, M.correct u = true ∧ M.notar u b = true := by
  have hf := F (M.slot b)
  have hc : 3 * M.tot (M.slot b) ≤ 5 * M.w (M.slot b) (fun v => M.notar v b) := by
    rcases h with h | ⟨_, h⟩
    · unfold Votes.CertFast at h; omega
    · exact h
  have := wt_union (M.stake (M.slot b)) (fun v => M.notar v b) (fun v => M.correct v && M.notar v b)
    (fun v => !M.correct v) M.voters (by intro v _; cases M.correct v <;> simp)
  obtain ⟨u, _, hu⟩ := exists_of_wt_pos (M.stake (M.slot b)) (fun v => M.correct v && M.notar v b) M.voters
    (by simp only [Votes.w, Votes.tot, Votes.faulty] at *; omega)
  simp only [Bool.and_eq_true] at hu
  exact ⟨u, hu⟩

/-! ## The node keeps the rules -/

/-- The stake table changes only between leader windows. -/
def Tables (N : Net V B) : Prop := ∀ s, N.first (s + 1) = false → N.stake (s + 1) = N.stake s
/-- Less than 20% faulty stake, in every slot's table. -/
def FewFaulty (N : Net V B) : Prop := ∀ s, 5 * wt (N.stake s) (fun v => !N.correct v) N.voters < total (N.stake s) N.voters

def whenIn (L : Log V B) (v : V) (b : B) : Nat := place (v, .notar b) L

/-- One more vote, either of a faulty validator or allowed by `allow`, breaks no rule. -/
theorem step_rules (F : FewFaulty N) {L : Log V B} (R : Rules (N.votes L) (whenIn L)) {v : V} {x : Ballot B}
    (act : N.correct v = true → ∃ got seen : Log V B, (∀ y ∈ got, y ∈ L) ∧ (∀ y ∈ seen, y ∈ L) ∧ N.allow v L got seen x = true) :
    Rules (N.votes ((v, x) :: L)) (whenIn ((v, x) :: L)) := by
  have sub : ∀ y ∈ L, y ∈ (v, x) :: L := fun y => List.mem_cons_of_mem _
  -- A vote of the longer log is the new one or an old one.
  have cases' : ∀ {u y}, (u, y) ∈ (v, x) :: L → (u = v ∧ y = x) ∨ (u, y) ∈ L := by
    intro u y h; simpa using h
  have honest : ∀ {s view}, (N.votes L).Honest s view → (N.votes ((v, x) :: L)).Honest s view := by
    intro s view h u hu
    refine ⟨fun b hb => ?_, fun hs => ?_⟩
    · have := (h u hu).1 b hb
      simp only [Net.votes, decide_eq_true_eq] at this ⊢
      exact ⟨sub _ this.1, this.2⟩
    · have := (h u hu).2 hs
      simp only [Net.votes, decide_eq_true_eq] at this ⊢
      exact sub _ this
  have fresh : ∀ {s}, N.voted L v s = false →
      (∀ b, N.slot b = s → (v, .notar b) ∉ L) ∧ (v, .skip s) ∉ L := by
    intro s h
    simp only [Net.voted, Bool.or_eq_false_iff] at h
    refine ⟨fun b hb hm => ?_, fun hm => ?_⟩
    · have := has_false h.1 hm; simp [Net.isNotarIn, hb] at this
    · have := has_false h.2 hm; simp [Net.isSkipIn] at this
  constructor
  case one_notar =>
    intro u b b' hc h h' hs
    simp only [Net.votes, decide_eq_true_eq] at hc h h' hs
    rcases cases' h with ⟨rfl, e⟩ | o <;> rcases cases' h' with ⟨e1, e'⟩ | o'
    · rw [← e'] at e; cases e; rfl
    · obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
      exact ((fresh ha.1).1 b' hs.symm o').elim
    · subst e1; obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e'; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
      exact ((fresh ha.1).1 b hs o).elim
    · exact R.one_notar u b b' hc (by simpa [Net.votes] using o) (by simpa [Net.votes] using o') hs
  case notar_not_skip =>
    intro u b hc h
    simp only [Net.votes, decide_eq_true_eq] at hc h
    simp only [Net.votes, decide_eq_false_iff_not]
    intro h'
    rcases cases' h with ⟨rfl, e⟩ | o <;> rcases cases' h' with ⟨e1, e'⟩ | o'
    · rw [← e'] at e; cases e
    · obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
      exact (fresh ha.1).2 o'
    · subst e1; obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e'; simp only [Net.allow, Bool.not_eq_true'] at ha
      exact (fresh ha).1 b rfl o
    · have := R.notar_not_skip u b hc (by simpa [Net.votes] using o)
      simp only [Net.votes, decide_eq_false_iff_not] at this
      exact this o'
  case final_notar =>
    intro u s hc h
    simp only [Net.votes, decide_eq_true_eq] at hc h
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨got, seen, hg, hk, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, List.any_eq_true, decide_eq_true_eq] at ha
      obtain ⟨_, ⟨w, y⟩, hm, hw, hy⟩ := ha
      simp only at hw hy; subst hw
      split at hy
      next b =>
        simp only [Bool.and_eq_true, decide_eq_true_eq, Net.certNotar] at hy
        exact ⟨b, hy.1, by simpa [Net.votes] using sub _ hm, certNotar_mono (fun z hz => sub z (hk z hz)) hy.2⟩
      next => cases hy
    · obtain ⟨b, h1, h2, h3⟩ := R.final_notar u s hc (by simpa [Net.votes] using o)
      simp only [Net.votes, decide_eq_true_eq] at h2
      exact ⟨b, h1, by simpa [Net.votes] using Or.inr h2, certNotar_mono sub h3⟩
  case final_only =>
    intro u s hc h
    simp only [Net.votes, decide_eq_true_eq] at hc h
    simp only [Net.votes, decide_eq_false_iff_not]
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
      have bad : ∀ {y}, (u, y) ∈ (u, .final s) :: L → N.isBadIn s y = false := by
        intro y hy
        rcases cases' hy with ⟨_, rfl⟩ | hy
        · rfl
        · exact has_false ha.1 hy
      exact ⟨fun h' => by simpa [Net.isBadIn] using bad h', fun h' => by simpa [Net.isBadIn] using bad h',
        fun b hb h' => by simpa [Net.isBadIn, hb] using bad h'⟩
    · have old := R.final_only u s hc (by simpa [Net.votes] using o)
      simp only [Net.votes, decide_eq_false_iff_not] at old
      obtain ⟨b0, hb0, hn0, _⟩ := R.final_notar u s hc (by simpa [Net.votes] using o)
      simp only [Net.votes, decide_eq_true_eq] at hn0 hb0
      refine ⟨fun h' => ?_, fun h' => ?_, fun b hb h' => ?_⟩ <;> rcases cases' h' with ⟨rfl, e⟩ | o'
      · obtain ⟨_, _, _, _, ha⟩ := act hc
        subst e; simp only [Net.allow, Bool.not_eq_true'] at ha
        exact (fresh ha).1 b0 hb0 hn0
      · exact old.1 o'
      · obtain ⟨_, _, _, _, ha⟩ := act hc
        subst e; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
        have := has_false ha.1.2 o; simp [Net.isFinalIn] at this
      · exact old.2.1 o'
      · obtain ⟨_, _, _, _, ha⟩ := act hc
        subst e; simp only [Net.allow, Bool.and_eq_true, Bool.not_eq_true'] at ha
        have := has_false ha.1.1.2 o; simp [Net.isFinalIn, hb] at this
      · exact old.2.2 b hb o'
  case notarFb_safe =>
    intro u b hc h
    simp only [Net.votes, decide_eq_true_eq] at hc h
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨got, seen, hg, hk, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, Bool.or_eq_true, Net.safeToNotar, decide_eq_true_eq] at ha
      refine ⟨⟨_, honest (view_honest hg _), ha.1.2⟩, fun hf => ?_⟩
      rcases ha.2 with h1 | h1
      · simp only [Net.votes] at hf; rw [hf] at h1; cases h1
      · exact (certified_spec h1).imp (certified_mono fun z hz => sub z (hk z hz)) id
    · obtain ⟨⟨view, h1, h2⟩, h3⟩ := R.notarFb_safe u b hc (by simpa [Net.votes] using o)
      exact ⟨⟨view, honest h1, h2⟩, fun hf => (h3 hf).imp (certified_mono sub) id⟩
  case skipFb_safe =>
    intro u s hc h
    simp only [Net.votes, decide_eq_true_eq] at hc h
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨got, seen, hg, hk, ha⟩ := act hc
      subst e; simp only [Net.allow, Bool.and_eq_true, Net.safeToSkip, decide_eq_true_eq] at ha
      exact ⟨_, honest (view_honest hg _), N.top got s got, top_bounds got s, ha.2⟩
    · obtain ⟨view, h1, h2⟩ := R.skipFb_safe u s hc (by simpa [Net.votes] using o)
      exact ⟨view, honest h1, h2⟩
  case notar_first =>
    intro u b hc h hf
    simp only [Net.votes, decide_eq_true_eq] at hc h hf
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨got, seen, hg, hk, ha⟩ := act hc
      subst e
      simp only [Net.allow, hf, ite_true, Bool.and_eq_true, Bool.not_eq_true', Bool.or_eq_true, List.any_eq_true] at ha
      obtain ⟨hv, hr | ⟨⟨w, y⟩, _, hy⟩⟩ := ha
      · exact Or.inl (ready_mono (fun z hz => sub z (hk z hz)) (ready_spec hr))
      · simp only at hy
        split at hy
        next f _ =>
          simp only [Bool.and_eq_true, decide_eq_true_eq] at hy
          obtain ⟨u', hu', hn'⟩ := finalized_voter (M := N.votes seen) (fun s => F s) (finalized_spec hy.2)
          simp only [Net.votes, decide_eq_true_eq] at hn'
          have hm := hk _ hn'
          refine Or.inr ⟨u', f, hu', by simpa [Net.votes] using Or.inr hm, hy.1.1, hy.1.2, ?_⟩
          simp only [whenIn]
          rw [place_old hm, place_new ((fresh hv).1 b rfl)]
          exact Nat.lt_succ_of_le (place_le _ _)
        next => cases hy
    · rcases R.notar_first u b hc (by simpa [Net.votes] using o) hf with hr | ⟨u', f, h1, h2, h3, h4, h5⟩
      · exact Or.inl (ready_mono sub hr)
      · simp only [Net.votes, decide_eq_true_eq] at h2
        refine Or.inr ⟨u', f, h1, by simpa [Net.votes] using Or.inr h2, h3, h4, ?_⟩
        simp only [whenIn] at h5 ⊢
        rwa [place_old h2, place_old o]
  case notar_later =>
    intro u b hc h hf
    simp only [Net.votes, decide_eq_true_eq] at hc h hf ⊢
    rcases cases' h with ⟨rfl, e⟩ | o
    · obtain ⟨_, _, _, _, ha⟩ := act hc
      subst e
      simp only [Net.allow, hf, Bool.false_eq_true, ite_false, Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq] at ha
      refine ⟨ha.2.1, ha.2.2.symm.imp (fun h1 => ?_) id⟩
      obtain ⟨y, hy, hp⟩ := has_true.mp h1
      simp only [decide_eq_true_eq] at hp
      subst hp; exact sub _ hy
    · have := R.notar_later u b hc (by simpa [Net.votes] using o) hf
      simp only [Net.votes, decide_eq_true_eq] at this
      exact ⟨this.1, this.2.imp (sub _) id⟩
  case table => exact R.table

/-- **Refinement.** After any run, the votes keep every rule of `Votor.lean`. -/
theorem run_rules (T : Tables N) (F : FewFaulty N) {L : Log V B} (h : N.Run L) :
    Rules (N.votes L) (whenIn L) := by
  induction h with
  | start => constructor <;> simp_all [Net.votes, Tables]
  | faulty v x _ hv ih => exact step_rules F ih fun hc => by rw [hv] at hc; cases hc
  | node v x got seen _ hg hk ha ih => exact step_rules F ih fun _ => ⟨got, seen, hg, hk, ha⟩

/-- **Safety of every run.** With less than 20% faulty stake, whatever the network does: of any two
final blocks above genesis, the later one descends from the earlier one. -/
theorem run_safety (T : Tables N) (F : FewFaulty N) {L : Log V B} (h : N.Run L) {b b' : B}
    (hb : (N.votes L).Finalized b) (hb' : (N.votes L).Finalized b') (hg : N.slot N.genesis < N.slot b)
    (hle : N.slot b ≤ N.slot b') : Desc (N.votes L) b b' :=
  votor_safety (run_rules T F h) (fun s => F s) hb hb' hg hle

end CrustAfterglow.Votor
