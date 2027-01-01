import VotorLab.Progress
/-!
# Checking a recorded run

A trace lists, in order, who received which vote and who signed what. `replay` asks the node program
at every vote. `replay_sound`: a trace it accepts is a run, so `run_safety` holds for it.
The checker does not look at signatures. It checks decisions.
-/
namespace CrustAfterglow.Votor

/-- One line of a trace. -/
inductive Event (V B : Type) where
  /-- `v` receives the vote with this number, counted from the first vote signed. -/
  | recv (v : V) (i : Nat)
  /-- A peer's certificate brings this vote. It counts for certificates only. -/
  | cert (v : V) (i : Nat)
  | vote (v : V) (x : Ballot B)
  /-- `v` restarts. It keeps its own votes and the facts it had saved (a block notarized, a parent ready).
  So what it received still counts for certificates, and no longer for the fallback votes. -/
  | restart (v : V)
deriving Repr

variable {V B : Type} [DecidableEq V] [DecidableEq B] (N : Net V B)

/-- All votes, newest first, and what each node has received, newest first. -/
structure State (V B : Type) where
  log : Log V B := []
  inbox : List (V × (V × Ballot B)) := []
  certs : List (V × (V × Ballot B)) := []

/-- What `v` has: first received, first counted. -/
def mine (v : V) (l : List (V × (V × Ballot B))) : Log V B := ((l.filter fun m => decide (m.1 = v)).map (·.2)).reverse
def State.got (S : State V B) (v : V) : Log V B := mine v S.inbox
def State.seen (S : State V B) (v : V) : Log V B := mine v S.inbox ++ mine v S.certs

def step (S : State V B) : Event V B → Except String (State V B)
  | .recv v i =>
    match S.log.reverse[i]? with
    | some y => .ok { S with inbox := (v, y) :: S.inbox }
    | none => .error "a vote was received before it was signed"
  | .cert v i =>
    match S.log.reverse[i]? with
    | some y => .ok { S with certs := (v, y) :: S.certs }
    | none => .error "a certificate holds a vote that was not signed"
  | .vote v x =>
    if N.correct v = false ∨ N.allow v S.log (S.got v) (S.seen v) x = true then .ok { S with log := (v, x) :: S.log }
    else .error "the node program refuses this vote"
  | .restart v => .ok { S with 
      inbox := S.inbox.filter fun m => decide (m.1 ≠ v)
      certs := S.inbox.filter (fun m => decide (m.1 = v)) ++ S.certs }

def replay (S : State V B) : List (Event V B) → Except String (State V B)
  | [] => .ok S
  | e :: es => match step N S e with
    | .ok S' => replay S' es
    | .error m => .error m

variable {N}

/-- The invariant of a replay. -/
def Good (N : Net V B) (S : State V B) : Prop :=
  N.Run S.log ∧ (∀ m ∈ S.inbox, m.2 ∈ S.log) ∧ ∀ m ∈ S.certs, m.2 ∈ S.log

omit [DecidableEq B] in
theorem mine_sub {L : Log V B} {l : List (V × (V × Ballot B))} (h : ∀ m ∈ l, m.2 ∈ L) (v : V) :
    ∀ y ∈ mine v l, y ∈ L := by
  intro y hy
  simp only [mine, List.mem_reverse, List.mem_map, List.mem_filter] at hy
  obtain ⟨m, ⟨hm, _⟩, rfl⟩ := hy
  exact h m hm

