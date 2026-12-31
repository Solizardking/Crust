/-!
# TowerBFT lockouts, as in vote program 4.5.2 (`process_next_vote_slot`)

History only: Votor replaced TowerBFT on mainnet at slot 459,653,000. Votes are listed newest first.
This is one validator's stack. It says nothing about fork choice, thresholds or finality.
-/
namespace CrustAfterglow.Tower

def maxDepth : Nat := 31
def maxSlot : Nat := 2 ^ 64 - 1

structure Vote where
  slot : Nat
  conf : Nat
deriving DecidableEq, Repr

structure State where
  root : Option Nat := none
  votes : List Vote := []
deriving DecidableEq, Repr

inductive Refusal where
  | stale | range
deriving DecidableEq, Repr

/-- Last slot at which the vote still locks out, saturating like `u64`. -/
def Vote.lastLocked (v : Vote) : Nat := min (v.slot + 2 ^ min v.conf maxDepth) maxSlot

def expired (next : Nat) (v : Vote) : Bool := decide (v.lastLocked < next)

/-- Votes gain a confirmation once the stack above them is deep enough. The list below a vote is its index. -/
def grow (depth : Nat) : List Vote → List Vote
  | [] => []
  | v :: t => (if depth > t.length + v.conf then { v with conf := v.conf + 1 } else v) :: grow depth t

/-- A full stack gives its oldest vote to the root. -/
def rootFull (s : State) : State :=
  if s.votes.length = maxDepth then ⟨s.votes.getLast?.map Vote.slot, s.votes.dropLast⟩ else s

def push (next : Nat) (s : State) : State :=
  let t := rootFull ⟨s.root, s.votes.dropWhile (expired next)⟩
  ⟨t.root, grow (t.votes.length + 1) (⟨next, 1⟩ :: t.votes)⟩

/-- A refused vote changes nothing, because the caller gets no state at all. -/
def step (s : State) (next : Nat) : Except Refusal State :=
  if next > maxSlot then .error .range
  else match s.votes with
    | v :: _ => if next ≤ v.slot then .error .stale else .ok (push next s)
    | [] => .ok (push next s)

/-! ## Invariant -/

def Above (root : Option Nat) (slot : Nat) : Prop := ∀ r, root = some r → r < slot

/-- Slots rise strictly, all above the root; depth and confirmations stay within 31. -/
def Good (root : Option Nat) : List Vote → Prop
  | [] => True
  | v :: t => 1 ≤ v.conf ∧ v.conf + t.length ≤ maxDepth ∧ (∀ x ∈ t, x.slot < v.slot) ∧ Above root v.slot ∧ Good root t

theorem good_dropWhile (root p) : ∀ l, Good root l → Good root (l.dropWhile p)
  | [], h => h
  | v :: t, h => by
    simp only [List.dropWhile]; split
    · exact good_dropWhile root p t h.2.2.2.2
    · exact h

theorem grow_slots (d : Nat) : ∀ l, (grow d l).map Vote.slot = l.map Vote.slot
  | [] => rfl
  | v :: t => by simp only [grow, List.map_cons, grow_slots d t]; split <;> rfl

theorem grow_length (d : Nat) (l : List Vote) : (grow d l).length = l.length := by
  simpa using congrArg List.length (grow_slots d l)

theorem mem_grow_slot {d l x} (h : x ∈ grow d l) : ∃ y ∈ l, y.slot = x.slot := by
  have : x.slot ∈ (grow d l).map Vote.slot := List.mem_map_of_mem h
  rw [grow_slots] at this
  simpa using this

theorem good_grow (root) (d : Nat) (hd : d ≤ maxDepth) : ∀ l, Good root l → Good root (grow d l)
  | [], _ => trivial
  | v :: t, ⟨h1, h2, h3, h4, h5⟩ => by
    have ih := good_grow root d hd t h5
    have lt : ∀ x ∈ grow d t, x.slot < v.slot := by
      intro x hx; obtain ⟨y, hy, e⟩ := mem_grow_slot hx; rw [← e]; exact h3 y hy
    simp only [grow]
    split
    · exact ⟨by simp, by simp only [grow_length]; omega, lt, h4, ih⟩
    · exact ⟨h1, by rw [grow_length]; exact h2, lt, h4, ih⟩

