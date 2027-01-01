import CrustAfterglow.Certificate
/-!
# A block id fixes the parent

In Alpenglow a block id is the root of a hash tree over the pieces (FEC sets) of the block. The last leaf
is the hash of the parent's slot, the parent's id and the number of pieces
(`ledger/src/blockstore.rs:2091`). So a short path of hashes shows who the parent is.

`H` is the hash. Nothing assumes that it has no collisions: that is false of every hash with a fixed
length. For the same reason "or there is a collision" would say nothing. So the theorems say: the parent
is the true one, **or** one input that the check hashed and one input of the true block are different and
agree on 20 bytes. Both lists are finite and can be computed, so that is a break that one could show.
Agave keeps 20 bytes inside the tree, not 32.
-/
namespace CrustAncestry
open CrustAfterglow (le le_length le_inj)

abbrev Bytes := List Nat

def leafPrefix : Bytes := 0 :: "SOLANA_MERKLE_SHREDS_LEAF".toList.map Char.toNat
def nodePrefix : Bytes := 1 :: "SOLANA_MERKLE_SHREDS_NODE".toList.map Char.toNat

structure Parent where
  slot : Nat
  id : Bytes
  /-- Number of FEC sets of the child. -/
  pieces : Nat
deriving DecidableEq, Repr

def Parent.Fits (p : Parent) : Prop := p.slot < 2 ^ 64 ∧ p.id.length = 32 ∧ p.pieces < 2 ^ 32
instance (p : Parent) : Decidable p.Fits := by unfold Parent.Fits; infer_instance

/-- The input of the last leaf. -/
def Parent.bytes (p : Parent) : Bytes := le 8 p.slot ++ (p.id ++ le 4 p.pieces)

theorem Parent.bytes_length {p : Parent} (h : p.Fits) : p.bytes.length = 44 := by
  simp [Parent.bytes, le_length, h.2.1]

theorem Parent.bytes_inj {p q : Parent} (hp : p.Fits) (hq : q.Fits) (h : p.bytes = q.bytes) : p = q := by
  obtain ⟨h1, h2⟩ := List.append_inj h (by simp [le_length])
  obtain ⟨h3, h4⟩ := List.append_inj h2 (by rw [hp.2.1, hq.2.1])
  have e1 := le_inj 8 _ _ (by simpa using hp.1) (by simpa using hq.1) h1
  have e2 := le_inj 4 _ _ (by simpa using hp.2.2) (by simpa using hq.2.2) h4
  cases p; cases q; simp_all

section
variable (H : Bytes → Bytes)

/-- An input from each list: different, but the same in the 20 bytes that the tree keeps. -/
def Clash (X Y : List Bytes) : Prop := ∃ x ∈ X, ∃ y ∈ Y, x ≠ y ∧ (H x).take 20 = (H y).take 20

/-- `join_nodes` of `ledger/src/shred/merkle_tree.rs`. -/
def joined (a b : Bytes) : Bytes := nodePrefix ++ (a.take 20 ++ b.take 20)
def join (a b : Bytes) : Bytes := H (joined a b)

/-! ## The whole block as one tree -/

/-- Both layers in one: the shreds of a piece, the pieces, and the parent leaf. -/
inductive Tree where
  | shred (data : Bytes)
  | parent (p : Parent)
  | node (l r : Tree)

def Tree.hash : Tree → Bytes
  | .shred d => H (leafPrefix ++ d)
  | .parent p => H p.bytes
  | .node l r => join H l.hash r.hash

/-- Every input that is hashed to make the block id. -/
def Tree.inputs : Tree → List Bytes
  | .shred d => [leafPrefix ++ d]
  | .parent p => [p.bytes]
  | .node l r => joined (l.hash H) (r.hash H) :: (l.inputs ++ r.inputs)

/-- The last input, the one whose hash is the tree's. -/
def Tree.top : Tree → Bytes
  | .shred d => leafPrefix ++ d
  | .parent p => p.bytes
  | .node l r => joined (l.hash H) (r.hash H)

