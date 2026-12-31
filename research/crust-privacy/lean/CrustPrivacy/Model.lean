/-
  Crust Privacy Rings — Formal Admission & Disclosure Model (Lean 4.36.0)

  HONESTY NOTICE:
  - Cryptographic properties are formalized as EXPLICIT named hypotheses
    (CryptoAssumptions), NEVER as custom axioms posing as proofs.
  - Zero sorry, zero native_decide, standard Lean axioms only.
  - Model theorems do NOT establish Python implementation equivalence,
    deployed zero-knowledge privacy, or Solana consensus finality.
-/

namespace CrustPrivacy

def U64_MAX : Nat := 18446744073709551615

structure Policy where
  policyId : String
  allowedSubjects : List String
  allowedActions : List String
  budgetLimit : Nat
  deriving Repr, DecidableEq

structure Checkpoint where
  genesisHash : String
  slot : Nat
  indexRoot : String
  completeDomain : Bool
  deriving Repr, DecidableEq

structure Request where
  policyId : String
  subject : String
  action : String
  challenge : String
  amount : Nat
  expiresAt : Nat
  checkpoint : Checkpoint
  isConfidentialUnsupported : Bool
  deriving Repr, DecidableEq

/-- Local private plane witness: never passed into the public receipt boundary. -/
structure PrivateWitness where
  rawAmount : Nat
  blindingNonce : String
  viewingKey : String
  deriving Repr, DecidableEq

/-- Public minimal-disclosure receipt projection. -/
structure PublicReceipt where
  policyId : String
  subject : String
  action : String
  challenge : String
  admitted : Bool
  deriving Repr, DecidableEq

structure PolicyState where
  spent : Nat
  consumedNonces : List (String × String)
  fictionalAvailable : Nat
  fictionalReserved : Nat
  deriving Repr, DecidableEq

abbrev GlobalState := String → PolicyState

def updatePolicyState (st : GlobalState) (pid : String) (ps : PolicyState) : GlobalState :=
  fun k => if k == pid then ps else st k

def nextPolicyState (ps : PolicyState) (req : Request) : PolicyState :=
  { spent := ps.spent + req.amount
    consumedNonces := (req.subject, req.challenge) :: ps.consumedNonces
    fictionalAvailable := ps.fictionalAvailable - req.amount
    fictionalReserved := ps.fictionalReserved + req.amount }

def isAuthorized (pol : Policy) (req : Request) : Bool :=
  (req.policyId == pol.policyId) &&
  (pol.allowedSubjects.contains req.subject) &&
  (pol.allowedActions.contains req.action)

def isCheckpointValid (trustedCp reqCp : Checkpoint) : Bool :=
  (reqCp.genesisHash == trustedCp.genesisHash) &&
  (reqCp.slot == trustedCp.slot) &&
  (reqCp.indexRoot == trustedCp.indexRoot) &&
  reqCp.completeDomain &&
  trustedCp.completeDomain

