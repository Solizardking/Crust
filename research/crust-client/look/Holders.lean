/-!
# Is somebody missing from a list of holders?

A server gives a list of token accounts and says that this is everybody. Nobody can see from the list alone that one is missing.
The mint holds one more number: the supply. The token program keeps it equal to the sum of all balances. That is enough.

* `part`: different accounts of one mint never hold more than the supply together.
* `missing_at_most`: whoever is not in the list holds at most what the list lacks.
* `nobody_missing`: if the list adds up to the supply, everybody else holds nothing.
* `too_much`: if it adds up to more, then something in it is not a real account of this mint.

Assumed, not proved here: the supply and the balances are the chain's own, from one moment, and the token program keeps its sum.
-/
namespace Holders

structure Account where
  address : Nat
  amount : Nat
deriving DecidableEq, Repr

def total (l : List Account) : Nat := (l.map Account.amount).sum

theorem total_cons (a : Account) (l : List Account) : total (a :: l) = a.amount + total l := by simp [total]

/-- Different accounts that are all real never hold more than everybody together. -/
theorem part (found : List Account) : ∀ everybody : List Account, found.Nodup → (∀ a ∈ found, a ∈ everybody) → total found ≤ total everybody := by
  induction found with
  | nil => intro _ _ _; simp [total]
  | cons b rest ih =>
    intro everybody once real
    have here : b ∈ everybody := real b (by simp)
    have split : total everybody = total (b :: everybody.erase b) := by
      unfold total; exact ((List.perm_cons_erase here).map _).sum_nat
    have apart := (List.nodup_cons.mp once)
    have := ih (everybody.erase b) apart.2 (by
      intro x hx
      have other : x ≠ b := by rintro rfl; exact apart.1 hx
      exact (List.mem_erase_of_ne other).mpr (real x (by simp [hx])))
    rw [split, total_cons, total_cons]; omega

/-- What the list lacks. Nothing, if it holds more than the supply: then `too_much` says what is wrong. -/
def lacks (supply : Nat) (found : List Account) : Nat := supply - total found

theorem missing_at_most (everybody found : List Account) (supply : Nat) (sum : total everybody = supply) (once : found.Nodup)
    (real : ∀ a ∈ found, a ∈ everybody) (a : Account) (exists_ : a ∈ everybody) (absent : a ∉ found) : a.amount ≤ lacks supply found := by
  have := part (a :: found) everybody (List.nodup_cons.mpr ⟨absent, once⟩) (by
    intro x hx; rcases List.mem_cons.mp hx with h | h
    · exact h ▸ exists_
    · exact real x h)
  rw [total_cons] at this; unfold lacks; omega

/-- All that are missing together hold at most what the list lacks, too. -/
theorem all_missing_at_most (everybody found missing : List Account) (supply : Nat) (sum : total everybody = supply) (once : (missing ++ found).Nodup)
    (real : ∀ a ∈ missing ++ found, a ∈ everybody) : total missing ≤ lacks supply found := by
  have := part (missing ++ found) everybody once real
  have both : total (missing ++ found) = total missing + total found := by simp [total]
  unfold lacks; omega

theorem nobody_missing (everybody found : List Account) (supply : Nat) (sum : total everybody = supply) (once : found.Nodup)
    (real : ∀ a ∈ found, a ∈ everybody) (full : total found = supply) (a : Account) (exists_ : a ∈ everybody) (absent : a ∉ found) : a.amount = 0 := by
  have := missing_at_most everybody found supply sum once real a exists_ absent
  unfold lacks at this; omega

theorem too_much (everybody found : List Account) (supply : Nat) (sum : total everybody = supply) (once : found.Nodup)
    (more : supply < total found) : ∃ a ∈ found, a ∉ everybody := by
  apply Classical.byContradiction
  intro none
  have := part found everybody once (fun a ha => Classical.byContradiction fun h => none ⟨a, ha, h⟩)
  omega

theorem address_le (l : List Account) : ∀ a ∈ l, a.address ≤ (l.map Account.address).sum := by
  induction l with
  | nil => simp
  | cons b l ih =>
    intro a h; simp only [List.map_cons, List.sum_cons]
    rcases List.mem_cons.mp h with rfl | h
    · omega
    · have := ih a h; omega

/-- The bound is exact: for every list there is a world in which one more account holds all of it. -/
theorem nothing_better (found : List Account) (supply : Nat) (fits : total found ≤ supply) :
    ∃ a : Account, a.address ∉ found.map Account.address ∧ a.amount = lacks supply found ∧ total (a :: found) = supply := by
  refine ⟨⟨(found.map Account.address).sum + 1, lacks supply found⟩, ?_, rfl, ?_⟩
  · intro h
    obtain ⟨b, hb, same⟩ := List.mem_map.mp h
    have := address_le found b hb
    simp only at same; omega
  · rw [total_cons]; simp only [lacks]; omega

/-- "Once" is needed. An account that is counted twice hides one that is missing. -/
example : let everybody := [⟨1, 5⟩, ⟨2, 5⟩]; let found := [⟨1, 5⟩, ⟨1, 5⟩]
    total everybody = 10 ∧ total found = 10 ∧ (⟨2, 5⟩ : Account) ∈ everybody ∧ (⟨2, 5⟩ : Account) ∉ found := by decide

/-- What a screen may say about a list. -/
inductive Verdict where | everybody | atMost (n : Nat) | impossible | unknown
deriving DecidableEq, Repr

def say (supply : Nat) (found : List Account) : Verdict :=
  if ¬ (found.map Account.address).Nodup then .unknown
  else if supply < total found then .impossible
  else if total found = supply then .everybody else .atMost (lacks supply found)

theorem nodup_of_addresses : ∀ l : List Account, (l.map Account.address).Nodup → l.Nodup := by
  intro l; induction l with
  | nil => simp
  | cons a l ih =>
    intro h; rw [List.map_cons, List.nodup_cons] at h
    exact List.nodup_cons.mpr ⟨fun ha => h.1 (List.mem_map_of_mem ha), ih h.2⟩

/-- The word "everybody" is said only when it is true. -/
theorem say_is_right (everybody found : List Account) (supply : Nat) (sum : total everybody = supply) (real : ∀ a ∈ found, a ∈ everybody)
    (said : say supply found = .everybody) (a : Account) (exists_ : a ∈ everybody) (absent : a ∉ found) : a.amount = 0 := by
  unfold say at said
  split at said
  · cases said
  · rename_i h
    split at said
    · cases said
    · split at said
      · rename_i full
        exact nobody_missing everybody found supply sum (nodup_of_addresses found (Classical.not_not.mp h)) real full a exists_ absent
      · cases said

theorem bound_is_right (everybody found : List Account) (supply n : Nat) (sum : total everybody = supply) (real : ∀ a ∈ found, a ∈ everybody)
    (said : say supply found = .atMost n) (a : Account) (exists_ : a ∈ everybody) (absent : a ∉ found) : a.amount ≤ n := by
  unfold say at said
  split at said
  · cases said
  · rename_i h
    split at said
    · cases said
    · split at said
      · cases said
      · cases said
        exact missing_at_most everybody found supply sum (nodup_of_addresses found (Classical.not_not.mp h)) real a exists_ absent

#print axioms say_is_right
#print axioms bound_is_right
#print axioms too_much
#print axioms all_missing_at_most
#print axioms nothing_better

end Holders
