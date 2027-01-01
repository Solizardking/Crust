/-! Crust402 settlement gate: one invoice, one transfer, and a service that hands over only what was seen to be paid.

A model about numbers. Nobody signs or sends here: the payer does that outside, and there is no event for it. What the network says comes in as
`Evidence`, and the model believes it. Whether it is true is for whoever reads the network. -/
namespace Crust402.Settlement

structure Rules where
  network : Nat
  service : Nat
  asset : Nat
  most : Nat                -- for one invoice
  deriving Repr, DecidableEq

/-- `transfer` is the ID that the one right transaction will have. It is a hash of the unsigned message, so it is known before anybody signs. -/
structure Invoice where
  id : Nat
  network : Nat
  payer : Nat
  service : Nat
  asset : Nat
  amount : Nat
  resource : Nat
  transfer : Nat
  lastHeight : Nat          -- after this height the network takes the transaction no more
  deriving Repr, DecidableEq

inductive Stage where
  | waiting | settled | delivered | released
  deriving Repr, DecidableEq

structure Evidence where
  network : Nat
  transfer : Nat
  payer : Nat
  service : Nat
  asset : Nat
  amount : Nat
  final : Bool
  failed : Bool
  deriving Repr, DecidableEq

inductive Event where
  | reserve (i : Invoice)
  | look (e : Evidence)
  /-- Somebody looked at a finalized `height` of `network`, and the transfer was not there. -/
  | absent (network id height : Nat)
  | deliver (id : Nat)
  deriving Repr

structure State where
  left : Nat                                     -- what the permission still allows
  rows : List (Invoice × Stage) := []
  seen : List Evidence := []                     -- only for the theorems: every evidence that was accepted
  deriving Repr

def Fits (e : Evidence) (i : Invoice) : Prop :=
  e.network = i.network ∧ e.transfer = i.transfer ∧ e.payer = i.payer ∧ e.service = i.service ∧ e.asset = i.asset ∧ e.amount = i.amount ∧ e.final = true ∧ e.failed = false

instance (e : Evidence) (i : Invoice) : Decidable (Fits e i) := by unfold Fits; infer_instance

def put (id : Nat) (s : Stage) (rows : List (Invoice × Stage)) : List (Invoice × Stage) :=
  rows.map fun r => if r.1.id = id then (r.1, s) else r

/-- Zero, or the first reason against a new invoice. -/
def against (r : Rules) (s : State) (i : Invoice) : Nat :=
  if i.network ≠ r.network then 1
  else if i.service ≠ r.service then 2
  else if i.asset ≠ r.asset then 3
  else if i.amount = 0 then 4
  else if r.most < i.amount then 5
  else if s.rows.any (fun x => x.1.id = i.id) then 6
  else if s.rows.any (fun x => x.1.transfer = i.transfer) then 7
  else if s.left < i.amount then 8
  else 0

def step (r : Rules) (s : State) : Event → State × Nat
  | .reserve i => match against r s i with
    | 0 => ({ s with left := s.left - i.amount, rows := (i, .waiting) :: s.rows }, 0)
    | n => (s, n)
  | .look e => match s.rows.find? (fun x => x.1.transfer = e.transfer) with
    | some (i, .waiting) => if Fits e i then ({ s with rows := put i.id .settled s.rows, seen := e :: s.seen }, 0) else (s, 9)
    | some _ => (s, 10)
    | none => (s, 11)
  | .absent network id height => match s.rows.find? (fun x => x.1.id = id) with
    | some (i, .waiting) =>
      if network ≠ i.network then (s, 12)
      else if height ≤ i.lastHeight then (s, 13)
      else ({ s with left := s.left + i.amount, rows := put i.id .released s.rows }, 0)
    | some _ => (s, 10)
    | none => (s, 11)
  | .deliver id => match s.rows.find? (fun x => x.1.id = id) with
    | some (i, .settled) => ({ s with rows := put i.id .delivered s.rows }, 0)
    | some (_, .delivered) => (s, 14)
    | some _ => (s, 15)
    | none => (s, 11)

def run (r : Rules) (s : State) : List Event → State
  | [] => s
  | e :: rest => run r (step r s e).1 rest