theorem step_good {S S' : State V B} {e : Event V B} (h : Good N S) (hs : step N S e = .ok S') : Good N S' := by
  obtain ⟨hr, hi, hk⟩ := h
  have add : ∀ {l : List (V × (V × Ballot B))} {v : V} {y : V × Ballot B} {i : Nat}, (∀ m ∈ l, m.2 ∈ S.log) → S.log.reverse[i]? = some y →
      ∀ m ∈ (v, y) :: l, m.2 ∈ S.log := by
    intro l v y i hl hy m hm
    rcases List.mem_cons.mp hm with rfl | hm
    · exact List.mem_reverse.mp (List.mem_of_getElem? hy)
    · exact hl m hm
  cases e with
  | recv v i =>
    simp only [step] at hs
    split at hs
    next y hy => cases hs; exact ⟨hr, add hi hy, hk⟩
    next => cases hs
  | cert v i =>
    simp only [step] at hs
    split at hs
    next y hy => cases hs; exact ⟨hr, hi, add hk hy⟩
    next => cases hs
  | vote v x =>
    simp only [step] at hs
    split at hs
    next ha =>
      cases hs
      refine ⟨?_, fun m hm => List.mem_cons_of_mem _ (hi m hm), fun m hm => List.mem_cons_of_mem _ (hk m hm)⟩
      cases hc : N.correct v with
      | false => exact .faulty v x hr hc
      | true =>
        refine .node v x (S.got v) (S.seen v) hr (mine_sub hi v) (fun y hy => ?_) (ha.resolve_left (by simp [hc]))
        rcases List.mem_append.mp hy with hy | hy
        · exact mine_sub hi v y hy
        · exact mine_sub hk v y hy
    next => cases hs
  | restart v =>
    simp only [step] at hs
    cases hs
    refine ⟨hr, fun m hm => hi m (List.mem_filter.mp hm).1, fun m hm => ?_⟩
    rcases List.mem_append.mp hm with hm | hm
    · exact hi m (List.mem_filter.mp hm).1
    · exact hk m hm

/-- **A trace the checker accepts is a run.** -/
theorem replay_sound {es : List (Event V B)} : ∀ {S S' : State V B}, Good N S → replay N S es = .ok S' → Good N S' := by
  induction es with
  | nil => intro S S' h hr; simp only [replay] at hr; cases hr; exact h
  | cons e es ih =>
    intro S S' h hr
    simp only [replay] at hr
    split at hr
    next S1 h1 => exact ih (step_good h h1) hr
    next => cases hr

/-! ## The network of a trace file: numbered validators and blocks, one stake table per leader window -/

structure File where
  voters : Nat
  /-- Validators that may do anything. -/
  faulty : List Nat
  /-- Stake tables, one per window of four slots. The last one stays in force. -/
  tables : List (List Nat)
  /-- Slot and parent of every block. Block 0 is the model's genesis. -/
  blocks : List (Nat × Nat)
  root : Nat := 0

def File.net (f : File) : Net Nat Nat where
  voters := List.range f.voters
  stake := fun s v => ((f.tables[min (s / 4) (f.tables.length - 1)]?).getD []).getD v 0
  correct := fun v => !f.faulty.contains v
  slot := fun b => (f.blocks.getD b (0, 0)).1
  parent := fun b => (f.blocks.getD b (0, 0)).2
  genesis := f.root
  first := fun s => s % 4 == 0 || s == 1

theorem file_tables (f : File) : Tables f.net := by
  intro s h
  simp only [File.net, Bool.or_eq_false_iff, beq_eq_false_iff_ne] at h ⊢
  have : (s + 1) / 4 = s / 4 := by omega
  rw [this]

def File.few (f : File) : Bool := !f.tables.isEmpty && f.tables.all fun t =>
  decide (5 * wt (fun v => t.getD v 0) (fun v => f.faulty.contains v) (List.range f.voters) <
    total (fun v => t.getD v 0) (List.range f.voters))

theorem file_few {f : File} (h : f.few = true) : FewFaulty f.net := by
  intro s
  simp only [File.few, Bool.and_eq_true, Bool.not_eq_true', List.all_eq_true, decide_eq_true_eq] at h
  have hl : 0 < f.tables.length := by
    cases ht : f.tables with
    | nil => rw [ht] at h; simp at h
    | cons => simp
  have hi : min (s / 4) (f.tables.length - 1) < f.tables.length := by omega
  have := h.2 _ (List.getElem_mem hi)
  simpa only [File.net, List.getElem?_eq_getElem hi, Option.getD_some, Bool.not_not] using this

/-- **What an accepted trace file means.** Less than 20% faulty stake and an accepted trace: any two
final blocks above the root are on one chain. -/
theorem file_safety {f : File} {es : List (Event Nat Nat)} {S : State Nat Nat} (few : f.few = true)
    (ok : replay f.net {} es = .ok S) {b b' : Nat}
    (h : (f.net.votes S.log).Finalized b) (h' : (f.net.votes S.log).Finalized b')
    (hg : f.net.slot f.net.genesis < f.net.slot b) (hle : f.net.slot b ≤ f.net.slot b') :
    Desc (f.net.votes S.log) b b' :=
  run_safety (file_tables f) (file_few few) (replay_sound ⟨.start, by simp, by simp⟩ ok).1 h h' hg hle

end CrustAfterglow.Votor
