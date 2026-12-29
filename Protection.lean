namespace Crust.Interop

inductive Target where
  | bitcoinUtxo | solanaEdgeNet | ethereumEvm | zcashSapling
  deriving DecidableEq, Repr

inductive Mode where
  | fixture | live
  deriving DecidableEq, Repr

inductive Finality where
  | bitcoinDepth (confirmations : Nat)
  | solanaFinalized
  | ethereumFinalized
  | zcashDepth (confirmations : Nat)
  deriving DecidableEq, Repr

inductive PqSignature where
  | none | required
  deriving DecidableEq, Repr

inductive Encryption where
  | none | authenticated | pqAuthenticated
  deriving DecidableEq, Repr

inductive Boundary where
  | publicFixture | isolated
  deriving DecidableEq, Repr

structure Request where
  target : Target
  mode : Mode
  finality : Finality
  pqSignature : PqSignature
  encryption : Encryption
  boundary : Boundary
  deriving DecidableEq, Repr

-- A declaration of adapter availability, not a settlement or security receipt.
def selectable (r : Request) : Prop :=
  r.target = .solanaEdgeNet ∧
  r.mode = .fixture ∧
  r.finality = .solanaFinalized ∧
  r.pqSignature = .none ∧
  r.encryption = .none ∧
  r.boundary = .publicFixture

instance (r : Request) : Decidable (selectable r) := by
  unfold selectable
  infer_instance

theorem rejects_live (r : Request) (h : r.mode = .live) : ¬ selectable r := by
  intro selected
  have impossible : Mode.live = Mode.fixture := h.symm.trans selected.2.1
  cases impossible

theorem rejects_requested_pq (r : Request) (h : r.pqSignature ≠ .none) :
    ¬ selectable r := by
  intro selected
  exact h selected.2.2.2.1

theorem rejects_requested_encryption (r : Request) (h : r.encryption ≠ .none) :
    ¬ selectable r := by
  intro selected
  exact h selected.2.2.2.2.1

theorem rejects_isolated_boundary (r : Request) (h : r.boundary ≠ .publicFixture) :
    ¬ selectable r := by
  intro selected
  exact h selected.2.2.2.2.2

theorem rejects_other_finality (r : Request) (h : r.finality ≠ .solanaFinalized) :
    ¬ selectable r := by
  intro selected
  exact h selected.2.2.1

theorem rejects_other_target (r : Request) (h : r.target ≠ .solanaEdgeNet) :
    ¬ selectable r := by
  intro selected
  exact h selected.1

#print axioms rejects_live
#print axioms rejects_requested_pq
#print axioms rejects_requested_encryption
#print axioms rejects_isolated_boundary
#print axioms rejects_other_finality
#print axioms rejects_other_target

end Crust.Interop
