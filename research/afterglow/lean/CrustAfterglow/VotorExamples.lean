import CrustAfterglow.Votor
/-!
# The bound is needed: exactly 20% faulty stake already breaks safety

Five made-up validators with equal stake. Validator 0 is faulty and notarizes both blocks of slot 1;
the four correct ones follow every rule. Both blocks end up finalized the slow way.
-/
namespace CrustAfterglow.Votor.Example

def split : Votes (Fin 5) (Fin 3) where
  voters := [0, 1, 2, 3, 4]
  stake := fun _ _ => 1
  correct := fun v => v != 0
  slot := fun b => if b = 0 then 0 else 1
  parent := fun _ => 0
  genesis := 0
  first := fun s => s == 1 || s % 4 == 0
  notar := fun v b => (b == 1 && decide (v ≤ 2)) || (b == 2 && (v == 0 || decide (3 ≤ v)))
  skip := fun _ _ => false
  notarFb := fun _ _ => false
  skipFb := fun _ _ => false
  final := fun _ s => s == 1

theorem rules : Rules split (fun _ _ => 0) where
  one_notar := by decide
  notar_not_skip := by simp [split]
  final_notar := by
    intro v s hc hf
    have hs : s = 1 := by simpa [split] using hf
    subst hs
    revert v
    simp only [Votes.CertNotar]
    decide
  final_only := by simp [split]
  notarFb_safe := by simp [split]
  skipFb_safe := by simp [split]
  notar_first := by
    intro v b _ hn _
    refine Or.inl ⟨?_, Or.inr rfl, ?_⟩
    · revert v b; decide
    · intro x h1 h2
      have : split.slot b ≤ 1 := by simp only [split]; split <;> omega
      omega
  notar_later := by decide
  table := fun _ _ => rfl

/-- Correct validators keep every rule, faulty stake is exactly 20%, and two blocks of one slot are final. -/
theorem twenty_percent_breaks_safety :
    Rules split (fun _ _ => 0) ∧ (∀ s, 5 * split.faulty s = split.tot s) ∧
      split.Finalized 1 ∧ split.Finalized 2 ∧ split.slot 1 = split.slot 2 ∧ (1 : Fin 3) ≠ 2 :=
  ⟨rules, fun _ => rfl, Or.inr (by simp only [Votes.CertFinal, Votes.CertNotar]; decide),
    Or.inr (by simp only [Votes.CertFinal, Votes.CertNotar]; decide), rfl, by decide⟩

end CrustAfterglow.Votor.Example
