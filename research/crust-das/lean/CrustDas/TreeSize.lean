/-!
# The size of the tree follows from the path of its last leaf

The root of a sorted tree does not commit to its size, and in a level with an odd count the last node is
hashed with itself. `verify_inclusion` therefore refuses a sibling that equals the running hash unless the
claimed size says that the node is the last of an odd level, and the other way round.

`last_leaf_fixes_size`: with that rule, a path that is accepted as leaf `n - 1` of a tree of size `n` is
the path of the last leaf, and the tree has `n` leaves. Hash assumptions are explicit hypotheses: `node` is
injective, and a leaf is never a node (the two have their own domain prefix). This is about the rule, not
about the Python code that carries it out.
-/

namespace CrustDas.TreeSize

variable {H : Type} (node : H → H → H)

/-- The next level: pairs, and a last single node with itself. -/
def up : List H → List H
  | [] => []
  | [a] => [node a a]
  | a :: b :: rest => node a b :: up rest

/-- `r` is the root of the tree with `height` levels above the leaves `xs`. -/
def IsRoot : Nat → List H → H → Prop
  | 0, xs, r => xs = [r]
  | height + 1, xs, r => 1 < xs.length ∧ IsRoot height (up node xs) r

/-- What the verifier accepts for running hash `cur` at place `i` of a level that is claimed to have `n` nodes. -/
def Accepts : H → Nat → Nat → List H → H → Prop
  | cur, i, n, [], r => i = 0 ∧ n = 1 ∧ cur = r
  | cur, i, n, sib :: rest, r =>
    i < n ∧ (sib = cur ↔ i % 2 = 0 ∧ i + 1 = n) ∧
      Accepts (if i % 2 = 0 then node cur sib else node sib cur) (i / 2) ((n + 1) / 2) rest r

theorem up_length (xs : List H) : (up node xs).length = (xs.length + 1) / 2 := by
  match xs with
  | [] => simp [up]
  | [_] => simp [up]
  | a :: b :: rest =>
    have ih := up_length rest
    simp only [up, List.length_cons, ih]
    omega

theorem up_get (xs : List H) (j : Nat) (y : H) (h : (up node xs)[j]? = some y) :
    ∃ a, xs[2 * j]? = some a ∧
      ((∃ b, xs[2 * j + 1]? = some b ∧ y = node a b) ∨ (xs[2 * j + 1]? = none ∧ y = node a a)) := by
  match xs, j with
  | [], _ => simp [up] at h
  | [a], 0 => exact ⟨a, by simp, .inr ⟨by simp, by simpa [up] using h.symm⟩⟩
  | [a], j + 1 => simp [up] at h
  | a :: b :: rest, 0 => exact ⟨a, by simp, .inl ⟨b, by simp, by simpa [up] using h.symm⟩⟩
  | a :: b :: rest, j + 1 =>
    have := up_get rest j y (by simpa [up] using h)
    simpa [Nat.mul_add] using this

theorem mem_up (xs : List H) (y : H) (h : y ∈ up node xs) : ∃ a ∈ xs, ∃ b ∈ xs, y = node a b := by
  match xs with
  | [] => simp [up] at h
  | [a] => exact ⟨a, by simp, a, by simp, by simpa [up] using h⟩
  | a :: b :: rest =>
    simp only [up, List.mem_cons] at h
    rcases h with rfl | h
    · exact ⟨a, by simp, b, by simp, rfl⟩
    · obtain ⟨c, hc, d, hd, e⟩ := mem_up rest y h
      exact ⟨c, by simp [hc], d, by simp [hd], e⟩

variable (inj : ∀ a b c d, node a b = node c d → a = c ∧ b = d)
include inj

theorem up_nodup (xs : List H) (h : xs.Nodup) : (up node xs).Nodup := by
  match xs with
  | [] => simp [up]
  | [a] => simp [up]
  | a :: b :: rest =>
    simp only [List.nodup_cons, List.mem_cons, not_or] at h
    simp only [up, List.nodup_cons]
    refine ⟨fun hm => ?_, up_nodup rest h.2.2⟩
    obtain ⟨c, hc, d, _, e⟩ := mem_up node rest _ hm
    exact h.1.2 ((inj _ _ _ _ e).1 ▸ hc)

