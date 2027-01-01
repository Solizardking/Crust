import X402Settlement
import PaymentPolicy

/-!
# Crust402: spending permission, payment, receipt, delivery

A model of whole runs. One payer, one permission, any number of quotes, payments and deliveries, in any order.
It joins two models that were here before and adds no second version of them:

* `X402Settlement.recordPayment` decides if a payment fits its quote, and uses each quote and each transfer once.
* `PaymentPolicy.settle` moves the money and lowers what the permission has left.

Names, assets and digests are plain numbers. The model checks no signature, reads no chain and knows no program.
-/

namespace Crust.Crust402

open Crust.X402Settlement

/-- What a service asks for. -/
structure Quote where
  id : Nat
  service : Nat
  asset : Nat
  amount : Nat
  resource : Nat
  expires : Nat
deriving DecidableEq, Repr

/-- What the payer allows, before any payment. How much in total is `remaining` in the money. -/
structure Permission where
  service : Nat
  asset : Nat
  most : Nat
  expires : Nat
deriving DecidableEq, Repr

structure Request where
  quote : Quote
  payTo : Nat
  asset : Nat
  paid : Nat
  transfer : Nat
  now : Nat
  agreed : Bool
deriving DecidableEq, Repr

structure Receipt where
  quote : Quote
  paid : Nat
  transfer : Nat
  time : Nat
deriving DecidableEq, Repr

structure State where
  money : Payment.State
  ledger : Ledger
  receipts : List Receipt
  delivered : List Quote

def binding (r : Request) : X402Settlement.Payment :=
  { paid := r.paid, required := r.quote.amount, mint := r.asset, requiredMint := r.quote.asset,
    payTo := r.payTo, requiredPayTo := r.quote.service, nonce := r.quote.id, signatureHash := r.transfer }

/-- Why a payment is refused, or 0. The first reason counts. -/
def why (p : Permission) (s : State) (r : Request) : Nat :=
  if r.agreed = false then 1
  else if p.expires ≤ r.now then 2
  else if r.quote.expires ≤ r.now then 3
  else if r.quote.service ≠ p.service ∨ r.payTo ≠ r.quote.service then 4
  else if r.quote.asset ≠ p.asset ∨ r.asset ≠ r.quote.asset then 5
  else if r.quote.amount = 0 then 6
  else if r.paid ≠ r.quote.amount then 7
  else if p.most < r.paid then 8
  else if r.quote.id ∈ s.ledger.usedNonces ∨ r.transfer ∈ s.ledger.usedHashes then 9
  else if s.money.remaining < r.paid then 10
  else if s.money.source < r.paid then 11
  else if U64_BOUND ≤ s.money.destination + r.paid ∨ U64_BOUND ≤ s.money.nonce + 1 then 12
  else 0

/-- Why a delivery is refused, or 0. The receipt must be for this very quote, with every field the same. -/
def whyNot (s : State) (q : Quote) : Nat :=
  if q ∉ s.receipts.map (·.quote) then 13 else if q ∈ s.delivered then 14 else 0

inductive Event where
  | pay (r : Request)
  | deliver (q : Quote)

def after (s : State) (r : Request) : State :=
  { s with money := Payment.settle s.money r.paid true true
           ledger := consume s.ledger r.quote.id r.transfer
           receipts := ⟨r.quote, r.paid, r.transfer, r.now⟩ :: s.receipts }

/-- One event. The number is the reason, and with a reason nothing changes. -/
def step (p : Permission) (s : State) : Event → State × Nat
  | .pay r => if why p s r = 0 then (after s r, 0) else (s, why p s r)
  | .deliver q => if whyNot s q = 0 then ({ s with delivered := q :: s.delivered }, 0) else (s, whyNot s q)

def run (p : Permission) (s : State) : List Event → State
  | [] => s
  | e :: more => run p (step p s e).1 more

