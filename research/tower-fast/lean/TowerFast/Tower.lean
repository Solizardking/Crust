import CrustAfterglow.Tower
/-!
# A tower that remembers blocks

`CrustAfterglow.Tower` keeps slots only. Finality is about blocks on forks, so this tower keeps the
block of each vote. `slots_tower` proves that forgetting the blocks gives exactly the old tower.

Proof of History enters in one place only: `strict`. A child always has a higher slot than its
parent, so slots order the votes of one validator without trusting anybody's clock.
-/
namespace CrustAfterglow.TowerFast
open CrustAfterglow

/-- The block tree. `le a b`: `a` is `b` or an ancestor of `b`. -/
structure Tree (B : Type) where
  slot : B → Nat
  le : B → B → Prop
  refl : ∀ a, le a a
  trans : ∀ {a b c}, le a b → le b c → le a c
  strict : ∀ {a b}, le a b → a = b ∨ slot a < slot b
  chain : ∀ {a b c}, le a c → le b c → le a b ∨ le b a

structure Entry (B : Type) where
  blk : B
  conf : Nat

structure St (B : Type) where
  root : Option B := none
  votes : List (Entry B) := []

variable {B : Type} (C : Tree B)

/-- Last slot at which the vote locks out, as `Tower.Vote.lastLocked`. -/
def lastLocked (e : Entry B) : Nat := min (C.slot e.blk + 2 ^ min e.conf Tower.maxDepth) Tower.maxSlot
def expired (next : Nat) (e : Entry B) : Bool := decide (lastLocked C e < next)

def grow (depth : Nat) : List (Entry B) → List (Entry B)
  | [] => []
  | e :: t => (if depth > t.length + e.conf then ⟨e.blk, e.conf + 1⟩ else e) :: grow depth t

/-- Votes that still lock out at slot `next`. -/
def kept (next : Nat) (t : St B) : List (Entry B) := t.votes.dropWhile (expired C next)

def rootFull (t : St B) : St B :=
  if t.votes.length = Tower.maxDepth then ⟨t.votes.getLast?.map Entry.blk, t.votes.dropLast⟩ else t

def push (s : B) (t : St B) : St B :=
  let k := rootFull ⟨t.root, kept C (C.slot s) t⟩
  ⟨k.root, grow (k.votes.length + 1) (⟨s, 1⟩ :: k.votes)⟩

/-- The tower after a list of votes, newest first. -/
def tower : List B → St B
  | [] => {}
  | s :: h => push C s (tower h)

/-! ## Same tower as before -/

def forget (e : Entry B) : Tower.Vote := ⟨C.slot e.blk, e.conf⟩
def forgetSt (t : St B) : Tower.State := ⟨t.root.map C.slot, t.votes.map (forget C)⟩

theorem forget_grow (d : Nat) (l : List (Entry B)) :
    (grow d l).map (forget C) = Tower.grow d (l.map (forget C)) := by
  induction l with
  | nil => rfl
  | cons e t ih =>
    simp only [grow, Tower.grow, List.map_cons, ih, List.length_map]
    congr 1
    simp only [forget]
    split <;> simp_all

theorem forget_kept (next : Nat) (t : St B) :
    (kept C next t).map (forget C) = (t.votes.map (forget C)).dropWhile (Tower.expired next) := by
  rw [List.dropWhile_map]; rfl

/-- One vote, with blocks and without, is the same step. -/
theorem forget_push (s : B) (t : St B) :
    forgetSt C (push C s t) = Tower.push (C.slot s) (forgetSt C t) := by
  simp only [push, Tower.push, forgetSt, rootFull, Tower.rootFull, ← forget_kept, List.length_map]
  split
  · simp only [List.length_dropLast, forget_grow, List.map_cons, List.map_dropLast, List.length_map,
      List.getLast?_map, Option.map_map, forget, Tower.State.mk.injEq]
    exact ⟨rfl, trivial⟩
  · simp only [forget_grow, List.map_cons, List.length_map, forget]

/-- The old tower fed with the slots of the same votes. -/
theorem slots_tower (h : List B) :
    forgetSt C (tower C h) = h.foldr (fun s t => Tower.push (C.slot s) t) {} := by
  induction h with
  | nil => rfl
  | cons s h ih => rw [tower, forget_push, ih]; rfl

