"""Bitcoin execution model: a UTXO spend transition with a script
predicate and exact value conservation (inputs = outputs + fee).

Abstracts away: the Script stack itself (the predicate result is an
input), signatures, locktime, and mempool/confirmation policy.
"""

NAME = "bitcoin"
DISPLAY = "Bitcoin"
NAMESPACE = "Crust.Bitcoin"
ABSTRACTS = ("the Script stack is abstracted to a boolean predicate "
             "result; signatures, locktime and confirmation policy "
             "are not modeled")

MODEL_LEAN = r"""namespace Crust.Bitcoin

/-- A UTXO reduced to an id and a value in satoshis. The locking script
    itself is abstracted to the `scriptOk` predicate result. -/
structure Utxo where
  id : Nat
  value : Nat
deriving DecidableEq, Repr

def present (utxos : List Utxo) (id : Nat) : Bool :=
  utxos.any (fun u => u.id == id)

def valueOf (utxos : List Utxo) (id : Nat) : Nat :=
  match utxos.find? (fun u => u.id == id) with
  | some u => u.value
  | none => 0

def removeId (utxos : List Utxo) (id : Nat) : List Utxo :=
  utxos.filter (fun u => !(u.id == id))

/-- One spend transition: consume `inputs`, create `outputs`, pay `fee`.
    Fails unless every input is present, the script predicate passed,
    and input value exactly covers outputs plus fee (no creation). -/
def spend (utxos : List Utxo) (inputs : List Nat) (outputs : List Utxo)
    (fee : Nat) (scriptOk : Bool) : Option (List Utxo) :=
  if scriptOk = true then
    if inputs.all (present utxos) then
      if (inputs.map (valueOf utxos)).sum = (outputs.map Utxo.value).sum + fee then
        some (inputs.foldl removeId utxos ++ outputs)
      else none
    else none
  else none

theorem spend_none_of_script_false (utxos : List Utxo) (inputs : List Nat)
    (outputs : List Utxo) (fee : Nat) (h : scriptOk = false) :
    spend utxos inputs outputs fee scriptOk = none := by
  simp [spend, h]

theorem spend_none_of_missing_input (utxos : List Utxo) (inputs : List Nat)
    (outputs : List Utxo) (fee : Nat) (scriptOk : Bool)
    (h : inputs.all (present utxos) = false) :
    spend utxos inputs outputs fee scriptOk = none := by
  simp [spend, h]

end Crust.Bitcoin
"""

SIMP_DEFS = ["spend", "present", "valueOf", "removeId"]


def spend(utxos, inputs, outputs, fee, script_ok):
    """Python mirror of the Lean `spend`. utxos/outputs: lists of
    (id, value); inputs: list of ids. Returns the new UTXO list or
    None."""
    utxos = [tuple(u) for u in utxos]
    outputs = [tuple(o) for o in outputs]
    if script_ok is not True:
        return None
    by_id = {}
    for uid, value in utxos:
        by_id.setdefault(uid, value)
    if any(i not in by_id for i in inputs):
        return None
    if sum(by_id[i] for i in inputs) != sum(v for _, v in outputs) + fee:
        return None
    remaining = list(utxos)
    for i in inputs:
        remaining = [u for u in remaining if u[0] != i]
    return remaining + outputs