def start (source destination allowance : Nat) : State :=
  ⟨⟨source, destination, allowance, 0⟩, ⟨[], []⟩, [], []⟩

def total (receipts : List Receipt) : Nat := (receipts.map (·.paid)).sum

/-- Everything that an accepted payment had to satisfy. -/
theorem accepted (p : Permission) (s : State) (r : Request) (h : why p s r = 0) :
    r.agreed = true ∧ r.now < p.expires ∧ r.now < r.quote.expires ∧ r.quote.service = p.service ∧
    r.payTo = r.quote.service ∧ r.quote.asset = p.asset ∧ r.asset = r.quote.asset ∧ 0 < r.quote.amount ∧
    r.paid = r.quote.amount ∧ r.paid ≤ p.most ∧ r.quote.id ∉ s.ledger.usedNonces ∧
    r.transfer ∉ s.ledger.usedHashes ∧ r.paid ≤ s.money.remaining ∧ r.paid ≤ s.money.source ∧
    s.money.destination + r.paid < U64_BOUND ∧ s.money.nonce + 1 < U64_BOUND := by
  unfold why at h
  by_cases h1 : r.agreed = false
  · rw [ite_eq_left h1] at h; exact absurd h (by decide)
  rw [ite_eq_right h1] at h
  by_cases h2 : p.expires ≤ r.now
  · rw [ite_eq_left h2] at h; exact absurd h (by decide)
  rw [ite_eq_right h2] at h
  by_cases h3 : r.quote.expires ≤ r.now
  · rw [ite_eq_left h3] at h; exact absurd h (by decide)
  rw [ite_eq_right h3] at h
  by_cases h4 : r.quote.service ≠ p.service ∨ r.payTo ≠ r.quote.service
  · rw [ite_eq_left h4] at h; exact absurd h (by decide)
  rw [ite_eq_right h4] at h
  by_cases h5 : r.quote.asset ≠ p.asset ∨ r.asset ≠ r.quote.asset
  · rw [ite_eq_left h5] at h; exact absurd h (by decide)
  rw [ite_eq_right h5] at h
  by_cases h6 : r.quote.amount = 0
  · rw [ite_eq_left h6] at h; exact absurd h (by decide)
  rw [ite_eq_right h6] at h
  by_cases h7 : r.paid ≠ r.quote.amount
  · rw [ite_eq_left h7] at h; exact absurd h (by decide)
  rw [ite_eq_right h7] at h
  by_cases h8 : p.most < r.paid
  · rw [ite_eq_left h8] at h; exact absurd h (by decide)
  rw [ite_eq_right h8] at h
  by_cases h9 : r.quote.id ∈ s.ledger.usedNonces ∨ r.transfer ∈ s.ledger.usedHashes
  · rw [ite_eq_left h9] at h; exact absurd h (by decide)
  rw [ite_eq_right h9] at h
  by_cases h10 : s.money.remaining < r.paid
  · rw [ite_eq_left h10] at h; exact absurd h (by decide)
  rw [ite_eq_right h10] at h
  by_cases h11 : s.money.source < r.paid
  · rw [ite_eq_left h11] at h; exact absurd h (by decide)
  rw [ite_eq_right h11] at h
  by_cases h12 : U64_BOUND ≤ s.money.destination + r.paid ∨ U64_BOUND ≤ s.money.nonce + 1
  · rw [ite_eq_left h12] at h; exact absurd h (by decide)
  simp only [ne_eq, not_or, Decidable.not_not] at h4 h5 h7 h9
  refine ⟨by simpa using h1, by omega, by omega, h4.1, h4.2, h5.1, h5.2, by omega, h7, by omega, h9.1, h9.2, by omega, by omega, by omega, by omega⟩

/-- The older settlement model takes exactly the payments that are accepted here, and keeps the same ledger. -/
theorem settlement_model_agrees (p : Permission) (s : State) (r : Request) (h : why p s r = 0) :
    recordPayment (binding r) s.ledger = some (after s r).ledger := by
  obtain ⟨_, _, _, _, to, _, asset, some, exact, _, id, transfer, _⟩ := accepted p s r h
  simp [recordPayment, binding, unused, after, to, asset, some, exact, id, transfer]