/-- What an invoice takes from the permission in this stage. -/
def weight (x : Invoice × Stage) : Nat := if x.2 = .released then 0 else x.1.amount
def held (rows : List (Invoice × Stage)) : Nat := (rows.map weight).sum
def Paid (s : Stage) : Prop := s = .settled ∨ s = .delivered

structure Good (start : Nat) (s : State) : Prop where
  budget : s.left + held s.rows = start
  ids : (s.rows.map (·.1.id)).Nodup
  transfers : (s.rows.map (·.1.transfer)).Nodup
  paid : ∀ x ∈ s.rows, Paid x.2 → ∃ e ∈ s.seen, Fits e x.1

theorem put_first (f : Invoice → Nat) (id : Nat) (t : Stage) (rows : List (Invoice × Stage)) :
    (put id t rows).map (fun x => f x.1) = rows.map (fun x => f x.1) := by
  induction rows with
  | nil => rfl
  | cons x rest ih =>
    simp only [put, List.map_cons, List.map_map] at ih ⊢
    rw [show (List.map _ rest) = _ from ih]
    by_cases h : x.1.id = id <;> simp [h]

theorem put_absent (id : Nat) (t : Stage) (rows : List (Invoice × Stage)) (h : id ∉ rows.map (·.1.id)) : put id t rows = rows := by
  induction rows with
  | nil => rfl
  | cons x rest ih =>
    simp only [List.map_cons, List.mem_cons, not_or] at h
    have : ¬ x.1.id = id := fun e => h.1 e.symm
    simp only [put, List.map_cons, this, ite_false] at ih ⊢
    rw [ih h.2]

theorem held_put (i : Invoice) (s t : Stage) (rows : List (Invoice × Stage)) (one : (rows.map (·.1.id)).Nodup) (h : (i, s) ∈ rows) :
    held (put i.id t rows) + weight (i, s) = held rows + weight (i, t) := by
  induction rows with
  | nil => cases h
  | cons x rest ih =>
    simp only [List.map_cons, List.nodup_cons] at one
    rcases List.mem_cons.1 h with same | deeper
    · subst same
      have : put i.id t ((i, s) :: rest) = (i, t) :: rest := by
        have r := put_absent i.id t rest one.1
        simp only [put, List.map_cons, ite_true] at r ⊢
        rw [r]
      rw [this]; simp only [held, List.map_cons, List.sum_cons]; omega
    · have other : ¬ x.1.id = i.id := fun e => one.1 (e ▸ List.mem_map.2 ⟨(i, s), deeper, rfl⟩)
      have := ih one.2 deeper
      have shape : put i.id t (x :: rest) = x :: put i.id t rest := by simp [put, other]
      rw [shape]; simp only [held, List.map_cons, List.sum_cons] at this ⊢; omega

theorem found {p : Invoice × Stage → Bool} {rows : List (Invoice × Stage)} {x : Invoice × Stage} (h : rows.find? p = some x) : x ∈ rows ∧ p x = true :=
  ⟨List.mem_of_find?_eq_some h, List.find?_some h⟩

/-- Two rows with the same number are the same row. -/
theorem only_one {α : Type} (f : α → Nat) {rows : List α} (one : (rows.map f).Nodup) {x y : α} (hx : x ∈ rows) (hy : y ∈ rows) (same : f x = f y) : x = y := by
  induction rows with
  | nil => cases hx
  | cons z rest ih =>
    simp only [List.map_cons, List.nodup_cons] at one
    rcases List.mem_cons.1 hx with a | a <;> rcases List.mem_cons.1 hy with b | b
    · rw [a, b]
    · exact absurd (List.mem_map.2 ⟨y, b, by rw [← same, a]⟩) one.1
    · exact absurd (List.mem_map.2 ⟨x, a, by rw [same, b]⟩) one.1
    · exact ih one.2 a b

