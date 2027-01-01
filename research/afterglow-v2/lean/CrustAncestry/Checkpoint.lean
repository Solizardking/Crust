import CrustAncestry.Parent
import CrustAncestry.Sha256
/-!
# From a final block back to a checkpoint

`advance` takes the checkpoint that the user trusts, the final block that a certificate names, and one
link per block between them. If it accepts, the final block descends from the checkpoint, or the links
contain one half of a clash with a true block.
-/
namespace CrustAncestry
open CrustAfterglow.Votor

structure Link where
  parent : Parent
  path : List Bytes

section
variable (H : Bytes → Bytes)

/-- Slots go down at every link and never below the checkpoint. The last link has to end at it. -/
def advance (cp : Nat × Bytes) : Nat × Bytes → List Link → Bool
  | tip, [] => decide (tip = cp)
  | tip, l :: rest =>
    decide (l.parent.slot < tip.1) && decide (cp.1 ≤ l.parent.slot) && accept H tip.2 l.parent l.path &&
      advance cp (l.parent.slot, l.parent.id) rest

variable {H} {V B : Type}

/-- Above the genesis block, every block has the id that Agave's rule gives it. -/
structure Ids (M : Votes V B) (id : B → Bytes) (tree : B → Tree) : Prop where
  fits : ∀ b, M.slot b < 2 ^ 64 ∧ (id b).length = 32
  built : ∀ b, M.slot M.genesis < M.slot b → ∃ pieces, (∀ s ∈ pieces, Piece s) ∧ pieces.length < 2 ^ 32 ∧
    block pieces (M.slot (M.parent b)) (id (M.parent b)) = some (tree b) ∧ id b = (tree b).hash H

/-- One of the links clashes with the true block that it is about. -/
def Broken (H : Bytes → Bytes) (M : Votes V B) (tree : B → Tree) (b : B) (links : List Link) : Prop :=
  ∃ l ∈ links, ∃ c, Desc M c b ∧ Clash H (checked H l.parent l.path) ((tree c).inputs H)

/-- **A checkpoint moves forward only along the chain.** -/
theorem advance_sound (hlen : ∀ x, (H x).length = 32) {M : Votes V B} {id : B → Bytes} {tree : B → Tree}
    (I : Ids (H := H) M id tree) {cp : Nat × Bytes} (hcp : M.slot M.genesis ≤ cp.1) :
    ∀ (links : List Link) (b : B), advance H cp (M.slot b, id b) links = true →
      (∃ a, Desc M a b ∧ (M.slot a, id a) = cp) ∨ Broken H M tree b links := by
  intro links
  induction links with
  | nil => intro b h; exact .inl ⟨b, .self, by simpa [advance] using h⟩
  | cons l rest ih =>
    intro b h
    simp only [advance, Bool.and_eq_true, decide_eq_true_eq] at h
    obtain ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩ := h
    obtain ⟨pieces, hp, hn, ht, hid⟩ := I.built b (by omega)
    rw [hid] at h3
    rcases accept_sound hlen (block_names hp ht) ⟨(I.fits _).1, (I.fits _).2, hn⟩ h3 with e | e
    · rw [e] at h4
      rcases ih (M.parent b) h4 with ⟨a, ha, hc⟩ | ⟨l', hl, c, hc, h⟩
      · exact .inl ⟨a, .child ha, hc⟩
      · exact .inr ⟨l', by simp [hl], c, .child hc, h⟩
    · exact .inr ⟨l, by simp, b, .self, e⟩
/-- The premise can be met: a genesis block and one block after it, for every hash of 32 bytes. -/
theorem ids_met (hlen : ∀ x, (H x).length = 32) :
    ∃ (M : Votes Unit Bool) (id : Bool → Bytes) (tree : Bool → Tree), Ids (H := H) M id tree ∧ M.slot M.genesis < M.slot true := by
  let t := Tree.node (.shred (List.replicate 19 0)) (.parent ⟨0, List.replicate 32 0, 1⟩)
  let M : Votes Unit Bool := ⟨[], fun _ _ => 0, fun _ => true, fun b => if b then 1 else 0, fun _ => false, false, fun _ => true,
    fun _ _ => false, fun _ _ => false, fun _ _ => false, fun _ _ => false, fun _ _ => false⟩
  refine ⟨M, fun b => if b then t.hash H else List.replicate 32 0, fun _ => t, ⟨?_, ?_⟩, by decide⟩
  · intro b; cases b <;> simp [M, t, Tree.hash, join, hlen]
  · intro b hb
    cases b with
    | false => simp [M] at hb
    | true =>
      refine ⟨[.shred (List.replicate 19 0)], ?_, by decide, by simp [block, build, level, M, t], rfl⟩
      intro s hs; simp only [List.mem_singleton] at hs; subst hs
      exact ⟨fun q h => (by cases h), fun d h => by cases h; decide⟩
end

/-- The statement for the hash that the checker runs. -/
theorem checker_sound {V B : Type} {M : Votes V B} {id : B → Bytes} {tree : B → Tree}
    (I : Ids (H := Sha256.sha256) M id tree) {cp : Nat × Bytes} (hcp : M.slot M.genesis ≤ cp.1) {links : List Link}
    {b : B} (h : advance Sha256.sha256 cp (M.slot b, id b) links = true) :
    (∃ a, Desc M a b ∧ (M.slot a, id a) = cp) ∨ Broken Sha256.sha256 M tree b links :=
  advance_sound Sha256.sha256_length I hcp links b h

end CrustAncestry
