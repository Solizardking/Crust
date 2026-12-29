"""Zcash execution model: a shielded-pool spend transition with
note consumption, nullifier recording and exact value conservation.

Abstracts away: note plaintext, the commitment tree, zk-SNARK proofs
and binding signatures. What is modeled is pool conservation and
nullifier (double-spend) discipline.
"""

NAME = "zcash"
DISPLAY = "Zcash"
NAMESPACE = "Crust.Zcash"
ABSTRACTS = ("note plaintext, the commitment tree, zk proofs and "
             "binding signatures are abstracted away; the model "
             "tracks note values and the nullifier set")

MODEL_LEAN = r"""namespace Crust.Zcash

/-- A shielded note reduced to an id (its commitment index in this
    model) and a value in zatoshis. Note plaintext, commitment tree and
    zk proofs are abstracted away; conservation and nullifier
    discipline are what the model checks. -/
structure Note where
  id : Nat
  value : Nat
deriving DecidableEq, Repr

def present (notes : List Note) (id : Nat) : Bool :=
  notes.any (fun n => n.id == id)

def valueOf (notes : List Note) (id : Nat) : Nat :=
  match notes.find? (fun n => n.id == id) with
  | some n => n.value
  | none => 0

def removeId (notes : List Note) (id : Nat) : List Note :=
  notes.filter (fun n => !(n.id == id))

/-- One shielded spend: consume `inputs`, reveal their ids as
    nullifiers, create `outputs`. Fails unless every input is present
    and unspent, and input value exactly equals output value
    (pool conservation). Returns the new note list and nullifier set. -/
def spend (notes : List Note) (nullified : List Nat) (inputs : List Nat)
    (outputs : List Note) : Option (List Note × List Nat) :=
  if inputs.all (fun id => present notes id && !(nullified.contains id)) then
    if (inputs.map (valueOf notes)).sum = (outputs.map Note.value).sum then
      some (inputs.foldl removeId notes ++ outputs, nullified ++ inputs)
    else none
  else none

theorem spend_none_of_already_nullified (notes : List Note)
    (nullified : List Nat) (inputs : List Nat) (outputs : List Note)
    (h : inputs.all (fun id => present notes id && !(nullified.contains id)) = false) :
    spend notes nullified inputs outputs = none := by
  unfold spend
  split
  · next hc => rw [h] at hc; simp at hc
  · rfl

end Crust.Zcash
"""

SIMP_DEFS = ["spend", "present", "valueOf", "removeId"]


def spend(notes, nullified, inputs, outputs):
    """Python mirror of the Lean `spend`. notes/outputs: lists of
    (id, value); nullified/inputs: lists of ids. Returns
    (new_notes, new_nullified) or None."""
    notes = [tuple(n) for n in notes]
    outputs = [tuple(o) for o in outputs]
    by_id = {}
    for nid, value in notes:
        by_id.setdefault(nid, value)
    if any(i not in by_id or i in nullified for i in inputs):
        return None
    if sum(by_id[i] for i in inputs) != sum(v for _, v in outputs):
        return None
    remaining = list(notes)
    for i in inputs:
        remaining = [n for n in remaining if n[0] != i]
    return remaining + outputs, list(nullified) + list(inputs)
