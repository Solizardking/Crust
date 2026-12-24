-- Issue #108, Tier 3: the replay adapter's state handling, stated against OrderAdmission.
-- `DState` mirrors the dict/set state of `admission_replay.model_step`; `adapterStep`
-- mirrors its update rules (default (0, 0), conditional entry write, add or discard of the
-- nonce key). The code is taken from `refusal`, standing in for `admit`; Tier 1 proves
-- that link for admission.crust. Model-level only: Nat for u64, no claim about Python,
-- generated code or an ELF. Checked by appending this file to OrderAdmission.lean.

structure DState where
  accounts : List (Nat × Nat × Nat)   -- (authority, collateral, reserved)
  used : List (Nat × Nat × Nat)       -- (authority, market, nonce)

def lookup (acc : List (Nat × Nat × Nat)) (a : Nat) : Nat × Nat :=
  match acc.find? (fun e => e.1 = a) with
  | some (_, c, r) => (c, r)
  | none => (0, 0)

/-- The abstraction: an absent authority reads as (0, 0), the key list as a Bool function. -/
def abs (d : DState) : State :=
  { collateral := fun a => (lookup d.accounts a).1
    reserved := fun a => (lookup d.accounts a).2
    used := fun a m n => d.used.contains (a, m, n) }

def upsert (acc : List (Nat × Nat × Nat)) (a c r : Nat) : List (Nat × Nat × Nat) :=
  (a, c, r) :: acc.filter (fun e => e.1 ≠ a)

def codeOf (c : Cfg) (s : State) (i : Intent) : Nat :=
  match refusal c s i with
  | some k => k
  | none => 0

/-- One adapter step, rule for rule as in `model_step`. -/
def adapterStep (c : Cfg) (d : DState) (i : Intent) : DState × Nat :=
  let code := codeOf c (abs d) i
  let coll := (lookup d.accounts i.authority).1
  let res := (lookup d.accounts i.authority).2
  let newRes := if code = 0 then res + margin c i else res
  let present := d.accounts.any (fun e => e.1 = i.authority)
  let acc' := if newRes ≠ res ∨ present = true then upsert d.accounts i.authority coll newRes else d.accounts
  let key := (i.authority, i.market, i.nonce)
  let seen := d.used.contains key
  let used' := if code = 0 ∨ seen = true then (if seen then d.used else key :: d.used) else d.used.erase key
  ({ accounts := acc', used := used' }, code)

theorem lookup_upsert (acc : List (Nat × Nat × Nat)) (a c r b : Nat) :
    lookup (upsert acc a c r) b = if b = a then (c, r) else lookup acc b := by
  unfold lookup upsert
  by_cases h : b = a
  · subst h; simp
  · have hne : ¬ a = b := fun e => h e.symm
    simp only [List.find?_cons, hne, decide_false, h, ite_false]
    induction acc with
    | nil => simp
    | cons e tl ih =>
      obtain ⟨x, y, z⟩ := e
      by_cases hx : x = a
      · subst hx
        simp only [List.filter_cons, ne_eq, not_true_eq_false, decide_false, List.find?_cons, hne]
        simpa using ih
      · by_cases hxb : x = b
        · subst hxb; simp [List.filter_cons, hx]
        · simp only [List.filter_cons, ne_eq, hx, not_false_eq_true, decide_true, List.find?_cons,
            hxb, decide_false]
          simpa [List.find?_cons, hxb] using ih

theorem lookup_absent (acc : List (Nat × Nat × Nat)) (a : Nat)
    (h : acc.any (fun e => e.1 = a) = false) : lookup acc a = (0, 0) := by
  unfold lookup
  rw [List.find?_eq_none.mpr]
  intro e he hp
  have := List.any_eq_false.mp h e he
  simp_all

/-- A refusal never adds a key and never removes one: the `erase` branch is a no-op. -/
theorem adapter_refusal_keeps_used (c : Cfg) (d : DState) (i : Intent) (k : Nat)
    (hr : refusal c (abs d) i = some k) : (adapterStep c d i).1.used = d.used := by
  have hk0 : k ≠ 0 := by have := refusal_code_pos c (abs d) i k hr; omega
  by_cases hm : (i.authority, i.market, i.nonce) ∈ d.used
  · simp [adapterStep, codeOf, hr, hk0, hm]
  · simp [adapterStep, codeOf, hr, hk0, hm, List.erase_of_not_mem hm]