/-- The older policy model really moves the money then, and does not refuse. -/
theorem money_after (p : Permission) (s : State) (r : Request) (h : why p s r = 0) :
    (after s r).money = ⟨s.money.source - r.paid, s.money.destination + r.paid, s.money.remaining - r.paid, s.money.nonce + 1⟩ := by
  obtain ⟨_, _, _, _, _, _, _, some, exact, _, _, _, left, have_, fits, count⟩ := accepted p s r h
  have positive : 0 < r.paid := by omega
  have fits' : s.money.destination + r.paid < 2 ^ 64 := fits
  have count' : s.money.nonce + 1 < 2 ^ 64 := count
  simp only [after, Payment.settle, positive, left, have_, fits', count', and_self, ite_true]

/-- What the permission says about one receipt. -/
def Allowed (p : Permission) (x : Receipt) : Prop :=
  x.quote.service = p.service ∧ x.quote.asset = p.asset ∧ x.paid = x.quote.amount ∧ 0 < x.paid ∧ x.paid ≤ p.most ∧
  x.time < x.quote.expires ∧ x.time < p.expires

/-- What holds after every run. -/
structure Good (p : Permission) (source destination allowance : Nat) (s : State) : Prop where
  payer : s.money.source + total s.receipts = source
  service : s.money.destination = destination + total s.receipts
  left : s.money.remaining + total s.receipts = allowance
  allowed : ∀ x ∈ s.receipts, Allowed p x
  once : (s.receipts.map (·.quote.id)).Nodup
  known : ∀ x ∈ s.receipts, x.quote.id ∈ s.ledger.usedNonces
  paid : ∀ q ∈ s.delivered, q ∈ s.receipts.map (·.quote)
  deliveredOnce : s.delivered.Nodup

theorem step_pay (p : Permission) (s : State) (r : Request) (h : why p s r = 0) : step p s (.pay r) = (after s r, 0) := by
  simp [step, h]

theorem step_deliver (p : Permission) (s : State) (q : Quote) (h : whyNot s q = 0) :
    step p s (.deliver q) = ({ s with delivered := q :: s.delivered }, 0) := by
  simp [step, h]

/-- A refusal changes nothing. -/
theorem refusal_changes_nothing (p : Permission) (s : State) (e : Event) (h : (step p s e).2 ≠ 0) : (step p s e).1 = s := by
  cases e with
  | pay r =>
    by_cases k : why p s r = 0
    · exact absurd (by rw [step_pay p s r k]) h
    · simp [step, k]
  | deliver q =>
    by_cases k : whyNot s q = 0
    · exact absurd (by rw [step_deliver p s q k]) h
    · simp [step, k]

theorem good_start (p : Permission) (source destination allowance : Nat) :
    Good p source destination allowance (start source destination allowance) := by
  constructor <;> simp [start, total]

