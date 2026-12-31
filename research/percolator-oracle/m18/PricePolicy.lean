/- Model-only candidate. Identity and time are externally established inputs;
   this does not prove RPC truth, real-world price, or compiler correspondence. -/
namespace Crust.M18
structure Observation where
  sourceMatches : Bool
  feedMatches : Bool
  fullVerification : Bool
  price : Nat
  confidence : Nat
  published : Nat
  now : Nat

def Accept (o : Observation) : Prop :=
  o.sourceMatches = true ∧
  o.feedMatches = true ∧
  o.fullVerification = true ∧
  100 ≤ o.price ∧
  0 < o.published ∧ o.published ≤ o.now ∧
  o.now - o.published ≤ 30 ∧
  o.confidence * 10000 ≤ o.price * 50

theorem accepted_source (o : Observation) (h : Accept o) :
    o.sourceMatches = true := h.1

theorem accepted_feed (o : Observation) (h : Accept o) :
    o.feedMatches = true := h.2.1

theorem accepted_full_tag (o : Observation) (h : Accept o) :
    o.fullVerification = true := h.2.2.1

theorem accepted_fresh (o : Observation) (h : Accept o) :
    o.now - o.published ≤ 30 := h.2.2.2.2.2.2.1

theorem accepted_confidence (o : Observation) (h : Accept o) :
    o.confidence * 10000 ≤ o.price * 50 := h.2.2.2.2.2.2.2
end Crust.M18
