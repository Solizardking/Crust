import TowerFast.Safety
/-!
# The limit is real

A small made-up network, not a cluster. `attack_past_the_bound` is a run in which every correct
validator keeps both rules and two conflicting blocks are confirmed with two thirds each. The faulty
stake is 142 of 3,000 (4.73%); `today_no_conflict` covers up to 140. So the bound of the theorem can
not be raised by more than rounding, and the run also shows that the premises can all hold at once.
-/
namespace CrustAfterglow.TowerFast.Demo
open CrustAfterglow

/-- A block is its path, newest first. Each entry is (skipped slots, id). -/
abbrev Path := List (Nat × Nat)
def slotOf : Path → Nat
  | [] => 0
  | (gap, _) :: p => slotOf p + gap + 1

theorem slot_append (a b : Path) : slotOf b + a.length ≤ slotOf (a ++ b) := by
  induction a with
  | nil => simp
  | cons x a ih => simp only [List.cons_append, slotOf, List.length_cons]; omega

/-- Every block tree with rising slots is a set of such paths. -/
def tree : Tree Path where
  slot := slotOf
  le a b := a <:+ b
  refl := List.suffix_refl
  trans := List.IsSuffix.trans
  strict := by
    rintro a b ⟨c, rfl⟩
    cases c with
    | nil => exact Or.inl rfl
    | cons x c =>
      have := slot_append (x :: c) a
      simp only [List.length_cons] at this
      exact Or.inr (by omega)
  chain := by
    intro a b c ha hb
    rcases Nat.le_total a.length b.length with h | h
    · exact Or.inl (List.suffix_of_suffix_length_le ha hb h)
    · exact Or.inr (List.suffix_of_suffix_length_le hb ha h)

instance (p q : Path) : Decidable (tree.le p q) := inferInstanceAs (Decidable (p <:+ q))
instance (w t : Nat) : Decidable (TwoThirds w t) := inferInstanceAs (Decidable (_ < _))
instance (w t : Nat) : Decidable (Fast80 w t) := inferInstanceAs (Decidable (_ ≤ _))

inductive Who where
  | a | c | bad
deriving DecidableEq, Repr

/-- `a` and `c` stand for all correct validators on each side of a partition. -/
def net (a c bad : Nat) : Net Who Path where
  tree := tree
  voters := [.a, .c, .bad]
  stake := fun | .a => a | .c => c | .bad => bad
  correct := fun | .bad => false | _ => true

def x : Path := [(0, 1)]          -- slot 1
def y : Path := [(1, 2)]          -- slot 2, other fork
def z : Path := [(1, 3), (1, 2)]  -- slot 4, child of `y`

/-- `a` and the faulty stake confirm `x`. `c`, cut off, votes `y`, and so does the faulty stake.
Then `a` sees that, its lockout on `x` has run out, and it moves to `z`. -/
def log : Log Who Path := [(.bad, z), (.a, z), (.bad, y), (.c, y), (.bad, x), (.a, x)]

theorem attack_run : Run (net 1859 999 142) Switch38 log := by
  refine ⟨by simp [net], fun _ => ?_, by simp [net], fun _ => ?_, by simp [net], fun _ => ?_, trivial⟩
  · refine ⟨by simp [own, net, tree, slotOf, x, z], ?_, ?_⟩
    · simp [OnFork, spine, kept, tower, push, rootFull, own, net, grow, Tower.maxDepth, Tower.maxSlot, expired,
        lastLocked, tree, slotOf, x, z]
    · intro l hl
      simp only [own, List.filter, List.map, reduceCtorEq, decide_false, decide_true, List.head?_cons,
        Option.some.injEq] at hl
      subst hl
      refine Or.inr ⟨fun v => decide (v ≠ .a), by simp [Switch38, weight, T, net, total, wt], ?_⟩
      intro p _ hp hcp
      cases p with
      | a => simp at hp
      | bad => simp [net] at hcp
      | c =>
        refine ⟨[(.c, y), (.bad, x), (.a, x)], ⟨[(.bad, y)], rfl⟩, y, ⟨show ¬ tree.le x y by decide, [], ?_⟩,
          Or.inr ⟨by simp [own], by decide⟩⟩
        refine ⟨List.nil_suffix, List.nil_suffix, List.nil_suffix, ?_⟩
        intro q hq hq'
        have h1 : q = [] ∨ q = y := by
          have : q <:+ y := hq
          simpa [y, List.suffix_cons_iff, or_comm] using this
        have h2 : q = [] ∨ q = x := by
          have : q <:+ x := hq'
          simpa [x, List.suffix_cons_iff, or_comm] using this
        rcases h1 with rfl | rfl
        · exact List.suffix_refl _
        · exact absurd h2 (by decide)
  all_goals simp [Allowed, own, OnFork, spine, kept, tower]

/-- **Past the bound it breaks**: two conflicting blocks, both confirmed. -/
theorem attack_past_the_bound :
    Run (net 1859 999 142) Switch38 log ∧
    Confirmed (net 1859 999 142) TwoThirds log x ∧ Confirmed (net 1859 999 142) TwoThirds log z ∧
    ¬ tree.le x z ∧ ¬ tree.le z x :=
  ⟨attack_run, show TwoThirds _ _ by decide +kernel, show TwoThirds _ _ by decide +kernel, by decide, by decide⟩

/-- In the same run no block has a fast certificate: 80% was never reached. -/
theorem fast_not_fooled : ∀ b ∈ [x, y, z], ¬ Confirmed (net 1859 999 142) Fast80 log b :=
  show ∀ b ∈ [x, y, z], ¬ Fast80 (weight _ (votedFor log b)) _ by decide +kernel

/-- A run where the fast path does finish: 82% correct stake, 18% silent. -/
theorem fast_happens :
    Run (net 820 0 180) Switch38 [(.a, x)] ∧ Confirmed (net 820 0 180) Fast80 [(.a, x)] x ∧
    100 * F (net 820 0 180) ≤ 18 * T (net 820 0 180) :=
  ⟨⟨fun _ => by simp [Allowed, own, OnFork, spine, kept, tower], trivial⟩,
    show Fast80 _ _ by decide +kernel, by decide +kernel⟩

end CrustAfterglow.TowerFast.Demo