/-! ## The spine: locked votes, newest first, then the root -/

def spine (t : St B) : List B := t.votes.map Entry.blk ++ t.root.toList

/-- The lockout rule: all that still locks out at the slot of `s` must be an ancestor of `s`. -/
def OnFork (s : B) (t : St B) : Prop := ∀ b ∈ spine ⟨t.root, kept C (C.slot s) t⟩, C.le b s

/-- A list of votes, newest first, that kept the slot rule and the lockout rule at every step. -/
def Kept : List B → Prop
  | [] => True
  | s :: h => (∀ x ∈ h, C.slot x < C.slot s) ∧ OnFork C s (tower C h) ∧ Kept h

theorem grow_blk (d : Nat) (l : List (Entry B)) : (grow d l).map Entry.blk = l.map Entry.blk := by
  induction l with
  | nil => rfl
  | cons e t ih => simp only [grow, List.map_cons, ih]; congr 1; split <;> rfl

theorem spine_push (s : B) (t : St B) :
    spine (push C s t) = s :: spine (rootFull ⟨t.root, kept C (C.slot s) t⟩) := by
  simp [spine, push, grow_blk]

/-- Moving the oldest vote to the root only drops the old root from the spine. -/
theorem spine_rootFull (t : St B) : spine (rootFull t) <+: spine t := by
  simp only [rootFull]
  split
  · rename_i h
    have hne : t.votes ≠ [] := by intro h0; simp [h0, Tower.maxDepth] at h
    have : spine (⟨t.votes.getLast?.map Entry.blk, t.votes.dropLast⟩ : St B) = t.votes.map Entry.blk := by
      simp only [spine, List.getLast?_eq_some_getLast hne, Option.map_some, Option.toList_some]
      conv => rhs; rw [← List.dropLast_concat_getLast hne]
      simp
    rw [this]; exact List.prefix_append _ _
  · exact List.prefix_refl _

theorem spine_kept (n : Nat) (t : St B) : (spine ⟨t.root, kept C n t⟩).Sublist (spine t) :=
  ((List.dropWhile_sublist _).map _).append (List.Sublist.refl _)

theorem spine_sub (s : B) (t : St B) : ∀ b ∈ spine (push C s t), b = s ∨ b ∈ spine ⟨t.root, kept C (C.slot s) t⟩ := by
  intro b hb
  rw [spine_push] at hb
  rcases List.mem_cons.mp hb with h | h
  · exact Or.inl h
  · exact Or.inr ((spine_rootFull _).subset h)

/-- What is in the tower was voted. -/
theorem spine_voted (h : List B) : ∀ b ∈ spine (tower C h), b ∈ h := by
  induction h with
  | nil => simp [tower, spine]
  | cons s h ih =>
    intro b hb
    rcases spine_sub C s _ b hb with rfl | hb
    · exact List.mem_cons_self
    · exact List.mem_cons_of_mem _ (ih b ((spine_kept C _ _).subset hb))

/-- **What a tower still holds is on the fork of every later vote.** -/
theorem spine_below {h : List B} (hk : Kept C h) :
    ∀ e ∈ spine (tower C h), ∀ x ∈ h, C.slot e ≤ C.slot x → C.le e x := by
  induction h with
  | nil => simp
  | cons s h ih =>
    obtain ⟨hs, hf, hk⟩ := hk
    intro e he x hx hle
    rcases spine_sub C s _ e he with rfl | he
    · rcases List.mem_cons.mp hx with rfl | hx
      · exact C.refl _
      · have := hs x hx; omega
    · rcases List.mem_cons.mp hx with rfl | hx
      · exact hf e he
      · exact ih hk e ((spine_kept C _ _).subset he) x hx hle

/-! ## A lock holds until it expires -/

/-- `a` is still held: a vote with at least `k` confirmations, or the root is at or above it. -/
def Holds (a : B) (k : Nat) (t : St B) : Prop :=
  (∃ e ∈ t.votes, e.blk = a ∧ k ≤ e.conf) ∨ (∃ r, t.root = some r ∧ C.le a r)

