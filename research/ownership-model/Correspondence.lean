import Std

namespace CrustOwnershipCorrespondence

structure State where
  live : Bool
  readers : Nat
  writer : Bool
  deriving DecidableEq, Repr

def Valid (s : State) : Prop :=
  (s.writer = true → s.readers = 0) ∧
  (s.live = false → s.readers = 0 ∧ s.writer = false)

inductive Op where
  | shared | exclusive | endShared | endExclusive | consume
  deriving DecidableEq, Repr

-- Declarative relation on one abstract resource. End operations model
-- the checker exiting the corresponding existing lexical loan.
inductive Step : State → Op → State → Prop where
  | shared (s : State) (hl : s.live = true) (hw : s.writer = false) :
      Step s .shared {s with readers := s.readers + 1}
  | exclusive (s : State) (hl : s.live = true) (hw : s.writer = false)
      (hr : s.readers = 0) : Step s .exclusive {s with writer := true}
  | endShared (s : State) (hr : s.readers > 0) :
      Step s .endShared {s with readers := s.readers - 1}
  | endExclusive (s : State) (hw : s.writer = true) :
      Step s .endExclusive {s with writer := false}
  | consume (s : State) (hl : s.live = true) (hr : s.readers = 0)
      (hw : s.writer = false) : Step s .consume {s with live := false}

def next (s : State) (op : Op) : Option State :=
  match op with
  | .shared => if s.live && !s.writer then some {s with readers := s.readers + 1} else none
  | .exclusive => if s.live && !s.writer && s.readers == 0 then some {s with writer := true} else none
  | .endShared => if s.readers > 0 then some {s with readers := s.readers - 1} else none
  | .endExclusive => if s.writer then some {s with writer := false} else none
  | .consume => if s.live && s.readers == 0 && !s.writer then some {s with live := false} else none

theorem accepted_step (s t : State) (op : Op) (h : next s op = some t) :
    Step s op t := by
  cases op <;> simp [next] at h
  · obtain ⟨⟨hl, hw⟩, rfl⟩ := h
    exact .shared _ hl hw
  · obtain ⟨⟨⟨hl, hw⟩, hr⟩, rfl⟩ := h
    exact .exclusive _ hl hw hr
  · obtain ⟨hr, rfl⟩ := h
    exact .endShared _ hr
  · obtain ⟨hw, rfl⟩ := h
    exact .endExclusive _ hw
  · obtain ⟨⟨⟨hl, hr⟩, hw⟩, rfl⟩ := h
    exact .consume _ hl hr hw


theorem step_complete (s t : State) (op : Op) (h : Step s op t) :
    next s op = some t := by
  cases h with
  | shared hl hw => simp [next, hl, hw]
  | exclusive hl hw hr => simp [next, hl, hw, hr]
  | endShared hr => simp [next, Nat.ne_of_gt hr]
  | endExclusive hw => simp [next, hw]
  | consume hl hr hw => simp [next, hl, hr, hw]

theorem step_preserves (s t : State) (op : Op) (hs : Valid s) (h : Step s op t) :
    Valid t := by
  cases h with
  | shared hl hw => simp [Valid, hl, hw]
  | exclusive hl _hw hr => simp [Valid, hl, hr]
  | endShared _hr =>
      obtain ⟨hw, hl⟩ := hs
      unfold Valid
      constructor
      · intro h; simp [hw h]
      · intro h; obtain ⟨hr', hw'⟩ := hl h; simp [hr', hw']
  | endExclusive _hw =>
      obtain ⟨_, hl⟩ := hs
      unfold Valid
      constructor
      · simp
      · intro h; exact ⟨(hl h).1, rfl⟩
  | consume _hl hr hw => simp [Valid, hr, hw]

def run (s : State) : List Op → Option State
  | [] => some s
  | op :: rest => (next s op).bind (fun t => run t rest)

inductive Trace : State → List Op → State → Prop where
  | nil (s : State) : Trace s [] s
  | cons {s m t : State} {op : Op} {rest : List Op} :
      Step s op m → Trace m rest t → Trace s (op :: rest) t

theorem run_refines (ops : List Op) (s t : State)
    (h : run s ops = some t) : Trace s ops t := by
  induction ops generalizing s with
  | nil =>
      simp [run] at h
      subst t
      exact Trace.nil s
  | cons op rest ih =>
      cases hn : next s op with
      | none => simp [run, hn] at h
      | some m =>
          have hr : run m rest = some t := by simpa [run, hn] using h
          exact Trace.cons (accepted_step s m op hn) (ih m hr)

theorem trace_preserves (s t : State) (ops : List Op)
    (h : Trace s ops t) (hs : Valid s) : Valid t := by
  induction h with
  | nil => exact hs
  | cons hstep _ ih => exact ih (step_preserves _ _ _ hs hstep)

theorem run_preserves (ops : List Op) (s t : State)
    (hs : Valid s) (h : run s ops = some t) : Valid t :=
  trace_preserves s t ops (run_refines ops s t h) hs

theorem trace_complete (s t : State) (ops : List Op)
    (h : Trace s ops t) : run s ops = some t := by
  induction h with
  | nil => rfl
  | cons hstep _ ih => simp [run, step_complete _ _ _ hstep, ih]

#print axioms step_complete
#print axioms step_preserves
#print axioms run_refines
#print axioms trace_preserves
#print axioms run_preserves
#print axioms trace_complete

#print axioms accepted_step
end CrustOwnershipCorrespondence
