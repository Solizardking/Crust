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

#print axioms accepted_step
end CrustOwnershipCorrespondence