theorem mem_grow {d : Nat} {l : List (Entry B)} {e : Entry B} (h : e ∈ l) :
    ∃ u ∈ grow d l, u.blk = e.blk ∧ e.conf ≤ u.conf := by
  induction l with
  | nil => simp at h
  | cons x t ih =>
    rcases List.mem_cons.mp h with rfl | h
    · refine ⟨_, List.mem_cons_self, ?_⟩
      split <;> simp
    · obtain ⟨u, hu, hb⟩ := ih h
      exact ⟨u, List.mem_cons_of_mem _ hu, hb⟩

theorem mem_kept {n : Nat} {t : St B} {e : Entry B} (h : e ∈ t.votes) (hl : n ≤ lastLocked C e) :
    e ∈ kept C n t := by
  unfold kept
  generalize t.votes = l at h
  induction l with
  | nil => simp at h
  | cons x r ih =>
    simp only [List.dropWhile]
    split
    · rename_i hx
      rcases List.mem_cons.mp h with rfl | h
      · simp only [expired, decide_eq_true_eq] at hx; omega
      · exact ih h
    · exact h

theorem lock_mono {e u : Entry B} (hb : u.blk = e.blk) (hc : e.conf ≤ u.conf) :
    lastLocked C e ≤ lastLocked C u := by
  simp only [lastLocked, hb]
  have : 2 ^ min e.conf Tower.maxDepth ≤ 2 ^ min u.conf Tower.maxDepth :=
    Nat.pow_le_pow_right (by omega) (by omega)
  omega

/-- The root is below every vote of the tower. -/
theorem root_below {h : List B} (hk : Kept C h) {r : B} (hr : (tower C h).root = some r) :
    ∀ e ∈ (tower C h).votes, C.le r e.blk := by
  have key : ∀ h, Kept C h → (spine (tower C h)).Pairwise (fun a b => C.le b a) := by
    intro h
    induction h with
    | nil => simp [tower, spine]
    | cons s h ih =>
      intro ⟨_, hf, hk⟩
      rw [tower, spine_push]
      refine List.pairwise_cons.mpr ⟨fun b hb => hf b ((spine_rootFull _).subset hb), ?_⟩
      exact ((ih hk).sublist (spine_kept C _ _)).sublist (spine_rootFull _).sublist
  intro e he
  exact (List.pairwise_append.mp (key h hk)).2.2 _ (List.mem_map_of_mem he) r (by simp [hr])

