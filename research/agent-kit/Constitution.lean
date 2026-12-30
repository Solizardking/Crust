import Lean
/-! M0 abstract action model. Separate from the sBPF checker; no refinement claim. -/
namespace CrustAgent

structure State where
  owner : Nat
  agent : Nat
  limit : Nat
  spent : Nat
  nonce : Nat
  intent : Nat
  deriving DecidableEq

structure Proposal where
  signer : Nat
  tool : Nat
  nonce : Nat
  amount : Nat
  intent : Nat

abbrev maxU64 : Nat := 18446744073709551615

def Allowed (s : State) (p : Proposal) : Prop :=
  p.signer = s.agent ∧ (p.tool = 1 ∨ p.tool = 2) ∧ p.nonce = s.nonce ∧
  s.nonce < maxU64 ∧ 0 < p.amount ∧ p.amount ≤ s.limit - s.spent

instance (s : State) (p : Proposal) : Decidable (Allowed s p) := by
  unfold Allowed
  infer_instance

def step (s : State) (p : Proposal) : State :=
  if Allowed s p then { s with spent := s.spent + p.amount, nonce := s.nonce + 1, intent := p.intent }
  else s

theorem refused_unchanged (s : State) (p : Proposal) (h : ¬ Allowed s p) : step s p = s := by
  simp [step, h]

theorem admitted_budget (s : State) (p : Proposal) (h : s.spent ≤ s.limit) :
    (step s p).spent ≤ (step s p).limit := by
  unfold step
  split
  · rename_i allowed
    simp only [Allowed] at allowed
    simp
    omega
  · exact h

theorem identity_immutable (s : State) (p : Proposal) :
    (step s p).owner = s.owner ∧ (step s p).agent = s.agent ∧ (step s p).limit = s.limit := by
  unfold step
  split <;> simp

theorem admitted_nonce (s : State) (p : Proposal) (h : Allowed s p) :
    (step s p).nonce = s.nonce + 1 := by
  simp [step, h]

theorem replay_refused (s : State) (p : Proposal) (h : Allowed s p) : ¬ Allowed (step s p) p := by
  have hn : p.nonce = s.nonce := h.2.2.1
  intro ha
  have hs : p.nonce = (step s p).nonce := ha.2.2.1
  rw [admitted_nonce s p h] at hs
  omega

theorem all_steps_budget (ps : List Proposal) (s : State) (h : s.spent ≤ s.limit) :
    (ps.foldl step s).spent ≤ (ps.foldl step s).limit := by
  induction ps generalizing s with
  | nil => exact h
  | cons p ps ih => exact ih (step s p) (admitted_budget s p h)

end CrustAgent
