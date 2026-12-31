/-! A hand-written model of `examples/programs/agent_budget.crust`. Its theorems are about this model only. -/

namespace AgentBudget

structure Budget where
  owner : Nat
  agent : Nat
  limit : Nat
  spent : Nat

inductive Call where
  | spend (signer amount : Nat)
  | setLimit (signer limit : Nat)

/-- What each call requires. -/
def Allowed (b : Budget) : Call → Prop
  | .spend signer amount => signer = b.agent ∧ 0 < amount ∧ amount ≤ b.limit - b.spent
  | .setLimit signer limit => signer = b.owner ∧ b.spent ≤ limit

instance (b : Budget) (c : Call) : Decidable (Allowed b c) := by
  cases c <;> unfold Allowed <;> infer_instance

/-- A call that is not allowed changes nothing. -/
def step (b : Budget) (c : Call) : Budget :=
  if Allowed b c then
    match c with
    | .spend _ amount => { b with spent := b.spent + amount }
    | .setLimit _ limit => { b with limit }
  else b

end AgentBudget

open AgentBudget

theorem a_refused_call_changes_nothing (b : Budget) (c : Call) (h : ¬ Allowed b c) : step b c = b := by
  simp [step, h]

/-- However many calls are made, and whoever makes them. -/
theorem spent_never_passes_the_limit (calls : List Call) (b : Budget) (h : b.spent ≤ b.limit) :
    (calls.foldl step b).spent ≤ (calls.foldl step b).limit := by
  induction calls generalizing b with
  | nil => exact h
  | cons c cs ih =>
    apply ih
    unfold step
    split
    · rename_i ok
      cases c <;> simp only [Allowed] at ok ⊢ <;> omega
    · exact h

/-- One false claim, refuted: spending can reach the limit, so it does not always stay below it. -/
theorem below_the_limit_is_false :
    ¬ ∀ (calls : List Call) (b : Budget), b.spent ≤ b.limit →
      (calls.foldl step b).spent < (calls.foldl step b).limit := by
  intro h
  exact absurd (h [] ⟨0, 0, 1, 1⟩ (by decide)) (by decide)

#print axioms a_refused_call_changes_nothing
#print axioms spent_never_passes_the_limit
#print axioms below_the_limit_is_false