inductive Sub : Tree → Tree → Prop where
  | self {t : Tree} : Sub t t
  | left {s l r : Tree} : Sub s l → Sub s (.node l r)
  | right {s l r : Tree} : Sub s r → Sub s (.node l r)

theorem Sub.trans {a b c : Tree} (h : Sub a b) (k : Sub b c) : Sub a c := by
  induction k with
  | self => exact h
  | left _ ih => exact .left ih
  | right _ ih => exact .right ih

/-- `p` is the only parent that the tree names, and no shred is as short as a parent leaf.
A shred has more than 1,000 bytes. -/
def Names (t : Tree) (p : Parent) : Prop :=
  (∀ q, Sub (.parent q) t → q = p) ∧ ∀ d, Sub (.shred d) t → 18 < d.length

/-! ## The path that a receipt carries -/

/-- `get_merkle_root`: even places are on the left. -/
def walk : Nat → Bytes → List Bytes → Option Bytes
  | i, x, [] => if i = 0 then some x else none
  | i, x, o :: rest => walk (i / 2) (if i % 2 = 0 then join H x o else join H o x) rest

/-- Every input that `walk` hashes. -/
def walked : Nat → Bytes → List Bytes → List Bytes
  | _, _, [] => []
  | i, x, o :: rest =>
    let y := if i % 2 = 0 then joined x o else joined o x
    y :: walked (i / 2) (H y) rest

/-- Every input that the check of a parent hashes. -/
def checked (p : Parent) (path : List Bytes) : List Bytes := p.bytes :: walked H p.pieces (H p.bytes) path

/-- `get_proof_size`: the number of levels above `n` leaves. -/
def levels (n : Nat) : Nat := if n ≤ 1 then 0 else levels ((n + 1) / 2) + 1
termination_by n
decreasing_by omega

/-- The check: `p` is the parent of the block `id`. -/
def accept (id : Bytes) (p : Parent) (path : List Bytes) : Bool :=
  decide (p.Fits ∧ 0 < p.pieces ∧ path.length = levels (p.pieces + 1) ∧ (∀ o ∈ path, o.length = 20) ∧
    walk H p.pieces (H p.bytes) path = some id)

variable {H}

theorem Tree.hash_top (t : Tree) : t.hash H = H (t.top H) := by cases t <;> rfl

theorem Tree.top_mem (t : Tree) : t.top H ∈ t.inputs H := by cases t <;> simp [Tree.top, Tree.inputs]

theorem Sub.inputs {s t : Tree} (h : Sub s t) : ∀ x ∈ s.inputs H, x ∈ t.inputs H := by
  induction h with
  | self => exact fun _ h => h
  | left _ ih => exact fun x h => by simp [Tree.inputs, ih x h]
  | right _ ih => exact fun x h => by simp [Tree.inputs, ih x h]

private theorem Clash.more {X X' Y : List Bytes} (h : Clash H X Y) (k : ∀ x ∈ X, x ∈ X') : Clash H X' Y := by
  obtain ⟨x, hx, y, hy, e⟩ := h; exact ⟨x, k x hx, y, hy, e⟩

/-- An input with the hash of a part of the tree is the input of that part, or there is a clash. -/
private theorem same_or_clash {t s : Tree} {x : Bytes} (hs : Sub s t) (h : (H x).take 20 = (s.hash H).take 20) :
    x = s.top H ∨ Clash H [x] (t.inputs H) := by
  by_cases e : x = s.top H
  · exact .inl e
  · exact .inr ⟨x, by simp, s.top H, hs.inputs _ s.top_mem, e, by rw [h, s.hash_top]⟩

private theorem hash_length (hlen : ∀ x, (H x).length = 32) (t : Tree) : (t.hash H).length = 32 := by
  rw [t.hash_top, hlen]

private theorem joined_length {a b : Bytes} (ha : 20 ≤ a.length) (hb : 20 ≤ b.length) : (joined a b).length = 66 := by
  have : nodePrefix.length = 26 := by decide
  simp only [joined, List.length_append, List.length_take, this]; omega

