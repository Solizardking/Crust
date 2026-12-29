"""Ethereum execution model: an account/storage transition for one
message call (value transfer plus one storage-slot write).

Abstracts away: gas, code execution, the storage trie (one slot is
modeled), nonces, logs and revert data. What is modeled is balance
debit/credit discipline and the destination slot write.
"""

NAME = "ethereum"
DISPLAY = "Ethereum"
NAMESPACE = "Crust.Ethereum"
ABSTRACTS = ("gas, bytecode execution, nonces and the storage trie "
             "are abstracted away; the model tracks balances and one "
             "storage slot per account")

MODEL_LEAN = r"""namespace Crust.Ethereum

/-- An Ethereum account reduced to a balance and a single storage slot.
    Code, nonce and the full storage trie are abstracted away. -/
structure Account where
  balance : Nat
  storage : Nat
deriving DecidableEq, Repr

/-- A message call: transfer `value` from account `srcIx` to account
    `dstIx` and write `slotValue` into the destination's storage slot. -/
structure Call where
  srcIx : Nat
  dstIx : Nat
  value : Nat
  slotValue : Nat
deriving DecidableEq, Repr

def getAcct (accts : List Account) (i : Nat) : Account := accts.getD i ⟨0, 0⟩

def setAcct (accts : List Account) (i : Nat) (a : Account) : List Account :=
  accts.set i a

/-- One call transition. Fails unless the source balance covers the
    value (gas is abstracted away; see the model doc). -/
def step (accts : List Account) (c : Call) : Option (List Account) :=
  let src := getAcct accts c.srcIx
  if c.value ≤ src.balance then
    let debited := setAcct accts c.srcIx { src with balance := src.balance - c.value }
    let dst := getAcct debited c.dstIx
    some (setAcct debited c.dstIx { dst with balance := dst.balance + c.value, storage := c.slotValue })
  else none

def total (accts : List Account) : Nat := (accts.map Account.balance).sum

theorem step_none_of_insufficient (accts : List Account) (c : Call)
    (h : c.value > (getAcct accts c.srcIx).balance) : step accts c = none := by
  simp [step, Nat.not_le.mpr h]

end Crust.Ethereum
"""

SIMP_DEFS = ["step", "getAcct", "setAcct", "total"]


def step(accts, call):
    """Python mirror of the Lean `step`. accts: list of (balance,
    storage); call: dict with src, dst, value, slot_value. Returns
    the new account list or None."""
    accts = [tuple(a) for a in accts]
    src_balance, src_storage = accts[call["src"]] if call["src"] < len(accts) else (0, 0)
    if call["value"] > src_balance:
        return None
    debited = list(accts)
    debited[call["src"]] = (src_balance - call["value"], src_storage)
    dst_balance, _ = debited[call["dst"]] if call["dst"] < len(debited) else (0, 0)
    debited[call["dst"]] = (dst_balance + call["value"], call["slot_value"])
    return debited


def total(accts):
    return sum(a[0] for a in accts)
