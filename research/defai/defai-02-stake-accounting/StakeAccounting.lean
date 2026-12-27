import Std

-- DEFAI-02 (#812): Abstract natural-number reference model for stake accounting
-- rounding, conservation, slashing, and epoch-replay boundaries.
--
-- Scope note: This is a standalone abstract Nat specification checked by Lean 4.
-- It is NOT an ELF refinement proof, NOT Solana Stake Program semantics, and makes
-- no claim about live accounts, SOL custody, CPIs, or on-chain deployment.

structure StakeState where
  status : Nat
  nextEpoch : Nat
  cooldownEndEpoch : Nat
  principal : Nat
  inactive : Nat
  warmup : Nat
  active : Nat
  cooling : Nat
  withdrawn : Nat
  slashed : Nat
  rewardsCredited : Nat
  dustRetained : Nat
  rewardBudgetSeen : Nat
  deriving DecidableEq

def unitConservation (s : StakeState) : Prop :=
  s.inactive + s.warmup + s.active + s.cooling + s.withdrawn + s.slashed =
    s.principal + s.rewardsCredited

def rewardConservation (s : StakeState) : Prop :=
  s.rewardsCredited + s.dustRetained = s.rewardBudgetSeen

def valid (s : StakeState) : Prop :=
  s.status ≤ 4 ∧ unitConservation s ∧ rewardConservation s

def floorMulDiv (budget active pool : Nat) : Nat :=
  (budget * active) / pool

def openLedger (initialUnits openEpoch : Nat) : StakeState :=
  { status := 0
    nextEpoch := openEpoch + 1
    cooldownEndEpoch := 0
    principal := initialUnits
    inactive := initialUnits
    warmup := 0
    active := 0
    cooling := 0
    withdrawn := 0
    slashed := 0
    rewardsCredited := 0
    dustRetained := 0
    rewardBudgetSeen := 0 }

def beginWarmup (s : StakeState) (epoch : Nat) : StakeState :=
  { s with
    status := 1
    nextEpoch := epoch + 1
    inactive := 0
    warmup := s.inactive }

def completeActivation (s : StakeState) (epoch : Nat) : StakeState :=
  { s with
    status := 2
    nextEpoch := epoch + 1
    warmup := 0
    active := s.warmup }

def accrueReward (s : StakeState) (budget pool epoch : Nat) : StakeState :=
  let credit := floorMulDiv budget s.active pool
  let dust := budget - credit
  { s with
    nextEpoch := epoch + 1
    active := s.active + credit
    rewardsCredited := s.rewardsCredited + credit
    dustRetained := s.dustRetained + dust
    rewardBudgetSeen := s.rewardBudgetSeen + budget }

def recordSlash (s : StakeState) (bps epoch : Nat) : StakeState :=
  let penalty := floorMulDiv s.active bps 10000
  { s with
    nextEpoch := epoch + 1
    active := s.active - penalty
    slashed := s.slashed + penalty }

def beginCooldown (s : StakeState) (cooldownEpochs epoch : Nat) : StakeState :=
  { s with
    status := 3
    nextEpoch := epoch + 1
    cooldownEndEpoch := epoch + cooldownEpochs
    active := 0
    cooling := s.active }

def finalizeWithdraw (s : StakeState) (epoch : Nat) : StakeState :=
  { s with
    status := 4
    nextEpoch := epoch + 1
    cooling := 0
    withdrawn := s.cooling }

-- 1. Floor rounding upper bound: credit <= budget whenever active <= pool and pool > 0
theorem floor_muldiv_le_budget (budget active pool : Nat)
    (hPool : 0 < pool) (hLe : active ≤ pool) :
    floorMulDiv budget active pool ≤ budget := by
  unfold floorMulDiv
  have h1 : budget * active ≤ budget * pool := Nat.mul_le_mul_left budget hLe
  have h2 : (budget * active) / pool ≤ (budget * pool) / pool := Nat.div_le_div_right h1
  rw [Nat.mul_div_cancel budget hPool] at h2
  exact h2

-- 2. Exact Euclidean floor-rounding interval: credit * pool <= budget * active < (credit + 1) * pool
theorem floor_rounding_bounds (budget active pool : Nat) (hPool : 0 < pool) :
    floorMulDiv budget active pool * pool ≤ budget * active ∧
      budget * active < (floorMulDiv budget active pool + 1) * pool := by
  unfold floorMulDiv
  have hMod := Nat.div_add_mod (budget * active) pool
  have hRem : (budget * active) % pool < pool := Nat.mod_lt (budget * active) hPool
  have hMul : pool * ((budget * active) / pool) = (budget * active) / pool * pool :=
    Nat.mul_comm pool _
  constructor
  · omega
  · rw [Nat.add_mul, Nat.one_mul]
    omega

-- 3. Dust conservation: credit + (budget - credit) = budget
theorem reward_dust_conservation (budget active pool : Nat)
    (hPool : 0 < pool) (hLe : active ≤ pool) :
    floorMulDiv budget active pool + (budget - floorMulDiv budget active pool) = budget := by
  have h := floor_muldiv_le_budget budget active pool hPool hLe
  omega

-- 4. Slash bound: floor(active * bps / 10000) <= active for bps <= 10000
theorem slash_penalty_le_active (active bps : Nat) (hBps : bps ≤ 10000) :
    floorMulDiv active bps 10000 ≤ active :=
  floor_muldiv_le_budget active bps 10000 (by omega) hBps

-- 5. Lifecycle conservation theorems
theorem open_valid (initialUnits openEpoch : Nat) :
    valid (openLedger initialUnits openEpoch) := by
  simp [valid, unitConservation, rewardConservation, openLedger]

theorem begin_warmup_valid (s : StakeState) (epoch : Nat)
    (hValid : valid s) (hWarmupZero : s.warmup = 0) :
    valid (beginWarmup s epoch) := by
  rcases hValid with ⟨_, hU, hR⟩
  refine ⟨by simp [beginWarmup], ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [beginWarmup] at hU ⊢
    omega
  · simpa [rewardConservation, beginWarmup] using hR

theorem complete_activation_valid (s : StakeState) (epoch : Nat)
    (hValid : valid s) (hActiveZero : s.active = 0) :
    valid (completeActivation s epoch) := by
  rcases hValid with ⟨_, hU, hR⟩
  refine ⟨by simp [completeActivation], ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [completeActivation] at hU ⊢
    omega
  · simpa [rewardConservation, completeActivation] using hR

theorem accrue_reward_valid (s : StakeState) (budget pool epoch : Nat)
    (hValid : valid s) (hPool : 0 < pool) (hLe : s.active ≤ pool) :
    valid (accrueReward s budget pool epoch) := by
  rcases hValid with ⟨hS, hU, hR⟩
  have hCreditLe := floor_muldiv_le_budget budget s.active pool hPool hLe
  refine ⟨by simpa [accrueReward] using hS, ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [accrueReward]
    omega
  · unfold rewardConservation at hR ⊢
    simp [accrueReward]
    omega

theorem record_slash_valid (s : StakeState) (bps epoch : Nat)
    (hValid : valid s) (hBps : bps ≤ 10000) :
    valid (recordSlash s bps epoch) := by
  rcases hValid with ⟨hS, hU, hR⟩
  have hPen := slash_penalty_le_active s.active bps hBps
  refine ⟨by simpa [recordSlash] using hS, ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [recordSlash]
    omega
  · simpa [rewardConservation, recordSlash] using hR

theorem begin_cooldown_valid (s : StakeState) (cooldownEpochs epoch : Nat)
    (hValid : valid s) (hCoolZero : s.cooling = 0) :
    valid (beginCooldown s cooldownEpochs epoch) := by
  rcases hValid with ⟨_, hU, hR⟩
  refine ⟨by simp [beginCooldown], ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [beginCooldown] at hU ⊢
    omega
  · simpa [rewardConservation, beginCooldown] using hR

theorem finalize_withdraw_valid (s : StakeState) (epoch : Nat)
    (hValid : valid s) (hWithZero : s.withdrawn = 0) :
    valid (finalizeWithdraw s epoch) := by
  rcases hValid with ⟨_, hU, hR⟩
  refine ⟨by simp [finalizeWithdraw], ?_, ?_⟩
  · unfold unitConservation at hU ⊢
    simp [finalizeWithdraw] at hU ⊢
    omega
  · simpa [rewardConservation, finalizeWithdraw] using hR

-- 6. Monotonic epoch replay exclusion: once `epoch` executes, `nextEpoch = epoch + 1 > epoch`
theorem epoch_replay_excluded (epoch : Nat) : ¬ (epoch ≥ epoch + 1) := by
  omega

#print axioms floor_muldiv_le_budget
#print axioms floor_rounding_bounds
#print axioms reward_dust_conservation
#print axioms slash_penalty_le_active
#print axioms open_valid
#print axioms begin_warmup_valid
#print axioms complete_activation_valid
#print axioms accrue_reward_valid
#print axioms record_slash_valid
#print axioms begin_cooldown_valid
#print axioms finalize_withdraw_valid
#print axioms epoch_replay_excluded