/-- The root only moves up its own fork, and every later vote is above it. -/
theorem root_push {h : List B} {s a r : B} (hk : Kept C (s :: h)) (hr : (tower C h).root = some r)
    (har : C.le a r) : (∃ r', (tower C (s :: h)).root = some r' ∧ C.le a r') ∧ C.le a s := by
  obtain ⟨_, hf, hk'⟩ := hk
  refine ⟨?_, C.trans har (hf r (List.mem_append_right _ (by simp [hr])))⟩
  simp only [tower, push, rootFull]
  split
  · rename_i hlen
    have hne : kept C (C.slot s) (tower C h) ≠ [] := by intro h0; simp [h0, Tower.maxDepth] at hlen
    refine ⟨((kept C (C.slot s) (tower C h)).getLast hne).blk,
      by simp [List.getLast?_eq_some_getLast hne], ?_⟩
    exact C.trans har (root_below C hk' hr _ ((List.dropWhile_sublist _).subset (List.getLast_mem hne)))
  · exact ⟨r, hr, har⟩

/-- A held lock survives a vote inside its range, and the new vote is on its fork. -/
theorem holds_push {h : List B} {s : B} {a : B} {k : Nat} (hk : Kept C (s :: h))
    (hh : Holds C a k (tower C h)) (hl : C.slot s ≤ lastLocked C ⟨a, k⟩) :
    Holds C a k (tower C (s :: h)) ∧ C.le a s := by
  rcases hh with ⟨e, he, hb, hc⟩ | ⟨r, hr, har⟩
  · have hkp := mem_kept C he (Nat.le_trans hl (lock_mono C (e := ⟨a, k⟩) hb hc))
    refine ⟨?_, hb ▸ hk.2.1 e.blk (List.mem_append_left _ (List.mem_map_of_mem hkp))⟩
    simp only [tower, push, rootFull]
    split
    · by_cases hin : e ∈ (kept C (C.slot s) (tower C h)).dropLast
      · obtain ⟨u, hu, hub, huc⟩ := mem_grow (List.mem_cons_of_mem _ hin)
        exact Or.inl ⟨u, hu, hub.trans hb, by omega⟩
      · refine Or.inr ?_
        have hne := List.ne_nil_of_mem hkp
        rw [← List.dropLast_concat_getLast hne] at hkp
        rcases List.mem_append.mp hkp with h | h
        · exact (hin h).elim
        · simp only [List.mem_singleton] at h
          refine ⟨a, ?_, C.refl _⟩
          simp only [List.getLast?_eq_some_getLast hne, Option.map_some, ← h, hb]
    · obtain ⟨u, hu, hub, huc⟩ := mem_grow (List.mem_cons_of_mem _ hkp)
      exact Or.inl ⟨u, hu, hub.trans hb, by omega⟩
  · obtain ⟨h1, h2⟩ := root_push C hk hr har
    exact ⟨Or.inr h1, h2⟩

theorem kept_drop {xs h : List B} (hk : Kept C (xs ++ h)) : Kept C h := by
  induction xs with
  | nil => exact hk
  | cons x xs ih => exact ih hk.2.2

/-- **A lock binds the future.** If a tower held `a` with `k` confirmations, then every later vote
inside that lockout is on the fork of `a`. -/
theorem lock_binds {xs h : List B} {e : Entry B} (hk : Kept C (xs ++ h)) (he : e ∈ (tower C h).votes) :
    ∀ x ∈ xs, C.slot x ≤ lastLocked C e → C.le e.blk x := by
  have key : ∀ xs, Kept C (xs ++ h) → (∀ x ∈ xs, C.slot x ≤ lastLocked C e) →
      Holds C e.blk e.conf (tower C (xs ++ h)) ∧ ∀ x ∈ xs, C.le e.blk x := by
    intro xs
    induction xs with
    | nil => intro _ _; exact ⟨Or.inl ⟨e, he, rfl, Nat.le_refl _⟩, by simp⟩
    | cons s xs ih =>
      intro hk hl
      obtain ⟨hh, ha⟩ := ih hk.2.2 (fun x hx => hl x (List.mem_cons_of_mem _ hx))
      obtain ⟨h1, h2⟩ := holds_push C hk hh (hl s List.mem_cons_self)
      exact ⟨h1, fun x hx => (List.mem_cons.mp hx).elim (· ▸ h2) (ha x)⟩
  intro x hx hl
  obtain ⟨pre, post, rfl⟩ := List.append_of_mem hx
  have hk' : Kept C ((x :: post) ++ h) := by
    rw [List.append_assoc] at hk; exact kept_drop C hk
  refine (key (x :: post) hk' ?_).2 x List.mem_cons_self
  intro y hy
  rcases List.mem_cons.mp hy with rfl | hy
  · exact hl
  · exact Nat.le_trans (Nat.le_of_lt (hk'.1 y (List.mem_append_left _ hy))) hl

/-- **A root binds the future**, with no time limit. -/
theorem root_binds {xs h : List B} {r : B} (hk : Kept C (xs ++ h)) (hr : (tower C h).root = some r) :
    ∀ x ∈ xs, C.le r x := by
  have key : ∀ xs, Kept C (xs ++ h) →
      (∃ r', (tower C (xs ++ h)).root = some r' ∧ C.le r r') ∧ ∀ x ∈ xs, C.le r x := by
    intro xs
    induction xs with
    | nil => intro _; exact ⟨⟨r, hr, C.refl _⟩, by simp⟩
    | cons s xs ih =>
      intro hk
      obtain ⟨⟨r', hr', hle⟩, ha⟩ := ih hk.2.2
      obtain ⟨h1, h2⟩ := root_push C hk hr' hle
      exact ⟨h1, fun x hx => (List.mem_cons.mp hx).elim (· ▸ h2) (ha x)⟩
  exact (key xs hk).2

end CrustAfterglow.TowerFast
