import PricePolicy

namespace Crust.M18

def accepts (o : Observation) : Bool :=
  o.sourceMatches && o.feedMatches && o.fullVerification &&
  decide (100 ≤ o.price) && decide (0 < o.published) &&
  decide (o.published ≤ o.now) && decide (o.now - o.published ≤ 30) &&
  decide (o.confidence * 10000 ≤ o.price * 50)

-- Exact correspondence of this Lean Boolean evaluator to the Lean model.
-- Not a theorem about Python, the Pyth receiver, or the Percolator ELF.
theorem accepts_iff (o : Observation) : accepts o = true ↔ Accept o := by
  simp [accepts, Accept, Bool.and_eq_true, and_assoc]

def capture : Observation :=
  ⟨true, true, true, 5949309285, 3278451, 1798595621, 1798595645⟩

theorem capture_model_accepts : Accept capture := by
  apply (accepts_iff capture).mp
  decide

end Crust.M18