theorem good_dropLast (root) : ∀ l, Good root l →
    Good (l.getLast?.map Vote.slot) l.dropLast
  | [], _ => trivial
  | [v], _ => trivial
  | v :: u :: t, ⟨h1, h2, h3, _, h5⟩ => by
    have ih := good_dropLast root (u :: t) h5
    rw [List.dropLast_cons_cons, List.getLast?_cons_cons]
    refine ⟨h1, by simp only [List.length_dropLast, List.length_cons] at *; omega,
      fun x hx => h3 x (List.dropLast_subset _ hx), ?_, ih⟩
    intro r hr
    simp only [Option.map_eq_some_iff] at hr
    obtain ⟨x, hx, rfl⟩ := hr
    exact h3 x (List.mem_of_getLast? hx)

theorem good_length {root} : ∀ {l}, Good root l → l.length ≤ maxDepth
  | [], _ => Nat.zero_le _
  | v :: t, h => by have := h.1; have := h.2.1; simp only [List.length_cons]; omega

theorem mem_dropWhile {p : Vote → Bool} {l : List Vote} {x : Vote} (h : x ∈ l.dropWhile p) : x ∈ l :=
  (List.dropWhile_sublist p).subset h

/-- `step` keeps the invariant. -/
theorem step_good {s s' : State} {next : Nat} (h : Good s.root s.votes) (hr : Above s.root next)
    (e : step s next = .ok s') : Good s'.root s'.votes := by
  have newest : ∀ x ∈ s.votes, x.slot < next := by
    unfold step at e
    split at e
    · simp at e
    · split at e
      · rename_i v t hv
        split at e
        · simp at e
        · rename_i hn
          rw [hv] at h ⊢
          intro x hx
          rcases List.mem_cons.mp hx with rfl | hx
          · omega
          · have := h.2.2.1 x hx; omega
      · rename_i hv; rw [hv]; simp
  have es : s' = push next s := by
    unfold step at e
    split at e
    · simp at e
    · split at e
      · split at e
        · simp at e
        · simpa using e.symm
      · simpa using e.symm
  subst es
  have hd := good_dropWhile s.root (expired next) _ h
  have sub : ∀ x ∈ s.votes.dropWhile (expired next), x.slot < next := fun x hx => newest x (mem_dropWhile hx)
  have hl := good_length hd
  generalize hW : s.votes.dropWhile (expired next) = W at hd sub hl
  simp only [push, rootFull, hW]
  split
  · rename_i hfull
    refine good_grow _ _ (by simp only [List.length_dropLast, maxDepth] at *; omega) _ ?_
    refine ⟨by simp, by simp only [List.length_dropLast, maxDepth] at *; omega,
      fun x hx => sub x (List.dropLast_subset _ hx), ?_, good_dropLast _ _ hd⟩
    intro r hr'
    simp only [Option.map_eq_some_iff] at hr'
    obtain ⟨x, hx, rfl⟩ := hr'
    exact sub x (List.mem_of_getLast? hx)
  · rename_i hn
    refine good_grow _ _ (by simp only [maxDepth] at *; omega) _ ?_
    exact ⟨by simp, by simp only [maxDepth] at *; omega, sub, hr, hd⟩

/-- Every state reached from an empty tower satisfies the invariant. -/
inductive Reachable : State → Prop where
  | start : Reachable {}
  | vote {s s' next} : Reachable s → step s next = .ok s' → Reachable s'

theorem push_ne (next : Nat) (s : State) : (push next s).votes ≠ [] := by simp [push, grow]

theorem reachable_good {s : State} (h : Reachable s) :
    Good s.root s.votes ∧ (s.votes = [] → s.root = none) := by
  induction h with
  | start => exact ⟨trivial, fun _ => rfl⟩
  | @vote s s' next _ e ih =>
    have hr : Above s.root next := by
      intro r hr
      unfold step at e
      split at e
      · simp at e
      · split at e
        · rename_i v t hv
          split at e
          · simp at e
          · have g := ih.1; rw [hv] at g; have := g.2.2.2.1 r hr; omega
        · rename_i hv; rw [ih.2 hv] at hr; simp at hr
    refine ⟨step_good ih.1 hr e, fun hnil => ?_⟩
    exfalso
    unfold step at e
    split at e
    · simp at e
    · split at e
      · split at e
        · simp at e
        · simp only [Except.ok.injEq] at e; subst e; exact push_ne _ _ hnil
      · simp only [Except.ok.injEq] at e; subst e; exact push_ne _ _ hnil

/-! ## Consequences -/

/-- An older or equal slot is refused, whatever the tower holds. -/
theorem stale_refused (s : State) (v t) (next : Nat) (hs : s.votes = v :: t) (h : next ≤ v.slot) :
    ∃ e, step s next = .error e := by
  unfold step; split
  · exact ⟨_, rfl⟩
  · rw [hs]; simp [h]

/-- The exact edge: a vote still locks at `slot + 2^conf` and no longer one slot later. -/
theorem expiry_edge (v : Vote) (next : Nat) (hc : v.conf ≤ maxDepth) (hr : v.slot + 2 ^ v.conf ≤ maxSlot) :
    expired next v = true ↔ v.slot + 2 ^ v.conf < next := by
  simp only [expired, Vote.lastLocked, Nat.min_eq_left hc, Nat.min_eq_left hr, decide_eq_true_eq]

/-- **Lockout.** A vote that still locks out is never dropped: it stays, or it becomes the root. -/
theorem locked_kept (s : State) (next : Nat) (v : Vote) (hv : v ∈ s.votes) (hl : expired next v = false) :
    (∃ u ∈ (push next s).votes, u.slot = v.slot) ∨ (push next s).root = some v.slot := by
  have stay : v ∈ s.votes.dropWhile (expired next) := by
    generalize s.votes = l at hv
    induction l with
    | nil => simp at hv
    | cons x t ih =>
      simp only [List.dropWhile]
      split
      · rcases List.mem_cons.mp hv with rfl | hv
        · simp_all
        · exact ih hv
      · exact hv
  have inGrow : ∀ (d : Nat) (l : List Vote), v ∈ l → ∃ u ∈ grow d l, u.slot = v.slot := by
    intro d l h
    have : v.slot ∈ (grow d l).map Vote.slot := by rw [grow_slots]; exact List.mem_map_of_mem h
    simpa using this
  simp only [push, rootFull]
  split
  · by_cases hin : v ∈ (s.votes.dropWhile (expired next)).dropLast
    · exact Or.inl (inGrow _ _ (List.mem_cons_of_mem _ hin))
    · refine Or.inr ?_
      have hne := List.ne_nil_of_mem stay
      have := List.dropLast_concat_getLast hne
      rw [← this] at stay
      rcases List.mem_append.mp stay with h | h
      · exact (hin h).elim
      · simp only [List.mem_singleton] at h
        simp only [List.getLast?_eq_some_getLast hne, Option.map_some, h]
  · exact Or.inl (inGrow _ _ (List.mem_cons_of_mem _ stay))

/-- The root never goes back. -/
theorem root_monotone {s : State} (h : Reachable s) (next r : Nat) (hr : s.root = some r) :
    ∃ r', (push next s).root = some r' ∧ r ≤ r' := by
  have g := good_dropWhile s.root (expired next) _ (reachable_good h).1
  simp only [push, rootFull]
  split
  · rename_i hfull
    have hne : s.votes.dropWhile (expired next) ≠ [] := by
      intro e; simp only [e, List.length_nil, maxDepth] at hfull; omega
    refine ⟨((s.votes.dropWhile (expired next)).getLast hne).slot,
      by simp only [List.getLast?_eq_some_getLast hne, Option.map_some], ?_⟩
    have all : ∀ l, Good s.root l → ∀ x ∈ l, r < x.slot := by
      intro l
      induction l with
      | nil => simp
      | cons v t ih =>
        intro g x hx
        rcases List.mem_cons.mp hx with rfl | hx
        · exact g.2.2.2.1 r hr
        · exact ih g.2.2.2.2 x hx
    exact Nat.le_of_lt (all _ g _ (List.getLast_mem hne))
  · exact ⟨r, hr, Nat.le_refl _⟩

theorem reachable_bounds {s : State} (h : Reachable s) :
    s.votes.length ≤ 31 ∧ ∀ v ∈ s.votes, 1 ≤ v.conf ∧ v.conf ≤ 31 := by
  have g := (reachable_good h).1
  refine ⟨good_length g, ?_⟩
  generalize s.votes = l at g
  induction l with
  | nil => simp
  | cons v t ih =>
    intro x hx
    rcases List.mem_cons.mp hx with rfl | hx
    · have := g.1; have := g.2.1; simp only [maxDepth] at *; omega
    · exact ih g.2.2.2.2 x hx

/-! ## Counterexample: lockouts alone do not make two validators agree

Both towers below are reachable. One rooted-to-be fork has slot 1, the other slot 2. Safety of the
cluster needs quorum, ancestry and switching rules, which this file does not model. -/
theorem lockouts_are_local :
    step {} 1 = .ok ⟨none, [⟨1, 1⟩]⟩ ∧ step {} 2 = .ok ⟨none, [⟨2, 1⟩]⟩ := ⟨rfl, rfl⟩

end CrustAfterglow.Tower
