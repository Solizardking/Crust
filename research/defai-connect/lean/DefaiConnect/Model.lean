/-
  Crust DeFAI CONNECT (C0/C1) — Abstract Model Proofs (Lean 4.36.0)

  SCOPE NOTICE:
  These theorems prove invariants of the abstract C0/C1 accounting, freshness,
  quorum, checkpoint, approval-binding, and verification-dimension models.
  They do NOT constitute a formal refinement proof of compiled sBPF ELF bytes
  or a Solana consensus state attestation.
-/

namespace DefaiConnect

/-- Abstract stake accounting ledger modeled on DEFAI-02. -/
structure StakeLedger where
  principal : Nat
  rewards   : Nat
  inactive  : Nat
  warmup    : Nat
  active    : Nat
  cooling   : Nat
  withdrawn : Nat
  slashed   : Nat
  nextEpoch : Nat
  deriving DecidableEq, Repr

def StakeLedger.totalBuckets (l : StakeLedger) : Nat :=
  l.inactive + l.warmup + l.active + l.cooling + l.withdrawn + l.slashed

def StakeLedger.conserved (l : StakeLedger) : Prop :=
  l.totalBuckets = l.principal + l.rewards

inductive Action where
  | stake
  | delegate
  | deactivate
  | withdraw
  deriving DecidableEq, Repr

/-- Deterministic state transition; returns none on refusal (fail-closed). -/
def stepLedger (l : StakeLedger) (act : Action) (amt : Nat) (epoch : Nat) : Option StakeLedger :=
  if amt = 0 then none
  else if epoch < l.nextEpoch then none
  else match act with
    | .stake =>
      some { l with
        principal := l.principal + amt,
        inactive  := l.inactive + amt,
        nextEpoch := epoch + 1 }
    | .delegate =>
      if amt ≤ l.inactive then
        some { l with
          inactive  := l.inactive - amt,
          warmup    := l.warmup + amt,
          nextEpoch := epoch + 1 }
      else none
    | .deactivate =>
      if amt ≤ l.active then
        some { l with
          active    := l.active - amt,
          cooling   := l.cooling + amt,
          nextEpoch := epoch + 1 }
      else none
    | .withdraw =>
      if amt ≤ l.inactive then
        some { l with
          inactive  := l.inactive - amt,
          withdrawn := l.withdrawn + amt,
          nextEpoch := epoch + 1 }
      else none

/-- Apply a transition to durable state; refused transitions leave state unchanged. -/
def applyOrKeep (l : StakeLedger) (act : Action) (amt : Nat) (epoch : Nat) : StakeLedger :=
  match stepLedger l act amt epoch with
  | some l' => l'
  | none    => l

