/- M30 proof-checked source identity, freshness, and multi-provider quorum policy.
   Pinned Lean version: 4.36.0.
   Scope disclaimer:
   - This module proves deterministic policy invariants over runtime-supplied,
     already-verified observation fields and authoritative Clock timestamps.
   - Theorems about an abstract verified payload do NOT establish cryptographic
     signature verification, RPC honesty, or economic oracle truth.
-/
namespace Crust.M30

/-- Explicit distinction between execution timestamp (Solana Clock),
    provider publish timestamp, and chain finality slot. -/
structure Observation where
  marketMatches : Bool
  ownerMatches : Bool
  feedMatches : Bool
  receiverVerified : Bool
  hasConfidence : Bool
  sourceClass : Nat
  published : Nat
  executionNow : Nat
  observedSlot : Nat
  finalizedSlot : Nat
  priceE8 : Nat
  confidenceE8 : Nat

def MIN_PRICE_E8 : Nat := 100
def MAX_PRICE_E8 : Nat := 1000000000000
def MAX_AGE_SECS : Nat := 30
def MAX_CONF_BPS : Nat := 50
def MAX_DEVIATION_BPS : Nat := 100

def singleSourceError (requireConf : Bool) (lastAccepted : Nat) (o : Observation) : Nat :=
  if !o.marketMatches then 7001
  else if !o.ownerMatches then 7002
  else if !o.feedMatches then 7003
  else if !o.receiverVerified then 7004
  else if requireConf && !o.hasConfidence then 7005
  else if o.published == 0 then 7006
  else if o.published > o.executionNow then 7007
  else if o.executionNow - o.published > MAX_AGE_SECS then 7008
  else if o.published ≤ lastAccepted then 7009
  else if o.priceE8 < MIN_PRICE_E8 then 7010
  else if o.priceE8 > MAX_PRICE_E8 then 7011
  else if o.hasConfidence && o.confidenceE8 > MAX_PRICE_E8 then 7012
  else if o.hasConfidence && o.confidenceE8 * 10000 > o.priceE8 * MAX_CONF_BPS then 7013
  else 0

def quorumError (circuitOpen : Bool) (requireConf : Bool) (lastAccepted : Nat)
    (a b : Observation) : Nat :=
  let errA := singleSourceError requireConf lastAccepted a
  let errB := singleSourceError requireConf lastAccepted b
  if circuitOpen then 7020
  else if errA != 0 || errB != 0 then 7021
  else if a.sourceClass == 0 || b.sourceClass == 0 || a.sourceClass == b.sourceClass then 7022
  else if a.priceE8 ≥ b.priceE8 && (a.priceE8 - b.priceE8) * 10000 > b.priceE8 * MAX_DEVIATION_BPS then 7023
  else if b.priceE8 > a.priceE8 && (b.priceE8 - a.priceE8) * 10000 > a.priceE8 * MAX_DEVIATION_BPS then 7023
  else 0

/-- Canonical integer floor aggregation scaled from e8 to e6. -/
def canonicalPriceE6 (priceA priceB : Nat) : Nat :=
  ((priceA + priceB) / 2) / 100

/-- Risk-increasing market actions are permitted only when quorumError = 0. -/
def riskIncreasePermitted (circuitOpen : Bool) (requireConf : Bool) (lastAccepted : Nat)
    (a b : Observation) : Bool :=
  quorumError circuitOpen requireConf lastAccepted a b == 0

theorem single_accept_all (req : Bool) (last : Nat) (o : Observation)
    (h : singleSourceError req last o = 0) :
    o.marketMatches = true ∧
    o.ownerMatches = true ∧
    o.feedMatches = true ∧
    o.receiverVerified = true ∧
    (req = true → o.hasConfidence = true) ∧
    0 < o.published ∧
    o.published ≤ o.executionNow ∧
    o.executionNow - o.published ≤ MAX_AGE_SECS ∧
    last < o.published ∧
    MIN_PRICE_E8 ≤ o.priceE8 ∧
    o.priceE8 ≤ MAX_PRICE_E8 ∧
    (o.hasConfidence = true → o.confidenceE8 ≤ MAX_PRICE_E8 ∧ o.confidenceE8 * 10000 ≤ o.priceE8 * MAX_CONF_BPS) := by
  unfold singleSourceError at h
  unfold MIN_PRICE_E8 MAX_PRICE_E8 MAX_AGE_SECS MAX_CONF_BPS at h ⊢
  cases hm : o.marketMatches <;> simp [hm] at h
  cases ho : o.ownerMatches <;> simp [ho] at h
  cases hf : o.feedMatches <;> simp [hf] at h
  cases hv : o.receiverVerified <;> simp [hv] at h
  cases hreq : req <;> cases hc : o.hasConfidence <;> simp [hreq, hc] at h
  all_goals
    by_cases hp0 : o.published = 0 <;> simp_all
    by_cases hpf : o.published > o.executionNow <;> simp_all
    by_cases hage : o.executionNow - o.published > 30 <;> simp_all
    by_cases hmono : o.published ≤ last <;> simp_all
    by_cases hlo : o.priceE8 < 100 <;> simp_all
    by_cases hhi : o.priceE8 > 1000000000000 <;> simp_all
    by_cases hchi : o.confidenceE8 > 1000000000000 <;> simp_all
    by_cases hcbps : o.confidenceE8 * 10000 > o.priceE8 * 50 <;> simp_all
    all_goals omega