/-- A refusal leaves every account lookup unchanged (an entry may be rewritten, not altered). -/
theorem adapter_refusal_keeps_accounts (c : Cfg) (d : DState) (i : Intent) (k : Nat)
    (hr : refusal c (abs d) i = some k) (b : Nat) :
    lookup (adapterStep c d i).1.accounts b = lookup d.accounts b := by
  have hk0 : k ≠ 0 := by have := refusal_code_pos c (abs d) i k hr; omega
  simp only [adapterStep, codeOf, hr, hk0, ite_false, ne_eq, not_true_eq_false, false_or]
  split
  · rw [lookup_upsert]; split <;> simp_all
  · rfl

/-- On acceptance the adapter's lookups are `admit`'s: margin added on this authority only. -/
theorem adapter_accept_accounts (c : Cfg) (d : DState) (i : Intent)
    (hr : refusal c (abs d) i = none) (b : Nat) :
    lookup (adapterStep c d i).1.accounts b =
      if b = i.authority then ((lookup d.accounts b).1, (lookup d.accounts b).2 + margin c i)
      else lookup d.accounts b := by
  simp only [adapterStep, codeOf, hr, ite_true]
  split
  · rw [lookup_upsert]; split <;> simp_all
  · rename_i hcond
    simp only [not_or, ne_eq, Decidable.not_not, Bool.not_eq_true] at hcond
    split
    · subst_vars
      have h0 := lookup_absent _ _ hcond.2
      rw [h0]
      have : margin c i = 0 := by rw [h0] at hcond; simpa using hcond.1
      simp [this]
    · rfl

/-- Commutation: the adapter's dict state, read through `abs`, follows `step` exactly,
    and it returns the same code. Covers unknown authorities and refused replays. -/
theorem adapter_refines_step (c : Cfg) (d : DState) (i : Intent) :
    (adapterStep c d i).2 = (step c (abs d) i).2 ∧
    abs (adapterStep c d i).1 = (step c (abs d) i).1 := by
  cases hr : refusal c (abs d) i with
  | some k =>
    have hu := adapter_refusal_keeps_used c d i k hr
    have ha := adapter_refusal_keeps_accounts c d i k hr
    refine ⟨by simp [adapterStep, codeOf, hr, step], ?_⟩
    simp only [step, hr]
    unfold abs
    simp only [State.mk.injEq, ha, hu]
  | none =>
    have ha := adapter_accept_accounts c d i hr
    have hseen : (i.authority, i.market, i.nonce) ∉ d.used := by
      have := (accepted_conditions c (abs d) i hr).2.1
      simpa [abs] using this
    refine ⟨by simp [adapterStep, codeOf, hr, step], ?_⟩
    simp only [step, hr]
    unfold abs admit
    simp only [State.mk.injEq, ha]
    refine ⟨funext fun b => ?_, funext fun b => ?_, funext fun a => funext fun m => funext fun n => ?_⟩
    · split <;> simp_all
    · split <;> simp_all
    · simp only [adapterStep, codeOf, hr, ite_true, true_or]
      by_cases h : a = i.authority ∧ m = i.market ∧ n = i.nonce
      · obtain ⟨rfl, rfl, rfl⟩ := h; simp [hseen]
      · have hne : (a, m, n) ≠ (i.authority, i.market, i.nonce) := by
          intro e; apply h; simp only [Prod.mk.injEq] at e; exact e
        simp [hseen, h, hne]

/-- An authority with no account entry is never accepted: its free collateral is 0 and
    an accepted margin is at least 1. -/
theorem unknown_authority_refused (c : Cfg) (d : DState) (i : Intent)
    (h : d.accounts.any (fun e => e.1 = i.authority) = false) : refusal c (abs d) i ≠ none := by
  intro hn
  have hc := accepted_conditions c (abs d) i hn
  have all := firstFail_none _ hn
  have h1 := all (decide (i.size ≠ 0 ∧ i.price ≠ 0 ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000), 1) (by simp [checks])
  simp only [decide_eq_true_eq] at h1
  have hm : 0 < margin c i := by
    unfold margin notional
    have : 0 < i.size * i.price * c.imrBps :=
      Nat.mul_pos (Nat.mul_pos (Nat.pos_of_ne_zero h1.1) (Nat.pos_of_ne_zero h1.2.1)) h1.2.2.1
    omega
  have hz := hc.2.2.2
  simp only [abs, lookup_absent _ _ h] at hz
  omega

#print axioms adapter_refines_step
#print axioms adapter_refusal_keeps_used
#print axioms adapter_refusal_keeps_accounts
#print axioms adapter_accept_accounts
#print axioms unknown_authority_refused