/-- Theorem 1: Every accepted C1 stake action preserves exact global unit conservation. -/
theorem stake_conservation_preserved
    (l l' : StakeLedger) (act : Action) (amt epoch : Nat)
    (hcons : l.conserved)
    (hstep : stepLedger l act amt epoch = some l') :
    l'.conserved := by
  unfold StakeLedger.conserved StakeLedger.totalBuckets at *
  cases act <;> simp only [stepLedger] at hstep
  · split at hstep
    · cases hstep
    · split at hstep
      · cases hstep
      · cases hstep; simp only; omega
  · split at hstep
    · cases hstep
    · split at hstep
      · cases hstep
      · split at hstep
        · cases hstep; simp only; omega
        · cases hstep
  · split at hstep
    · cases hstep
    · split at hstep
      · cases hstep
      · split at hstep
        · cases hstep; simp only; omega
        · cases hstep
  · split at hstep
    · cases hstep
    · split at hstep
      · cases hstep
      · split at hstep
        · cases hstep; simp only; omega
        · cases hstep

/-- Theorem 2: Any refused transition leaves durable ledger state completely unchanged. -/
theorem refusal_preserves_state
    (l : StakeLedger) (act : Action) (amt epoch : Nat)
    (href : stepLedger l act amt epoch = none) :
    applyOrKeep l act amt epoch = l := by
  unfold applyOrKeep
  rw [href]

/-- Theorem 3: Monotonic epoch replay exclusion — replayed or older epochs are always refused. -/
theorem replay_epoch_rejected
    (l : StakeLedger) (act : Action) (amt epoch : Nat)
    (hrep : epoch < l.nextEpoch) :
    stepLedger l act amt epoch = none := by
  unfold stepLedger
  by_cases h0 : amt = 0
  · simp [h0]
  · simp [h0, hrep]

/-- Theorem 4: Zero-amount actions are always refused. -/
theorem zero_amount_rejected
    (l : StakeLedger) (act : Action) (epoch : Nat) :
    stepLedger l act 0 epoch = none := by
  unfold stepLedger
  simp

/-- Position-sum reconciliation check (addresses global sum mismatch). -/
def checkPositionSum (positions : List Nat) (expectedTotal : Nat) : Bool :=
  positions.foldl (· + ·) 0 == expectedTotal

/-- Theorem 5: Position-sum mismatch fails closed. -/
theorem position_sum_mismatch_rejected
    (positions : List Nat) (expectedTotal : Nat)
    (hne : positions.foldl (· + ·) 0 ≠ expectedTotal) :
    checkPositionSum positions expectedTotal = false := by
  unfold checkPositionSum
  exact beq_false_of_ne hne

/-- Two-source Percolator M30 price freshness & quorum gate. -/
def checkSourceFresh (publishedTs runtimeTs maxAge : Nat) : Bool :=
  decide (publishedTs ≤ runtimeTs ∧ runtimeTs - publishedTs ≤ maxAge)

def checkTwoSourceQuorum
    (id1 id2 : Nat)
    (p1 p2 : Nat)
    (pub1 pub2 runtimeTs maxAge maxSpreadBps : Nat) : Bool :=
  decide (id1 ≠ id2)
  && decide (p1 > 0 ∧ p2 > 0)
  && checkSourceFresh pub1 runtimeTs maxAge
  && checkSourceFresh pub2 runtimeTs maxAge
  && decide (
    let pMin := Nat.min p1 p2
    let pMax := Nat.max p1 p2
    (pMax - pMin) * 10000 ≤ maxSpreadBps * pMin
  )

/-- Theorem 6: Stale or future-spoofed price timestamps are rejected. -/
theorem stale_or_spoofed_price_rejected
    (publishedTs runtimeTs maxAge : Nat)
    (hbad : publishedTs > runtimeTs ∨ runtimeTs - publishedTs > maxAge) :
    checkSourceFresh publishedTs runtimeTs maxAge = false := by
  unfold checkSourceFresh
  rw [decide_eq_false_iff_not]
  omega

/-- Theorem 7: Duplicate oracle source identity in quorum is always rejected. -/
theorem duplicate_oracle_identity_rejected
    (id p1 p2 pub1 pub2 runtimeTs maxAge maxSpreadBps : Nat) :
    checkTwoSourceQuorum id id p1 p2 pub1 pub2 runtimeTs maxAge maxSpreadBps = false := by
  unfold checkTwoSourceQuorum
  simp

/-- Cross-cluster / genesis binding check. -/
def checkClusterGenesis (receiptGenesis trustedGenesis : Nat) : Bool :=
  receiptGenesis == trustedGenesis

/-- Theorem 8: Cross-cluster genesis mismatch is always rejected. -/
theorem cross_cluster_rejected
    (receiptGenesis trustedGenesis : Nat)
    (hne : receiptGenesis ≠ trustedGenesis) :
    checkClusterGenesis receiptGenesis trustedGenesis = false := by
  unfold checkClusterGenesis
  exact beq_false_of_ne hne

/-- One-time human approval binding to exact preview digest, policy digest, and expiry. -/
structure ApprovalRecord where
  previewDigest : Nat
  policyDigest  : Nat
  expiresAtTs   : Nat
  consumed      : Bool
  deriving DecidableEq, Repr

def checkApprovalValid
    (rec : ApprovalRecord)
    (curPreview curPolicy runtimeTs : Nat) : Bool :=
  (!rec.consumed)
  && (rec.previewDigest == curPreview)
  && (rec.policyDigest == curPolicy)
  && decide (runtimeTs ≤ rec.expiresAtTs)

/-- Theorem 9: Approval binding soundness — valid approval implies unconsumed, exact preview/policy match, and unexpired. -/
theorem approval_binding_sound
    (rec : ApprovalRecord) (curPreview curPolicy runtimeTs : Nat)
    (hok : checkApprovalValid rec curPreview curPolicy runtimeTs = true) :
    rec.consumed = false
    ∧ rec.previewDigest = curPreview
    ∧ rec.policyDigest = curPolicy
    ∧ runtimeTs ≤ rec.expiresAtTs := by
  unfold checkApprovalValid at hok
  simp only [Bool.and_eq_true, Bool.not_eq_true', beq_iff_eq, decide_eq_true_eq] at hok
  exact ⟨hok.1.1.1, hok.1.1.2, hok.1.2, hok.2⟩

/-- Theorem 10: Floor-division reward share preserves exact dust remainder with no over-minting. -/
theorem floor_reward_dust_conservation
    (rewardPool weight totalWeight : Nat)
    (htot : totalWeight > 0) :
    ((rewardPool * weight) / totalWeight) * totalWeight + (rewardPool * weight) % totalWeight
      = rewardPool * weight
    ∧ (rewardPool * weight) % totalWeight < totalWeight := by
  constructor
  · have h := Nat.div_add_mod (rewardPool * weight) totalWeight
    rw [Nat.mul_comm] at h
    exact h
  · exact Nat.mod_lt (rewardPool * weight) htot

/-- Independent verification dimensions (no single-flag bypass). -/
structure VerifyDims where
  proofVerified        : Bool
  completeQuery        : Bool
  authorizationOk      : Bool
  freshnessOk          : Bool
  noUnsupportedFields  : Bool
  scopeClaimsHonest    : Bool
  deriving DecidableEq, Repr

def VerifyDims.allRequired (d : VerifyDims) : Bool :=
  d.proofVerified && d.completeQuery && d.authorizationOk
  && d.freshnessOk && d.noUnsupportedFields && d.scopeClaimsHonest

/-- Theorem 11: Conjunctive verification — allRequired = true implies every individual dimension holds. -/
theorem verification_dimensions_conjunctive
    (d : VerifyDims) (h : d.allRequired = true) :
    d.proofVerified = true
    ∧ d.completeQuery = true
    ∧ d.authorizationOk = true
    ∧ d.freshnessOk = true
    ∧ d.noUnsupportedFields = true
    ∧ d.scopeClaimsHonest = true := by
  unfold VerifyDims.allRequired at h
  simp only [Bool.and_eq_true] at h
  exact ⟨h.1.1.1.1.1, h.1.1.1.1.2, h.1.1.1.2, h.1.1.2, h.1.2, h.2⟩

end DefaiConnect
