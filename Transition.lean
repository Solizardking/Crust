namespace Crust.P1
def step (seen : List Nat) (receipt : Nat) (eligible : Bool) : List Nat × Bool :=
  if eligible = true ∧ receipt ∉ seen then (receipt :: seen, true)
  else (seen, false)

theorem consume_once (seen : List Nat) (r : Nat) (h : r ∉ seen) :
    step seen r true = (r :: seen, true) ∧
    step (r :: seen) r true = (r :: seen, false) := by
  simp [step, h]

theorem ineligible_does_not_change_state (seen : List Nat) (r : Nat) :
    step seen r false = (seen, false) := by
  simp [step]

#print axioms consume_once
#print axioms ineligible_does_not_change_state
end Crust.P1
