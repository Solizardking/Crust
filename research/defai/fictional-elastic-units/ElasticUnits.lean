import Std

-- Original fictional score bookkeeping; no blockchain or economic semantics.
structure Score where
  cap : Nat
  issued : Nat
  remaining : Nat
  retired : Nat

def Valid (s : Score) : Prop := s.issued ≤ s.cap ∧ s.remaining + s.retired = s.issued

def award (s : Score) (n : Nat) : Score :=
  ⟨s.cap, s.issued + n, s.remaining + n, s.retired⟩

def retire (s : Score) (n : Nat) : Score :=
  ⟨s.cap, s.issued, s.remaining - n, s.retired + n⟩

theorem award_valid (s : Score) (n : Nat) (h : Valid s) (hn : n ≤ s.cap - s.issued) : Valid (award s n) := by
  simp only [Valid, award] at *
  omega

theorem retire_valid (s : Score) (n : Nat) (h : Valid s) (hn : n ≤ s.remaining) : Valid (retire s n) := by
  simp only [Valid, retire] at *
  omega

theorem award_remaining (s : Score) (n : Nat) : (award s n).remaining = s.remaining + n := rfl

theorem retire_remaining (s : Score) (n : Nat) : (retire s n).remaining = s.remaining - n := rfl

theorem retire_issued (s : Score) (n : Nat) : (retire s n).issued = s.issued := rfl

#print axioms award_valid
#print axioms retire_valid
#print axioms award_remaining
#print axioms retire_remaining
#print axioms retire_issued
