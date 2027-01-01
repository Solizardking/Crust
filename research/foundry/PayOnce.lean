/-! The invoice fund of `examples/programs/pay_once.crust`, as a model about numbers, and what holds after every run of it.

The model is written by hand from the source. That the compiled program does the same is **not** a theorem here: `golden.py`
runs both on the same calls and compares them. The rules of the program itself are proved on its bytes by Z3, a different tool. -/
namespace Foundry.PayOnce

/-- What an invoice's mark costs the owner, in lamports: Solana's reserve for an empty account. -/
def markCost : Nat := 890880
def tooLarge : Nat := 2 ^ 64

structure Payment where
  by_ : Nat
  to : Nat
  invoice : Nat
  amount : Nat
  deriving Repr, DecidableEq

structure State where
  owner : Option Nat := none        -- none: the fund is not open yet
  paid : Nat := 0                   -- the field of the program
  free : Nat := 0                   -- lamports of the fund above what it must keep
  put : Nat := 0                    -- only for the theorems: everything that was deposited
  done : List Payment := []         -- only for the theorems, newest first. The chain keeps a mark for each invoice
  wallet : Nat → Nat

inductive Call where
  | open_ (who : Nat) (signed : Bool)
  | deposit (who amount : Nat) (signed : Bool)
  | pay (who to invoice amount : Nat) (signed : Bool)
  deriving Repr

def give (w : Nat → Nat) (who more : Nat) : Nat → Nat := fun p => if p = who then w p + more else w p
def take (w : Nat → Nat) (who less : Nat) : Nat → Nat := fun p => if p = who then w p - less else w p

/-- Zero, or the first reason why the fund does not pay. -/
def against (s : State) (who to invoice amount : Nat) (signed : Bool) : Nat :=
  if who = to then 2
  else if !signed || s.owner.isNone then 1
  else if s.owner ≠ some who then 3
  else if amount = 0 then 4
  else if s.done.any (·.invoice = invoice) then 5
  else if s.wallet who < markCost then 8
  else if s.free < amount then 6
  else if tooLarge ≤ s.paid + amount then 7
  else 0

def step (s : State) : Call → State × Nat
  | .open_ who signed =>
    if !signed || s.owner.isSome then (s, 1) else ({ s with owner := some who }, 0)
  | .deposit who amount signed =>
    if !signed || s.owner.isNone then (s, 1)
    else if s.wallet who < amount then (s, 8)
    else ({ s with free := s.free + amount, put := s.put + amount, wallet := take s.wallet who amount }, 0)
  | .pay who to invoice amount signed =>
    match against s who to invoice amount signed with
    | 0 => ({ s with paid := s.paid + amount, free := s.free - amount, done := ⟨who, to, invoice, amount⟩ :: s.done,
                     wallet := give (take s.wallet who markCost) to amount }, 0)
    | n => (s, n)

def run (s : State) : List Call → State
  | [] => s
  | c :: rest => run (step s c).1 rest

def total (done : List Payment) : Nat := (done.map (·.amount)).sum

structure Good (s : State) : Prop where
  once : (s.done.map (·.invoice)).Nodup
  sum : s.paid = total s.done
  money : s.free + s.paid = s.put
  asked : ∀ d ∈ s.done, s.owner = some d.by_

theorem against_zero {s : State} {who to invoice amount : Nat} {signed : Bool} (h : against s who to invoice amount signed = 0) :
    s.owner = some who ∧ 0 < amount ∧ invoice ∉ s.done.map (·.invoice) ∧ amount ≤ s.free ∧ who ≠ to ∧ signed = true := by
  unfold against at h
  split at h
  · cases h
  rename_i a; split at h
  · cases h
  rename_i b; split at h
  · cases h
  rename_i c; split at h
  · cases h
  rename_i d; split at h
  · cases h
  rename_i e; split at h
  · cases h
  split at h
  · cases h
  rename_i g
  refine ⟨Decidable.of_not_not c, by omega, ?_, by omega, a, ?_⟩
  · intro m; obtain ⟨x, hx, hi⟩ := List.mem_map.1 m; exact e (List.any_eq_true.2 ⟨x, hx, by simpa using hi⟩)
  · cases signed <;> simp_all