theorem accepted_place (sibs : List H) (xs : List H) (cur r : H) (i n : Nat) (distinct : xs.Nodup)
    (root : IsRoot node sibs.length xs r) (ok : Accepts node cur i n sibs r) :
    xs[i]? = some cur ∧ (i + 1 = n → xs.length = n) := by
  induction sibs generalizing xs cur i n with
  | nil =>
    obtain ⟨rfl, rfl, rfl⟩ := ok
    simp only [List.length_nil, IsRoot] at root
    subst root
    simp
  | cons sib rest ih =>
    obtain ⟨hin, hsame, ok⟩ := ok
    obtain ⟨hlen, root⟩ := root
    obtain ⟨hget, hsize⟩ := ih (up node xs) _ _ _ (up_nodup node inj xs distinct) root ok
    obtain ⟨a, ha, hb⟩ := up_get node xs _ _ hget
    rw [up_length] at hsize
    have hal : 2 * (i / 2) < xs.length := by
      rcases Nat.lt_or_ge (2 * (i / 2)) xs.length with h | h
      · exact h
      · simp [h] at ha
    by_cases even : i % 2 = 0
    · have hi : 2 * (i / 2) = i := by omega
      rw [ite_eq_left even] at hb
      rw [hi] at ha hb hal
      rcases hb with ⟨b, hb, e⟩ | ⟨hb, e⟩
      · obtain ⟨rfl, rfl⟩ := inj _ _ _ _ e
        refine ⟨ha, fun hlast => ?_⟩
        have hs := hsame.2 ⟨even, hlast⟩
        rw [hs] at hb
        have := (List.Nodup.getElem?_inj hal distinct).1 (ha.trans hb.symm)
        omega
      · obtain ⟨rfl, _⟩ := inj _ _ _ _ e
        refine ⟨ha, fun hlast => ?_⟩
        have : xs.length ≤ i + 1 := by simpa using hb
        omega
    · have hi : 2 * (i / 2) + 1 = i := by omega
      rw [ite_eq_right even] at hb
      rw [hi] at hb
      rcases hb with ⟨b, hb, e⟩ | ⟨_, e⟩
      · obtain ⟨rfl, rfl⟩ := inj _ _ _ _ e
        refine ⟨hb, fun hlast => ?_⟩
        have hbl : i < xs.length := by
          rcases Nat.lt_or_ge i xs.length with h | h
          · exact h
          · simp [h] at hb
        have := hsize (by omega)
        omega
      · obtain ⟨h1, h2⟩ := inj _ _ _ _ e
        exact absurd (hsame.1 (h1.trans h2.symm)).1 even

/-- `level k x`: `x` has exactly `k` complete levels of nodes under it, down to leaves. -/
def Level : Nat → H → Prop
  | 0, x => ∀ a b, x ≠ node a b
  | k + 1, x => ∃ a b, x = node a b ∧ Level k a ∧ Level k b

omit inj in
theorem root_level (height k : Nat) (xs : List H) (r : H) (hx : ∀ x ∈ xs, Level node k x)
    (root : IsRoot node height xs r) : Level node (k + height) r := by
  induction height generalizing k xs with
  | zero => subst root; exact hx r (by simp)
  | succ height ih =>
    have := ih (k + 1) (up node xs) (fun y hy => by
      obtain ⟨a, ha, b, hb, e⟩ := mem_up node xs y hy
      exact ⟨a, b, e, hx a ha, hx b hb⟩) root.2
    rwa [Nat.add_right_comm] at this

theorem path_level (sibs : List H) (cur r : H) (i n total : Nat) (hr : Level node total r)
    (ok : Accepts node cur i n sibs r) : ∃ k, total = k + sibs.length ∧ Level node k cur := by
  induction sibs generalizing cur i n with
  | nil => obtain ⟨_, _, rfl⟩ := ok; exact ⟨total, rfl, hr⟩
  | cons sib rest ih =>
    obtain ⟨k, hk, hl⟩ := ih _ _ _ ok.2.2
    cases k with
    | zero => split at hl <;> exact absurd rfl (hl _ _)
    | succ k =>
      obtain ⟨a, b, e, ha, hb⟩ := hl
      refine ⟨k, by simp only [List.length_cons]; omega, ?_⟩
      split at e
      · exact (inj _ _ _ _ e).1 ▸ ha
      · exact (inj _ _ _ _ e).2 ▸ hb

/-- A leaf that is accepted at place `i` stands there; accepted at the last place, it fixes the size. -/
theorem last_leaf_fixes_size (height : Nat) (xs sibs : List H) (cur r : H) (i n : Nat) (distinct : xs.Nodup)
    (leaves : ∀ x ∈ xs, ∀ a b, x ≠ node a b) (leaf : ∀ a b, cur ≠ node a b)
    (root : IsRoot node height xs r) (ok : Accepts node cur i n sibs r) :
    xs[i]? = some cur ∧ (i + 1 = n → xs.length = n) := by
  have hr := root_level node height 0 xs r leaves root
  obtain ⟨k, hk, hl⟩ := path_level node inj sibs cur r i n _ hr ok
  cases k with
  | zero =>
    have : height = sibs.length := by omega
    subst this
    exact accepted_place node inj sibs xs cur r i n distinct root ok
  | succ k => obtain ⟨a, b, e, _⟩ := hl; exact absurd e (leaf a b)

/-- So a claimed size that is not the real one is refused for the leaf it calls the last. -/
theorem wrong_size_refused (height : Nat) (xs sibs : List H) (cur r : H) (n : Nat) (distinct : xs.Nodup)
    (leaves : ∀ x ∈ xs, ∀ a b, x ≠ node a b) (leaf : ∀ a b, cur ≠ node a b)
    (root : IsRoot node height xs r) (wrong : xs.length ≠ n + 1) : ¬ Accepts node cur n (n + 1) sibs r :=
  fun ok => wrong ((last_leaf_fixes_size node inj height xs sibs cur r n (n + 1) distinct leaves leaf root ok).2 rfl)

end CrustDas.TreeSize
