namespace Crust

structure Policy where
  lamports : Nat
  deriving DecidableEq, Repr

inductive Network where | edgeNet | other
  deriving DecidableEq, Repr

structure Receipt where
  network : Network
  requestId : Nat
  recipient : Nat
  lamports : Nat
  finalized : Bool
  deriving DecidableEq, Repr

def permits (p : Policy) (requestId recipient : Nat) (receipt : Receipt) : Prop :=
  receipt.network = .edgeNet ∧ receipt.finalized = true ∧
  receipt.requestId = requestId ∧ receipt.recipient = recipient ∧
  receipt.lamports = p.lamports

instance (p : Policy) (q payee : Nat) (r : Receipt) :
    Decidable (permits p q payee r) := by
  unfold permits
  infer_instance

theorem accepted_receipt_cannot_unlock_another
    (p : Policy) (r : Receipt) (a b payeeA payeeB : Nat)
    (accepted : permits p a payeeA r) (different : a ≠ b) :
    ¬ permits p b payeeB r := by
  intro second
  exact different (accepted.2.2.1.symm.trans second.2.2.1)

#print axioms accepted_receipt_cannot_unlock_another

end Crust