theorem good_step (s : State) (c : Call) (g : Good s) : Good (step s c).1 := by
  cases c with
  | open_ who signed =>
    simp only [step]
    split
    · exact g
    · rename_i h
      have none_ : s.owner = none := by cases o : s.owner <;> simp_all
      refine ⟨g.once, g.sum, g.money, fun d hd => ?_⟩
      have := g.asked d hd; simp [none_] at this
  | deposit who amount signed =>
    simp only [step]
    split
    · exact g
    · split
      · exact g
      · exact ⟨g.once, g.sum, by have := g.money; simp only; omega, g.asked⟩
  | pay who to invoice amount signed =>
    simp only [step]
    split
    · rename_i h
      obtain ⟨owner, _, fresh, enough, _, _⟩ := against_zero h
      refine ⟨?_, ?_, ?_, ?_⟩
      · simpa only [List.map_cons, List.nodup_cons] using ⟨fresh, g.once⟩
      · have := g.sum; simp only [total, List.map_cons, List.sum_cons] at this ⊢; omega
      · have := g.money; simp only; omega
      · intro d hd
        rcases List.mem_cons.1 hd with a | a
        · subst a; exact owner
        · exact g.asked d a
    · exact g

/-- Everything below holds after every run, whoever calls what in whatever order. -/
theorem always (wallet : Nat → Nat) (calls : List Call) : Good (run { wallet } calls) := by
  have all : ∀ (calls : List Call) (s : State), Good s → Good (run s calls) := by
    intro calls
    induction calls with
    | nil => intro s g; exact g
    | cons c rest ih => intro s g; exact ih _ (good_step s c g)
  exact all calls _ ⟨by simp, by simp [total], rfl, by simp⟩

/-- No invoice is ever paid twice. -/
theorem no_invoice_twice (wallet : Nat → Nat) (calls : List Call) : ((run { wallet } calls).done.map (·.invoice)).Nodup :=
  (always wallet calls).once

/-- The field `paid` is the sum of all payments. -/
theorem paid_is_the_sum (wallet : Nat → Nat) (calls : List Call) : (run { wallet } calls).paid = total (run { wallet } calls).done :=
  (always wallet calls).sum

/-- What was deposited is paid out or still there. Nothing is lost and nothing is made up. -/
theorem nothing_is_lost (wallet : Nat → Nat) (calls : List Call) :
    (run { wallet } calls).free + (run { wallet } calls).paid = (run { wallet } calls).put := (always wallet calls).money

/-- Every payment was asked for by the owner. -/
theorem only_the_owner_pays (wallet : Nat → Nat) (calls : List Call) :
    ∀ d ∈ (run { wallet } calls).done, (run { wallet } calls).owner = some d.by_ := (always wallet calls).asked

theorem refusal_changes_nothing (s : State) (c : Call) (h : (step s c).2 ≠ 0) : (step s c).1 = s := by
  cases c <;> simp only [step] at h ⊢ <;> split at h <;> simp_all
  all_goals (repeat' split) <;> simp_all

/-- The owner never changes once the fund is open. -/
theorem owner_stays (s : State) (c : Call) (who : Nat) (h : s.owner = some who) : (step s c).1.owner = some who := by
  cases c <;> simp only [step] <;> split <;> (try split) <;> simp_all

/-- A paid invoice is refused, whoever asks and for whatever amount. -/
theorem a_paid_invoice_is_refused (s : State) (who to invoice amount : Nat) (signed : Bool) (h : invoice ∈ s.done.map (·.invoice)) :
    (step s (.pay who to invoice amount signed)).2 ≠ 0 := by
  simp only [step]
  split
  · rename_i z; exact fun _ => (against_zero z).2.2.1 h
  · rename_i n z; exact fun e => z e

-- One small story, so that the theorems are not about nothing.
def story : List Call := [.open_ 0 true, .deposit 0 500 true, .pay 0 1 7 200 true, .pay 0 1 7 200 true, .pay 2 3 8 100 true, .pay 0 1 8 300 true]
theorem the_story : (run { wallet := fun _ => 10000000 } story).done.map (fun d => (d.invoice, d.amount)) = [(8, 300), (7, 200)] ∧
    (run { wallet := fun _ => 10000000 } story).free = 0 ∧ (run { wallet := fun _ => 10000000 } story).paid = 500 := by decide +kernel

#print axioms no_invoice_twice
#print axioms paid_is_the_sum
#print axioms nothing_is_lost
#print axioms only_the_owner_pays
#print axioms refusal_changes_nothing
#print axioms owner_stays
#print axioms a_paid_invoice_is_refused
#print axioms the_story

end Foundry.PayOnce
