"""Solana execution model: accounts, one transfer instruction,
signer/owner/balance guards.

Abstracts away: account data, rent, executable flags, compute budget,
cross-program invocation, and the runtime's full account-locking
rules. What is modeled is the debit/credit discipline of a single
program-owned transfer.
"""

NAME = "solana"
DISPLAY = "Solana"
NAMESPACE = "Crust.Solana"
ABSTRACTS = ("account data, rent, executable flags, compute budget, "
             "CPI and account locking are abstracted away; the model "
             "tracks lamports and owner program ids only")

MODEL_LEAN = r"""namespace Crust.Solana

/-- A Solana account reduced to what this model tracks: lamports and the
    owner program id. Rent, data and executable flags are abstracted away. -/
structure Account where
  lamports : Nat
  owner : Nat
deriving DecidableEq, Repr

/-- The example program id in this model. -/
def PROGRAM : Nat := 7

/-- A transfer instruction: move `amount` lamports from account `srcIx`
    to account `dstIx`; `signer` records that the source account signed. -/
structure Transfer where
  srcIx : Nat
  dstIx : Nat
  amount : Nat
  signer : Bool
deriving DecidableEq, Repr

def getAcct (accts : List Account) (i : Nat) : Account := accts.getD i ⟨0, 0⟩

def setAcct (accts : List Account) (i : Nat) (a : Account) : List Account :=
  accts.set i a

/-- One instruction transition. Fails (none) unless the source signed,
    the source is owned by PROGRAM, and the source balance covers the
    amount. A self-transfer debits then credits the same account. -/
def step (accts : List Account) (ix : Transfer) : Option (List Account) :=
  let src := getAcct accts ix.srcIx
  if ix.signer = true then
    if src.owner = PROGRAM then
      if ix.amount ≤ src.lamports then
        let debited := setAcct accts ix.srcIx { src with lamports := src.lamports - ix.amount }
        let dst := getAcct debited ix.dstIx
        some (setAcct debited ix.dstIx { dst with lamports := dst.lamports + ix.amount })
      else none
    else none
  else none

/-- Total lamports across all accounts. -/
def total (accts : List Account) : Nat := (accts.map Account.lamports).sum

theorem step_none_of_unsigned (accts : List Account) (ix : Transfer)
    (h : ix.signer = false) : step accts ix = none := by
  simp [step, h]

theorem step_none_of_unowned (accts : List Account) (ix : Transfer)
    (h : (getAcct accts ix.srcIx).owner ≠ PROGRAM) : step accts ix = none := by
  simp [step, h]

theorem step_none_of_insufficient (accts : List Account) (ix : Transfer)
    (h : ix.amount > (getAcct accts ix.srcIx).lamports) : step accts ix = none := by
  simp [step, Nat.not_le.mpr h]

end Crust.Solana
"""

SIMP_DEFS = ["step", "getAcct", "setAcct", "total"]


def step(accts, ix):
    """Python mirror of the Lean `step`. accts: list of (lamports,
    owner); ix: dict with src, dst, amount, signer. Returns the new
    account list or None."""
    accts = [tuple(a) for a in accts]
    src_lamports, src_owner = accts[ix["src"]] if ix["src"] < len(accts) else (0, 0)
    if ix["signer"] is not True:
        return None
    if src_owner != 7:  # PROGRAM
        return None
    if ix["amount"] > src_lamports:
        return None
    debited = list(accts)
    debited[ix["src"]] = (src_lamports - ix["amount"], src_owner)
    dst_lamports, dst_owner = debited[ix["dst"]] if ix["dst"] < len(debited) else (0, 0)
    debited[ix["dst"]] = (dst_lamports + ix["amount"], dst_owner)
    return debited


def total(accts):
    return sum(a[0] for a in accts)