theorem good_step (p : Permission) (a b c : Nat) (s : State) (e : Event) (g : Good p a b c s) :
    Good p a b c (step p s e).1 := by
  cases e with
  | pay r =>
    by_cases h : why p s r = 0
    · obtain ⟨_, now, soon, service, _, asset, _, some, exact, most, id, _, left, have_, _, _⟩ := accepted p s r h
      have money := money_after p s r h
      have sum : total (after s r).receipts = r.paid + total s.receipts := by simp [after, total]
      obtain ⟨g1, g2, g3, g4, g5, g6, g7, g8⟩ := g
      rw [step_pay p s r h]
      refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, g8⟩
      · show (after s r).money.source + total (after s r).receipts = a
        rw [sum, money]; show s.money.source - r.paid + (r.paid + total s.receipts) = a; omega
      · show (after s r).money.destination = b + total (after s r).receipts
        rw [sum, money]; show s.money.destination + r.paid = b + (r.paid + total s.receipts); omega
      · show (after s r).money.remaining + total (after s r).receipts = c
        rw [sum, money]; show s.money.remaining - r.paid + (r.paid + total s.receipts) = c; omega
      · intro x hx
        rcases List.mem_cons.mp hx with rfl | hx
        · exact ⟨service, asset, exact, by show 0 < r.paid; omega, most, soon, now⟩
        · exact g4 x hx
      · show (r.quote.id :: s.receipts.map (·.quote.id)).Nodup
        refine List.nodup_cons.mpr ⟨?_, g5⟩
        intro old
        obtain ⟨x, hx, same⟩ := List.mem_map.mp old
        exact id (same ▸ g6 x hx)
      · intro x hx
        show x.quote.id ∈ r.quote.id :: s.ledger.usedNonces
        rcases List.mem_cons.mp hx with rfl | hx
        · exact List.mem_cons_self
        · exact List.mem_cons_of_mem _ (g6 x hx)
      · intro q hq
        exact List.mem_cons_of_mem _ (g7 q hq)
    · simpa [step, h] using g
  | deliver q =>
    by_cases h : whyNot s q = 0
    · rw [step_deliver p s q h]
      have both : q ∈ s.receipts.map (·.quote) ∧ q ∉ s.delivered := by
        unfold whyNot at h
        by_cases h1 : q ∈ s.receipts.map (·.quote)
        · by_cases h2 : q ∈ s.delivered
          · simp [h1, h2] at h
          · exact ⟨h1, h2⟩
        · simp [h1] at h
      refine ⟨g.payer, g.service, g.left, g.allowed, g.once, g.known, ?_, List.nodup_cons.mpr ⟨both.2, g.deliveredOnce⟩⟩
      intro x hx
      rcases List.mem_cons.mp hx with rfl | hx
      · exact both.1
      · exact g.paid x hx
    · simpa [step, h] using g

theorem good_run (p : Permission) (a b c : Nat) (events : List Event) :
    ∀ s, Good p a b c s → Good p a b c (run p s events) := by
  induction events with
  | nil => intro s g; exact g
  | cons e more ih => intro s g; exact ih _ (good_step p a b c s e g)

/-- Every run is good, whatever is asked and in whatever order. -/
theorem always (p : Permission) (a b c : Nat) (events : List Event) : Good p a b c (run p (start a b c) events) :=
  good_run p a b c events _ (good_start p a b c)

/-- No money appears or is lost. -/
theorem all_money_stays (p : Permission) (a b c : Nat) (events : List Event) :
    (run p (start a b c) events).money.source + (run p (start a b c) events).money.destination = a + b := by
  have g := always p a b c events
  have := g.payer; have := g.service
  omega

/-- All payments together never pass the permission. -/
theorem never_over_the_permission (p : Permission) (a b c : Nat) (events : List Event) :
    total (run p (start a b c) events).receipts ≤ c := by
  have := (always p a b c events).left
  omega

/-- Two receipts with the same quote number are the same receipt. -/
theorem one_receipt_for_one_quote (p : Permission) (a b c : Nat) (events : List Event) (x y : Receipt)
    (hx : x ∈ (run p (start a b c) events).receipts) (hy : y ∈ (run p (start a b c) events).receipts)
    (same : x.quote.id = y.quote.id) : x = y := by
  have once := (always p a b c events).once
  revert hx hy once
  generalize (run p (start a b c) events).receipts = all
  intro hx hy once
  induction all with
  | nil => cases hx
  | cons z more ih =>
    obtain ⟨new, rest⟩ := List.nodup_cons.mp once
    rcases List.mem_cons.mp hx with isx | inx <;> rcases List.mem_cons.mp hy with isy | iny
    · rw [isx, isy]
    · exact (new (List.mem_map.mpr ⟨y, iny, by rw [← isx]; exact same.symm⟩)).elim
    · exact (new (List.mem_map.mpr ⟨x, inx, by rw [← isy]; exact same⟩)).elim
    · exact ih inx iny rest

