import Lean

namespace CrustIndex

-- The key includes the genesis namespace at the boundary; this model is for one namespace.
abbrev Key := Nat × Nat
abbrev Index := Key → Option Nat

-- Values abstract canonical record identities, not cryptographic hashes.
def ingest (i : Index) (k : Key) (v : Nat) : Option Index :=
  match i k with
  | none => some (fun x => if x = k then some v else i x)
  | some old => if old = v then some i else none

theorem new_read (i : Index) (k : Key) (v : Nat) (h : i k = none) :
    (ingest i k v).map (fun j => j k) = some (some v) := by
  simp [ingest, h]

theorem new_preserves_other (i : Index) (k other : Key) (v : Nat)
    (h : i k = none) (hne : other ≠ k) :
    (ingest i k v).map (fun j => j other) = some (i other) := by
  simp [ingest, h, hne]

theorem repeat_idempotent (i : Index) (k : Key) (v : Nat) (h : i k = some v) :
    ingest i k v = some i := by
  simp [ingest, h]

theorem disagreement_refused (i : Index) (k : Key) (old v : Nat)
    (h : i k = some old) (hne : old ≠ v) :
    ingest i k v = none := by
  simp [ingest, h, hne]

-- Parent evidence is supplied by the capture, not proved by the index.
def link (parentSlot childSlot parentHash declaredParentHash : Nat) : Prop :=
  parentSlot < childSlot ∧ parentHash = declaredParentHash

theorem link_strict {p c h d : Nat} (ok : link p c h d) : p < c := ok.1
theorem link_hash_agrees {p c h d : Nat} (ok : link p c h d) : h = d := ok.2
theorem wrong_link_refused {p c h d : Nat} (bad : h ≠ d) :
    ¬ link p c h d := fun ok => bad ok.2

-- For this bounded projection, completeness means precisely the declared scope,
-- never completeness of Solana itself.
def covers (declared observed : List Key) : Prop :=
  ∀ k, k ∈ declared ↔ k ∈ observed

theorem complete_contains {d o : List Key} (h : covers d o) {k : Key}
    (hk : k ∈ d) : k ∈ o := (h k).mp hk
theorem complete_no_extra {d o : List Key} (h : covers d o) {k : Key}
    (hk : k ∈ o) : k ∈ d := (h k).mpr hk

#print axioms new_read
#print axioms new_preserves_other
#print axioms repeat_idempotent
#print axioms disagreement_refused
#print axioms link_strict
#print axioms link_hash_agrees
#print axioms wrong_link_refused
#print axioms complete_contains
#print axioms complete_no_extra

end CrustIndex