/-- Moving one row to another stage keeps everything in order, if the money fits and a paid stage has its evidence. -/
theorem good_put {start : Nat} {s : State} (g : Good start s) {i : Invoice} {old new : Stage} (here : (i, old) ∈ s.rows) (left : Nat) (seen : List Evidence)
    (more : ∀ e ∈ s.seen, e ∈ seen) (money : left + weight (i, new) = s.left + weight (i, old)) (why : Paid new → ∃ e ∈ seen, Fits e i) :
    Good start { left, rows := put i.id new s.rows, seen } where
  budget := by have := held_put i old new s.rows g.ids here; have := g.budget; simp only; omega
  ids := by simpa only [put_first Invoice.id] using g.ids
  transfers := by simpa only [put_first Invoice.transfer] using g.transfers
  paid := by
    intro x hx p
    simp only [put, List.mem_map] at hx
    obtain ⟨y, hy, rfl⟩ := hx
    by_cases same : y.1.id = i.id
    · have : y = (i, old) := only_one (fun z : Invoice × Stage => z.1.id) g.ids hy here same
      subst this
      simp only [ite_true] at p ⊢
      exact why p
    · simp only [same, ite_false] at p ⊢
      obtain ⟨e, he, f⟩ := g.paid y hy p
      exact ⟨e, more e he, f⟩

theorem against_zero {r : Rules} {s : State} {i : Invoice} (h : against r s i = 0) :
    i.network = r.network ∧ i.service = r.service ∧ i.asset = r.asset ∧ 0 < i.amount ∧ i.amount ≤ r.most ∧
      i.id ∉ s.rows.map (·.1.id) ∧ i.transfer ∉ s.rows.map (·.1.transfer) ∧ i.amount ≤ s.left := by
  unfold against at h
  by_cases a : i.network = r.network <;> simp only [a, ne_eq, not_true_eq_false, not_false_eq_true, ite_true, ite_false] at h <;> try omega
  by_cases b : i.service = r.service <;> simp only [b, not_true_eq_false, not_false_eq_true, ite_true, ite_false] at h <;> try omega
  by_cases c : i.asset = r.asset <;> simp only [c, not_true_eq_false, not_false_eq_true, ite_true, ite_false] at h <;> try omega
  by_cases d : i.amount = 0 <;> simp only [d, ite_true, ite_false] at h <;> try omega
  by_cases e : r.most < i.amount <;> simp only [e, ite_true, ite_false] at h <;> try omega
  have f : ¬ s.rows.any (fun x => x.1.id = i.id) = true := by intro f; simp [f] at h
  have k : ¬ s.rows.any (fun x => x.1.transfer = i.transfer) = true := by intro k; simp [f, k] at h
  have l : ¬ s.left < i.amount := by intro l; simp [f, k, l] at h
  refine ⟨a, b, c, by omega, by omega, ?_, ?_, by omega⟩
  · intro m; obtain ⟨x, hx, hi⟩ := List.mem_map.1 m; exact f (List.any_eq_true.2 ⟨x, hx, by simpa using hi⟩)
  · intro m; obtain ⟨x, hx, hi⟩ := List.mem_map.1 m; exact k (List.any_eq_true.2 ⟨x, hx, by simpa using hi⟩)

theorem good_step (r : Rules) (start : Nat) (s : State) (e : Event) (g : Good start s) : Good start (step r s e).1 := by
  cases e with
  | reserve i =>
    simp only [step]
    split
    · rename_i h
      obtain ⟨_, _, _, _, _, newId, newTransfer, money⟩ := against_zero h
      refine ⟨?_, ?_, ?_, ?_⟩
      · have := g.budget
        have w : weight (i, Stage.waiting) = i.amount := by simp [weight]
        simp only [held, List.map_cons, List.sum_cons, w] at this ⊢; omega
      · simpa only [List.map_cons, List.nodup_cons] using ⟨newId, g.ids⟩
      · simpa only [List.map_cons, List.nodup_cons] using ⟨newTransfer, g.transfers⟩
      · intro x hx p
        rcases List.mem_cons.1 hx with a | a
        · subst a; rcases p with p | p <;> cases p
        · exact g.paid x a p
    · exact g
  | look e =>
    simp only [step]
    split
    · rename_i i h
      by_cases f : Fits e i
      · simp only [f, ite_true]
        exact good_put g (found h).1 _ _ (fun _ m => List.mem_cons_of_mem _ m) (by simp [weight]) (fun _ => ⟨e, List.mem_cons_self, f⟩)
      · simpa only [f, ite_false] using g
    · exact g
    · exact g
  | absent network id height =>
    simp only [step]
    split
    · rename_i i h
      by_cases a : network = i.network
      · by_cases b : height ≤ i.lastHeight
        · simpa only [a, b, ne_eq, not_true_eq_false, ite_true, ite_false] using g
        · simp only [a, b, ne_eq, not_true_eq_false, ite_false]
          exact good_put g (found h).1 _ _ (fun _ m => m) (by simp [weight]) (fun p => by rcases p with p | p <;> cases p)
      · simpa only [a, ne_eq, not_false_eq_true, ite_true] using g
    · exact g
    · exact g
  | deliver id =>
    simp only [step]
    split
    · rename_i i h
      exact good_put g (found h).1 _ _ (fun _ m => m) (by simp [weight]) (fun _ => g.paid _ (found h).1 (Or.inl rfl))
    · exact g
    · exact g
    · exact g