theorem single_accept_bindings (req : Bool) (last : Nat) (o : Observation)
    (h : singleSourceError req last o = 0) :
    o.marketMatches = true ∧ o.ownerMatches = true ∧
    o.feedMatches = true ∧ o.receiverVerified = true := by
  have hall := single_accept_all req last o h
  exact ⟨hall.1, hall.2.1, hall.2.2.1, hall.2.2.2.1⟩

theorem single_accept_fresh_and_monotonic (req : Bool) (last : Nat) (o : Observation)
    (h : singleSourceError req last o = 0) :
    0 < o.published ∧ o.published ≤ o.executionNow ∧
    o.executionNow - o.published ≤ MAX_AGE_SECS ∧ last < o.published := by
  have hall := single_accept_all req last o h
  exact ⟨hall.2.2.2.2.2.1, hall.2.2.2.2.2.2.1, hall.2.2.2.2.2.2.2.1, hall.2.2.2.2.2.2.2.2.1⟩

theorem single_accept_confidence_required (last : Nat) (o : Observation)
    (h : singleSourceError true last o = 0) :
    o.hasConfidence = true ∧ o.confidenceE8 * 10000 ≤ o.priceE8 * MAX_CONF_BPS := by
  have hall := single_accept_all true last o h
  have hc : o.hasConfidence = true := hall.2.2.2.2.1 rfl
  exact ⟨hc, (hall.2.2.2.2.2.2.2.2.2.2.2 hc).2⟩

theorem single_accept_price_bounds (req : Bool) (last : Nat) (o : Observation)
    (h : singleSourceError req last o = 0) :
    MIN_PRICE_E8 ≤ o.priceE8 ∧ o.priceE8 ≤ MAX_PRICE_E8 := by
  have hall := single_accept_all req last o h
  exact ⟨hall.2.2.2.2.2.2.2.2.2.1, hall.2.2.2.2.2.2.2.2.2.2.1⟩

theorem quorum_accept_implies_both_valid (circuitOpen req : Bool) (last : Nat)
    (a b : Observation) (h : quorumError circuitOpen req last a b = 0) :
    circuitOpen = false ∧
    singleSourceError req last a = 0 ∧
    singleSourceError req last b = 0 ∧
    a.sourceClass ≠ 0 ∧ b.sourceClass ≠ 0 ∧ a.sourceClass ≠ b.sourceClass := by
  unfold quorumError at h
  cases circuitOpen <;> simp_all
  repeat (split at h <;> simp_all)

theorem quorum_accept_deviation_bound (circuitOpen req : Bool) (last : Nat)
    (a b : Observation) (h : quorumError circuitOpen req last a b = 0) :
    (a.priceE8 ≥ b.priceE8 → (a.priceE8 - b.priceE8) * 10000 ≤ b.priceE8 * MAX_DEVIATION_BPS) ∧
    (b.priceE8 > a.priceE8 → (b.priceE8 - a.priceE8) * 10000 ≤ a.priceE8 * MAX_DEVIATION_BPS) := by
  unfold quorumError at h
  cases circuitOpen <;> simp_all
  repeat (split at h <;> simp_all)

theorem quorum_canonical_price_bounds (circuitOpen req : Bool) (last : Nat)
    (a b : Observation) (h : quorumError circuitOpen req last a b = 0) :
    1 ≤ canonicalPriceE6 a.priceE8 b.priceE8 ∧
    canonicalPriceE6 a.priceE8 b.priceE8 ≤ 10000000000 ∧
    min a.priceE8 b.priceE8 / 100 ≤ canonicalPriceE6 a.priceE8 b.priceE8 ∧
    canonicalPriceE6 a.priceE8 b.priceE8 ≤ max a.priceE8 b.priceE8 / 100 := by
  have hq := quorum_accept_implies_both_valid circuitOpen req last a b h
  have ha := single_accept_price_bounds req last a hq.2.1
  have hb := single_accept_price_bounds req last b hq.2.2.1
  unfold MIN_PRICE_E8 MAX_PRICE_E8 at ha hb
  unfold canonicalPriceE6
  by_cases hle : a.priceE8 ≤ b.priceE8
  · rw [Nat.min_eq_left hle, Nat.max_eq_right hle]
    omega
  · have hge : b.priceE8 ≤ a.priceE8 := by omega
    rw [Nat.min_eq_right hge, Nat.max_eq_left hge]
    omega

theorem refusal_never_permits_risk_increase (circuitOpen req : Bool) (last : Nat)
    (a b : Observation)
    (hfail : circuitOpen = true ∨
             singleSourceError req last a ≠ 0 ∨
             singleSourceError req last b ≠ 0 ∨
             a.sourceClass = b.sourceClass) :
    riskIncreasePermitted circuitOpen req last a b = false := by
  unfold riskIncreasePermitted
  cases h : quorumError circuitOpen req last a b with
  | zero =>
    have hq := quorum_accept_implies_both_valid circuitOpen req last a b h
    rcases hfail with hc | ha | hb | hd
    · exact False.elim (by simp [hc] at hq)
    · exact False.elim (ha hq.2.1)
    · exact False.elim (hb hq.2.2.1)
    · exact False.elim (hq.2.2.2.2.2 hd)
  | succ n => rfl

end Crust.M30