/-- One step down: if a pair hashes to a part of the tree, each half is the hash of a part. -/
private theorem step_down (hlen : ∀ x, (H x).length = 32) {t : Tree} {p : Parent} (ht : Names t p) (hp : p.Fits)
    {a b : Bytes} (ha : 20 ≤ a.length) (hb : 20 ≤ b.length) {s : Tree} (hs : Sub s t)
    (e : (H (joined a b)).take 20 = (s.hash H).take 20) :
    (∃ l r, Sub l t ∧ Sub r t ∧ a.take 20 = (l.hash H).take 20 ∧ b.take 20 = (r.hash H).take 20) ∨
      Clash H [joined a b] (t.inputs H) := by
  rcases same_or_clash hs e with e | e
  · have len := joined_length ha hb
    cases s with
    | shred d => simp [Tree.top, joined, nodePrefix, leafPrefix] at e
    | parent q => rw [e, Tree.top, Parent.bytes_length (ht.1 q hs ▸ hp)] at len; omega
    | node l r =>
      obtain ⟨h1, h2⟩ := List.append_inj (List.append_cancel_left e) (by
        simp only [List.length_take, hash_length hlen]; omega)
      exact .inl ⟨l, r, (Sub.left .self).trans hs, (Sub.right .self).trans hs, h1, h2⟩
  · exact .inr e

/-- A path that ends at the root of a tree started inside that tree, or there is a clash. -/
theorem walk_inside (hlen : ∀ x, (H x).length = 32) {t : Tree} {p : Parent} (ht : Names t p) (hp : p.Fits) :
    ∀ (path : List Bytes) (i : Nat) (x r : Bytes), 20 ≤ x.length → (∀ o ∈ path, o.length = 20) →
      walk H i x path = some r → r.take 20 = (t.hash H).take 20 →
      (∃ s, Sub s t ∧ x.take 20 = (s.hash H).take 20) ∨ Clash H (walked H i x path) (t.inputs H) := by
  intro path
  induction path with
  | nil =>
    intro i x r _ _ hw hr
    simp only [walk] at hw
    split at hw
    · cases hw; exact .inl ⟨t, .self, hr⟩
    · cases hw
  | cons o rest ih =>
    intro i x r hx ho hw hr
    have h20 : 20 ≤ o.length := by rw [ho o (by simp)]; omega
    have ho' : ∀ o' ∈ rest, o'.length = 20 := fun o' h => ho o' (by simp [h])
    have hj : ∀ y, 20 ≤ (H y).length := fun y => by rw [hlen]; omega
    simp only [walk, join] at hw
    simp only [walked]
    split at hw <;> rename_i hi <;> simp only [hi, ite_true, ite_false] <;>
      rcases ih _ _ r (hj _) ho' hw hr with ⟨s, hs, e⟩ | h
    · rcases step_down hlen ht hp hx h20 hs e with ⟨l, _, hl, _, e, _⟩ | h
      · exact .inl ⟨l, hl, e⟩
      · exact .inr (h.more (by simp))
    · exact .inr (h.more fun _ h => by simp [h])
    · rcases step_down hlen ht hp h20 hx hs e with ⟨_, r, _, hr, _, e⟩ | h
      · exact .inl ⟨r, hr, e⟩
      · exact .inr (h.more (by simp))
    · exact .inr (h.more fun _ h => by simp [h])