/-- What was delivered has a receipt with the same number, service, asset, amount, resource and time limit, and it was paid in full. -/
theorem delivered_was_paid (p : Permission) (a b c : Nat) (events : List Event) (q : Quote)
    (h : q ∈ (run p (start a b c) events).delivered) :
    ∃ x ∈ (run p (start a b c) events).receipts, x.quote = q ∧ x.paid = q.amount ∧ Allowed p x := by
  have g := always p a b c events
  obtain ⟨x, hx, same⟩ := List.mem_map.mp (g.paid q h)
  have fine := g.allowed x hx
  exact ⟨x, hx, same, same ▸ fine.2.2.1, fine⟩

/-- 0 asked, 1 paid, 2 delivered. -/
def stage (s : State) (q : Quote) : Nat :=
  if q ∈ s.delivered then 2 else if q ∈ s.receipts.map (·.quote) then 1 else 0

/-- A quote never goes back to an earlier stage. -/
theorem stage_never_goes_back (p : Permission) (s : State) (e : Event) (q : Quote) :
    stage s q ≤ stage (step p s e).1 q := by
  have grows : ∀ s' : State, (∀ x ∈ s.delivered, x ∈ s'.delivered) →
      (∀ x ∈ s.receipts.map (·.quote), x ∈ s'.receipts.map (·.quote)) → stage s q ≤ stage s' q := by
    intro s' d r
    unfold stage
    by_cases h : q ∈ s.delivered
    · simp [h, d q h]
    · by_cases k : q ∈ s.receipts.map (·.quote)
      · simp only [h, k, r q k, ite_true, ite_false]
        split <;> omega
      · simp only [h, k, ite_false]
        exact Nat.zero_le _
  by_cases refused : (step p s e).2 ≠ 0
  · rw [refusal_changes_nothing p s e refused]; exact Nat.le_refl _
  · cases e with
    | pay x =>
      have h : why p s x = 0 := by
        by_cases h : why p s x = 0
        · exact h
        · simp [step, h] at refused
      rw [step_pay p s x h]
      exact grows _ (fun _ h => h) (fun _ h => List.mem_cons_of_mem _ h)
    | deliver x =>
      have h : whyNot s x = 0 := by
        by_cases h : whyNot s x = 0
        · exact h
        · simp [step, h] at refused
      rw [step_deliver p s x h]
      exact grows _ (fun _ h => List.mem_cons_of_mem _ h) (fun _ h => h)

/-! The theorems are not about nothing: here is a run with a payment, a delivery, a second try of each, and one over the limit. -/

def quote1 : Quote := ⟨1, 7, 9, 250, 42, 100⟩
def quote2 : Quote := ⟨2, 7, 9, 900, 43, 100⟩
def allow : Permission := ⟨7, 9, 1000, 200⟩
def ask (q : Quote) (transfer : Nat) : Request := ⟨q, q.service, q.asset, q.amount, transfer, 10, true⟩
def story : List Event := [.deliver quote1, .pay (ask quote1 501), .deliver quote1, .deliver quote1, .pay (ask quote1 502), .pay (ask quote2 503)]

theorem the_story : (run allow (start 5000 0 1000) story).money = ⟨4750, 250, 750, 1⟩ ∧
    (run allow (start 5000 0 1000) story).delivered = [quote1] := ⟨rfl, rfl⟩

#print axioms settlement_model_agrees
#print axioms money_after
#print axioms always
#print axioms all_money_stays
#print axioms never_over_the_permission
#print axioms one_receipt_for_one_quote
#print axioms delivered_was_paid
#print axioms refusal_changes_nothing
#print axioms stage_never_goes_back
#print axioms the_story

end Crust.Crust402
