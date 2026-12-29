-- Abstract policy model: no cryptographic algorithm or compiler theorem.
namespace Crust.PqShield

inductive Mode where
  | fixture | live

inductive Suite where
  | mlDsa44 | hybrid | unsupported

structure Scope where
  target : String
  network : String
  role : String
  subject : String
  epoch : Nat
  deriving DecidableEq

def accepts (mode : Mode) (suite : Suite) (enrolled expected : Scope)
    (pq classicalPresent classicalValid : Prop) : Prop :=
  mode = .fixture ∧ enrolled = expected ∧ pq ∧
    ((suite = .mlDsa44 ∧ ¬ classicalPresent ∧ ¬ classicalValid) ∨
     (suite = .hybrid ∧ classicalPresent ∧ classicalValid))

theorem requires_pq {m s e i p c v} (h : accepts m s e i p c v) : p :=
  h.2.2.1

theorem requires_scope {m s e i p c v} (h : accepts m s e i p c v) : e = i :=
  h.2.1

theorem hybrid_requires_both {m e i p c v}
    (h : accepts m .hybrid e i p c v) : p ∧ c ∧ v := by
  refine ⟨h.2.2.1, ?_⟩
  rcases h.2.2.2 with hbad | hgood
  · cases hbad.1
  · exact hgood.2

theorem live_rejected {s e i p c v} : ¬ accepts .live s e i p c v := by
  intro h
  cases h.1

theorem unsupported_rejected {m e i p c v} : ¬ accepts m .unsupported e i p c v := by
  intro h
  rcases h.2.2.2 with hp | hh
  · cases hp.1
  · cases hh.1

#print axioms requires_pq
#print axioms requires_scope
#print axioms hybrid_requires_both
#print axioms live_rejected
#print axioms unsupported_rejected

end Crust.PqShield