/-- **The parent is fixed.** If the check accepts `q` for the id of a block whose true parent is `p`,
then `q = p`, or an input of the check clashes with an input of the block. -/
theorem accept_sound (hlen : ∀ x, (H x).length = 32) {t : Tree} {p q : Parent} {path : List Bytes}
    (ht : Names t p) (hp : p.Fits) (h : accept H (t.hash H) q path = true) :
    q = p ∨ Clash H (checked H q path) (t.inputs H) := by
  simp only [accept, decide_eq_true_eq] at h
  obtain ⟨hq, _, _, ho, hw⟩ := h
  rcases walk_inside hlen ht hp path _ _ _ (by rw [hlen]; omega) ho hw rfl with ⟨s, hs, e⟩ | h
  · rcases same_or_clash hs e with e | e
    · have l44 := Parent.bytes_length hq
      cases s with
      | shred d =>
        have l := congrArg List.length e
        have := ht.2 d hs
        have h26 : leafPrefix.length = 26 := by decide
        rw [l44, Tree.top, List.length_append, h26] at l; omega
      | parent p' => exact .inl (Parent.bytes_inj hq (ht.1 p' hs ▸ hp) e |>.trans (ht.1 p' hs))
      | node l r =>
        have h20 : ∀ t : Tree, 20 ≤ (t.hash H).length := fun t => by rw [hash_length hlen]; omega
        rw [e, Tree.top, joined_length (h20 l) (h20 r)] at l44; omega
    · exact .inr (e.more (by simp [checked]))
  · exact .inr (h.more fun _ h => by simp [checked, h])
end

/-! ## The tree that Agave builds -/

/-- One level of `MerkleTree::try_new_with_len`. An odd last entry is paired with itself. -/
def level : List Tree → List Tree
  | [] => []
  | [a] => [.node a a]
  | a :: b :: rest => .node a b :: level rest

theorem level_length : ∀ l : List Tree, (level l).length = (l.length + 1) / 2
  | [] | [_] => by simp [level]
  | _ :: _ :: rest => by simp only [level, List.length_cons, level_length rest]; omega

def build : List Tree → Option Tree
  | [] => none
  | [t] => some t
  | a :: b :: rest => build (level (a :: b :: rest))
termination_by l => l.length
decreasing_by simp only [level_length, List.length_cons]; omega

/-- `build_double_merkle_tree`: the pieces in order, then the parent leaf. -/
def block (pieces : List Tree) (slot : Nat) (id : Bytes) : Option Tree :=
  build (pieces ++ [.parent ⟨slot, id, pieces.length⟩])

private theorem level_names {p : Parent} : ∀ {l : List Tree}, (∀ t ∈ l, Names t p) → ∀ t ∈ level l, Names t p
  | [], _, t, h => by simp [level] at h
  | [a], hl, t, h => by
    have ha := hl a (by simp)
    simp only [level, List.mem_singleton] at h; subst h
    exact ⟨fun q hq => by cases hq with | left h => exact ha.1 q h | right h => exact ha.1 q h,
      fun d hd => by cases hd with | left h => exact ha.2 d h | right h => exact ha.2 d h⟩
  | a :: b :: rest, hl, t, h => by
    have ha := hl a (by simp); have hb := hl b (by simp)
    simp only [level, List.mem_cons] at h
    rcases h with rfl | h
    · exact ⟨fun q hq => by cases hq with | left h => exact ha.1 q h | right h => exact hb.1 q h,
        fun d hd => by cases hd with | left h => exact ha.2 d h | right h => exact hb.2 d h⟩
    · exact level_names (fun t ht => hl t (by simp [ht])) t h

private theorem build_names {p : Parent} (l : List Tree) (hl : ∀ t ∈ l, Names t p) (t : Tree)
    (h : build l = some t) : Names t p := by
  induction l using build.induct with
  | case1 => simp [build] at h
  | case2 a => simp only [build, Option.some.injEq] at h; exact h ▸ hl a (by simp)
  | case3 a b rest ih => rw [build] at h; exact ih (level_names hl) h

/-- A piece is a tree of shreds only. -/
def Piece (t : Tree) : Prop := (∀ q, ¬ Sub (.parent q) t) ∧ ∀ d, Sub (.shred d) t → 18 < d.length

/-- A block built by Agave's rule names its parent and no other. -/
theorem block_names {pieces : List Tree} {slot : Nat} {id : Bytes} {t : Tree} (hp : ∀ s ∈ pieces, Piece s)
    (h : block pieces slot id = some t) : Names t ⟨slot, id, pieces.length⟩ := by
  refine build_names _ (fun s hs => ?_) t h
  simp only [List.mem_append, List.mem_singleton] at hs
  rcases hs with hs | rfl
  · exact ⟨fun q hq => absurd hq ((hp s hs).1 q), (hp s hs).2⟩
  · exact ⟨fun q hq => by cases hq; rfl, fun d hd => by cases hd⟩

end CrustAncestry