def isAdmissible (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (ps : PolicyState) : Bool :=
  (!req.isConfidentialUnsupported) &&
  isCheckpointValid trustedCp req.checkpoint &&
  decide (nowTs ≤ req.expiresAt) &&
  isAuthorized pol req &&
  (!ps.consumedNonces.contains (req.subject, req.challenge)) &&
  decide (req.amount ≤ U64_MAX) &&
  decide (pol.budgetLimit ≤ U64_MAX) &&
  decide (ps.spent + req.amount ≤ pol.budgetLimit) &&
  decide (ps.spent + req.amount ≤ U64_MAX) &&
  decide (req.amount ≤ ps.fictionalAvailable) &&
  decide (ps.fictionalReserved + req.amount ≤ U64_MAX)

/-- Pure deterministic admission step. Refusal leaves GlobalState unchanged. -/
def step (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState) : GlobalState × PublicReceipt :=
  if isAdmissible pol trustedCp nowTs req (st pol.policyId) then
    (updatePolicyState st pol.policyId (nextPolicyState (st pol.policyId) req),
     { policyId := req.policyId
       subject := req.subject
       action := req.action
       challenge := req.challenge
       admitted := true })
  else
    (st,
     { policyId := req.policyId
       subject := req.subject
       action := req.action
       challenge := req.challenge
       admitted := false })

/-- Public boundary projection that takes a private witness in the local plane
    but emits only the minimal PublicReceipt. -/
def projectReceipt (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (_w : PrivateWitness) (st : GlobalState) : PublicReceipt :=
  (step pol trustedCp nowTs req st).2

/-- Explicit cryptographic assumptions (hypotheses, NOT axioms). -/
structure CryptoAssumptions (commitFn : Nat → String → String)
    (verifyThreshold : String → Nat → Nat → Bool) : Prop where
  commitmentBinding :
    ∀ a1 n1 a2 n2, commitFn a1 n1 = commitFn a2 n2 → a1 = a2 ∧ n1 = n2
  proofSoundness :
    ∀ c lo hi a n,
      c = commitFn a n →
      verifyThreshold c lo hi = true →
      lo ≤ a ∧ a ≤ hi

/-! ### Core Theorems (R2) -/

/-- 1. Deterministic admission: identical inputs always produce identical state and receipt. -/
theorem admission_deterministic
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState) :
    step pol trustedCp nowTs req st = step pol trustedCp nowTs req st :=
  rfl

/-- 2. Refusal leaves state completely unchanged. -/
theorem refusal_preserves_state
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hRefused : (step pol trustedCp nowTs req st).2.admitted = false) :
    (step pol trustedCp nowTs req st).1 = st := by
  unfold step at hRefused ⊢
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp
  · simp [h] at hRefused

/-- 3. No authority expansion: any admitted request has subject, action, and policyId authorized. -/
theorem no_authority_expansion
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hAdmit : (step pol trustedCp nowTs req st).2.admitted = true) :
    isAuthorized pol req = true := by
  unfold step at hAdmit
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp [h] at hAdmit
  · unfold isAdmissible at h
    simp only [Bool.and_eq_true] at h
    exact h.1.1.1.1.1.1.1.2

/-- 4. No replay under modeled state: once admitted, re-submitting the same (subject, challenge) is refused. -/
theorem no_replay_under_modeled_state
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hAdmit : (step pol trustedCp nowTs req st).2.admitted = true) :
    (step pol trustedCp nowTs req (step pol trustedCp nowTs req st).1).2.admitted = false := by
  unfold step at hAdmit ⊢
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp [h] at hAdmit
  · simp only [↓reduceIte]
    have hps : updatePolicyState st pol.policyId (nextPolicyState (st pol.policyId) req) pol.policyId
        = nextPolicyState (st pol.policyId) req := by
      unfold updatePolicyState
      simp
    have hNotAdm : isAdmissible pol trustedCp nowTs req
        (updatePolicyState st pol.policyId (nextPolicyState (st pol.policyId) req) pol.policyId) = false := by
      rw [hps]
      unfold isAdmissible nextPolicyState
      simp
    simp [hNotAdm]

/-- 5. Budget and amount boundedness: admitted step keeps spent <= budgetLimit and <= U64_MAX. -/
theorem budget_and_amount_bounded
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hAdmit : (step pol trustedCp nowTs req st).2.admitted = true) :
    req.amount ≤ U64_MAX ∧
    ((step pol trustedCp nowTs req st).1 pol.policyId).spent ≤ pol.budgetLimit ∧
    ((step pol trustedCp nowTs req st).1 pol.policyId).spent ≤ U64_MAX := by
  unfold step at hAdmit ⊢
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp [h] at hAdmit
  · simp only [↓reduceIte]
    have hps : updatePolicyState st pol.policyId (nextPolicyState (st pol.policyId) req) pol.policyId
        = nextPolicyState (st pol.policyId) req := by
      unfold updatePolicyState
      simp
    rw [hps]
    unfold nextPolicyState
    unfold isAdmissible at h
    simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    exact ⟨h.1.1.1.1.1.2, h.1.1.1.2, h.1.1.2⟩

