import Std.Tactic

/- A fictional observation model, not a market oracle.
   Identity validation is an explicit assumption, not an implementation. -/
namespace FictionalObservation

structure Config where
  source : Nat
  limit : Nat

structure State where
  config : Config
  observation : Nat

def distance (a b : Nat) : Nat := (a - b) + (b - a)

/-- A mathematical relation for an already independently validated observation.
    No cryptographic or Solana account validation is modeled. -/
def Allowed (before after : State) : Prop :=
  after.config.source = before.config.source ∧
  after.config.limit = before.config.limit ∧
  distance before.observation after.observation ≤ before.config.limit

theorem configured_source_preserved (before after : State)
    (h : Allowed before after) :
    after.config.source = before.config.source := h.1

theorem configured_limit_preserved (before after : State)
    (h : Allowed before after) :
    after.config.limit = before.config.limit := h.2.1

theorem observation_adjustment_bounded (before after : State)
    (h : Allowed before after) :
    distance before.observation after.observation ≤ before.config.limit := h.2.2

theorem no_change_allowed (before : State) : Allowed before before := by
  simp [Allowed, distance]

/-- Source configuration remains constant along any finite accepted sequence. -/
inductive History : State → State → Prop where
  | empty (s : State) : History s s
  | extend {a b c : State} : History a b → Allowed b c → History a c

theorem history_config_preserved {a b : State} (h : History a b) :
    b.config.source = a.config.source ∧ b.config.limit = a.config.limit := by
  induction h with
  | empty => exact ⟨rfl, rfl⟩
  | extend _ step ih =>
    exact ⟨step.1.trans ih.1, step.2.1.trans ih.2⟩

#print axioms configured_source_preserved
#print axioms configured_limit_preserved
#print axioms observation_adjustment_bounded
#print axioms no_change_allowed
#print axioms history_config_preserved

end FictionalObservation