/-- Everything below holds after every run, whatever happens in whatever order. -/
theorem always (r : Rules) (start : Nat) (events : List Event) : Good start (run r { left := start } events) := by
  have all : ∀ (events : List Event) (s : State), Good start s → Good start (run r s events) := by
    intro events
    induction events with
    | nil => intro s g; exact g
    | cons e rest ih => intro s g; exact ih _ (good_step r start s e g)
  exact all events _ ⟨by simp [held], by simp, by simp, by simp⟩

/-- All that waits, is paid or is handed over fits in the permission. -/
theorem never_over_the_permission (r : Rules) (start : Nat) (events : List Event) : held (run r { left := start } events).rows ≤ start := by
  have := (always r start events).budget; omega

/-- One transfer belongs to one invoice at most. It can never pay for two. -/
theorem one_transfer_one_invoice (r : Rules) (start : Nat) (events : List Event) {x y : Invoice × Stage}
    (hx : x ∈ (run r { left := start } events).rows) (hy : y ∈ (run r { left := start } events).rows) (same : x.1.transfer = y.1.transfer) : x = y :=
  only_one (fun z : Invoice × Stage => z.1.transfer) (always r start events).transfers hx hy same

/-- What was handed over has a finalized transfer on the right network, from the right payer, to the right service, of the right asset and the exact amount. -/
theorem delivered_was_seen (r : Rules) (start : Nat) (events : List Event) {i : Invoice} (h : (i, Stage.delivered) ∈ (run r { left := start } events).rows) :
    ∃ e ∈ (run r { left := start } events).seen, e.network = i.network ∧ e.transfer = i.transfer ∧ e.payer = i.payer ∧ e.service = i.service ∧
      e.asset = i.asset ∧ e.amount = i.amount ∧ e.final = true ∧ e.failed = false :=
  (always r start events).paid _ h (Or.inr rfl)

theorem refusal_changes_nothing (r : Rules) (s : State) (e : Event) (h : (step r s e).2 ≠ 0) : (step r s e).1 = s := by
  cases e <;> simp only [step] at h ⊢ <;> split at h <;> simp_all
  all_goals (repeat' split) <;> simp_all

/-- While its transaction can still arrive, an invoice keeps its money reserved. -/
theorem not_released_early (r : Rules) (s : State) (network id height : Nat) (i : Invoice) (h : s.rows.find? (fun x => x.1.id = id) = some (i, .waiting))
    (early : height ≤ i.lastHeight) : (step r s (.absent network id height)).1 = s := by
  simp only [step, h]
  by_cases a : network = i.network <;> simp [a, early]

-- One small story, so that the theorems are not about nothing.
def rules : Rules := ⟨1, 7, 9, 600⟩
def bill : Invoice := ⟨1, 1, 5, 7, 9, 250, 42, 111, 1000⟩
def right : Evidence := ⟨1, 111, 5, 7, 9, 250, true, false⟩
theorem the_story :
    (run rules { left := 1000 } [.reserve bill, .deliver 1, .look { right with final := false }, .look { right with amount := 251 }, .look right, .deliver 1, .deliver 1]).rows = [(bill, .delivered)] ∧
    (run rules { left := 1000 } [.reserve bill, .absent 1 1 1000, .absent 1 1 1001, .look right, .deliver 1]).left = 1000 := by decide

#print axioms always
#print axioms never_over_the_permission
#print axioms one_transfer_one_invoice
#print axioms delivered_was_seen
#print axioms refusal_changes_nothing
#print axioms not_released_early
#print axioms the_story

end Crust402.Settlement
