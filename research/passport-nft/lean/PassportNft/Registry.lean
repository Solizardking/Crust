import PassportNft.Asset
/-!
# The list of issued cards, and what a holder can do

The list is a file that Crust publishes. "One card for each commitment" is a rule of that list, not of the network:
anybody can mint a copy, and `copy_refused` is what tells it apart.
The second half is a small model of the Core instructions. The tests run the real program beside it; nothing here proves that program.
-/
namespace PassportNft

structure Entry where
  digest : Bytes       -- SHA-256 of the metadata
  genesis : Bytes
  asset : Bytes
deriving DecidableEq

inductive Event
  | issue (e : Entry)
  | withdraw (digest : Bytes)
  | supersede (old new : Bytes)
deriving DecidableEq

structure Registry where
  issued : List Entry := []
  withdrawn : List Bytes := []
  superseded : List (Bytes × Bytes) := []
deriving DecidableEq

namespace Registry

def known (r : Registry) (d : Bytes) : Bool := r.issued.any (·.digest = d)

def current (r : Registry) (d : Bytes) : Bool :=
  r.known d && !r.withdrawn.contains d && !r.superseded.any (·.1 = d)

/-- `signer` is who authenticated the event. Only the issuer changes the list. -/
def apply (issuer signer : Bytes) (r : Registry) : Event → Option Registry
  | .issue e => if signer = issuer ∧ ¬ r.withdrawn.contains e.digest ∧ ¬ r.issued.any (fun x => x.asset = e.asset ∨ (x.digest = e.digest ∧ x.genesis = e.genesis))
      then some { r with issued := r.issued ++ [e] } else none
  | .withdraw d => if signer = issuer ∧ r.known d then some { r with withdrawn := r.withdrawn ++ [d] } else none
  | .supersede old new => if signer = issuer ∧ r.current old ∧ r.known new ∧ old ≠ new then some { r with superseded := r.superseded ++ [(old, new)] } else none

def step (issuer signer : Bytes) (r : Registry) (e : Event) : Registry := (r.apply issuer signer e).getD r

theorem refused_changes_nothing {i s r e} (h : apply i s r e = none) : step i s r e = r := by simp [step, h]

theorem only_the_issuer {i s r e} (h : s ≠ i) : step i s r e = r := by
  cases e <;> simp [step, apply, h]

theorem no_second_issue {i s : Bytes} {r : Registry} {e x : Entry} (hx : x ∈ r.issued) (h : x.digest = e.digest ∧ x.genesis = e.genesis) :
    apply i s r (.issue e) = none := by
  simp only [apply]
  rw [ite_eq_right]
  rintro ⟨-, -, hn⟩
  exact hn (List.any_eq_true.mpr ⟨x, hx, by simp [h]⟩)

/-- Nothing is ever taken out of the history. -/
theorem history_only_grows (i s r e) : r.issued <+: (step i s r e).issued ∧ r.withdrawn <+: (step i s r e).withdrawn ∧
    r.superseded <+: (step i s r e).superseded := by
  cases e <;> simp only [step, apply] <;> split <;> simp

theorem withdrawn_is_not_current {r : Registry} {d : Bytes} (h : d ∈ r.withdrawn) : r.current d = false := by
  simp [current, h]

/-- Once withdrawn, no later event brings a card back. -/
theorem withdrawn_for_good {r : Registry} {d : Bytes} (h : d ∈ r.withdrawn) (i s e) : (step i s r e).current d = false :=
  withdrawn_is_not_current ((history_only_grows i s r e).2.1.subset h)

end Registry

inductive Op
  | transfer (to : Bytes)
  | update (name uri : Bytes)
  | lock

/-- The model of the three instructions, for `Asset`s without other plugins. -/
def Asset.run (a : Asset) (signer : Bytes) : Op → Option Asset
  | .transfer to => if signer = a.owner then some { a with owner := to } else none
  | .update name uri => if signer = a.authority ∧ ¬ a.locked then some { a with name, uri } else none
  | .lock => if signer = a.authority ∧ ¬ a.locked then some { a with locked := true } else none

/-- Holding a card never lets you change what it says. -/
theorem holder_cannot_edit {a b : Asset} {op : Op} (hs : a.owner ≠ a.authority) (h : a.run a.owner op = some b) :
    b.name = a.name ∧ b.uri = a.uri ∧ b.authority = a.authority ∧ b.locked = a.locked := by
  cases op <;> simp only [Asset.run] at h <;> split at h <;> simp_all <;> subst h <;> simp

/-- After the lock, nobody can: not the holder, not the issuer. -/
theorem locked_for_good {a b : Asset} {signer : Bytes} {op : Op} (hl : a.locked = true) (h : a.run signer op = some b) :
    b.name = a.name ∧ b.uri = a.uri ∧ b.authority = a.authority ∧ b.locked = true := by
  cases op <;> simp only [Asset.run] at h <;> split at h <;> simp_all <;> subst h <;> simp_all

end PassportNft