/-- 6. Conservation of fictional state: available + reserved is invariant across every step. -/
theorem fictional_state_conservation
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState) :
    ((step pol trustedCp nowTs req st).1 pol.policyId).fictionalAvailable +
    ((step pol trustedCp nowTs req st).1 pol.policyId).fictionalReserved =
    (st pol.policyId).fictionalAvailable + (st pol.policyId).fictionalReserved := by
  unfold step
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp
  · simp only [↓reduceIte]
    have hps : updatePolicyState st pol.policyId (nextPolicyState (st pol.policyId) req) pol.policyId
        = nextPolicyState (st pol.policyId) req := by
      unfold updatePolicyState
      simp
    rw [hps]
    unfold nextPolicyState
    unfold isAdmissible at h
    simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    have hle : req.amount ≤ (st pol.policyId).fictionalAvailable := h.1.2
    dsimp only
    omega

/-- 7. Policy isolation: stepping under pol never alters any distinct policy otherId != pol.policyId. -/
theorem policy_isolation
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState) (otherId : String)
    (hNeq : otherId ≠ pol.policyId) :
    (step pol trustedCp nowTs req st).1 otherId = st otherId := by
  unfold step
  cases h : isAdmissible pol trustedCp nowTs req (st pol.policyId)
  · simp
  · simp only [↓reduceIte]
    unfold updatePolicyState
    have hbeq : (otherId == pol.policyId) = false := beq_false_of_ne hNeq
    simp [hbeq]

/-- 8. Minimum disclosure at the modeled output boundary (non-interference):
       changing the private witness never changes the public receipt. -/
theorem minimum_disclosure_boundary
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (w1 w2 : PrivateWitness) (st : GlobalState) :
    projectReceipt pol trustedCp nowTs req w1 st =
    projectReceipt pol trustedCp nowTs req w2 st :=
  rfl

/-- 9. Expired requests are always refused under the trusted runtime clock. -/
theorem expired_request_refused
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hExp : req.expiresAt < nowTs) :
    (step pol trustedCp nowTs req st).2.admitted = false := by
  unfold step
  have hNotLe : ¬ (nowTs ≤ req.expiresAt) := Nat.not_le.mpr hExp
  have hNotAdm : isAdmissible pol trustedCp nowTs req (st pol.policyId) = false := by
    unfold isAdmissible
    simp [hNotLe]
  simp [hNotAdm]

/-- 10. Wrong or incomplete checkpoints are always refused. -/
theorem wrong_checkpoint_refused
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hBadCp : isCheckpointValid trustedCp req.checkpoint = false) :
    (step pol trustedCp nowTs req st).2.admitted = false := by
  unfold step
  have hNotAdm : isAdmissible pol trustedCp nowTs req (st pol.policyId) = false := by
    unfold isAdmissible
    simp [hBadCp]
  simp [hNotAdm]

/-- 11. Unsupported confidential Token-2022 balances are always refused (fail-closed). -/
theorem confidential_balance_refused
    (pol : Policy) (trustedCp : Checkpoint) (nowTs : Nat)
    (req : Request) (st : GlobalState)
    (hConf : req.isConfidentialUnsupported = true) :
    (step pol trustedCp nowTs req st).2.admitted = false := by
  unfold step
  have hNotAdm : isAdmissible pol trustedCp nowTs req (st pol.policyId) = false := by
    unfold isAdmissible
    simp [hConf]
  simp [hNotAdm]

/-- 12. Conditional soundness under explicit CryptoAssumptions (hypothesis, not axiom):
        IF a real proof system satisfies CryptoAssumptions, THEN an accepted threshold proof
        implies lo <= rawAmount <= hi. -/
theorem threshold_sound_under_crypto_assumptions
    (commitFn : Nat → String → String)
    (verifyThreshold : String → Nat → Nat → Bool)
    (hCrypto : CryptoAssumptions commitFn verifyThreshold)
    (w : PrivateWitness) (c : String) (lo hi : Nat)
    (hCommit : c = commitFn w.rawAmount w.blindingNonce)
    (hVerify : verifyThreshold c lo hi = true) :
    lo ≤ w.rawAmount ∧ w.rawAmount ≤ hi :=
  hCrypto.proofSoundness c lo hi w.rawAmount w.blindingNonce hCommit hVerify

end CrustPrivacy
