/-
  S5 Formal Refinement Link (Lean 4.36.0):
  Connects the step-by-step SBF verifier state machine in `epoch_stakes_sbf.crust`
  (`open_snapshot` -> `check_entry`* -> `finalize_snapshot`) to the whole-list
  specification in `CrustEpochStakes.Model`.

  What IS proved here (kernel-checked):
  1. Exact equivalence of the overflow-free `muldiv` threshold target formulas
     used in `epoch_stakes_sbf.crust` with `agSlowTarget`, `supermajorityTarget`,
     and `agFastTarget` in `Model.lean` for ALL `total >= 1` (including `u64::MAX`).
  2. Soundness of the step-by-step SBF state machine: any accepted trace of
     `sbfOpen -> sbfRunEntries -> sbfFinalize` guarantees:
     - wire bounds (`usedLen xs.length <= rawLen`) and canonical zero padding,
     - strict canonical ordering (`StrictlyCanonical xs`),
     - exact sum (`sumStakes xs = total`),
     - exact threshold target formulas matching `Model.lean`.

  What remains OPEN (explicitly bounded):
  - Full mechanized SBF ISA semantics in Lean linking raw ELF bytes to `SbfState`
    (currently bridged by Crust's Z3 bytecode/rule prover: 33/33 rules proved on
    `epoch_stakes_verifier.so`, plus 10,000-seed LiteSVM differential execution).
  - Direct raw wire byte parsing of variable-length `[u64; n] + [Pubkey; n]`
    buffers inside SBF without host-supplied `key_lt_prev` / `padding_nonzero`.
  - Runtime `sol_get_epoch_stake` syscall authenticity and consensus finality.
-/

import CrustEpochStakes.Model

namespace CrustEpochStakes

/-! ## 1. Exact equivalence of SBF `muldiv` target formulas for all `total >= 1` -/

theorem sbf_agSlowTarget_eq (total : Nat) (ht : total ≥ 1) :
    total - (total * 2) / 5 = agSlowTarget total := by
  unfold agSlowTarget; omega

theorem sbf_superTarget_eq (total : Nat) :
    (total * 2) / 3 + 1 = supermajorityTarget total := by
  unfold supermajorityTarget; omega

theorem sbf_agFastTarget_eq (total : Nat) (ht : total ≥ 1) :
    total - (total * 1) / 5 = agFastTarget total := by
  unfold agFastTarget; omega

/-! ## 2. Step-by-step SBF verifier state machine model -/

structure SbfState where
  totalStake : Nat
  expectedCount : Nat
  rawLen : Nat
  paddingNonzero : Nat
  seen : Nat
  cumStake : Nat
  lastEntry : Option Entry
  agSlowTarget : Nat
  superTarget : Nat
  agFastTarget : Nat
  agSlowIdx : Nat
  superIdx : Nat
  agFastIdx : Nat
  agSlowSet : Bool
  superSet : Bool
  agFastSet : Bool
  finalized : Bool
  deriving DecidableEq, Repr

def orderStepOk (last : Option Entry) (e : Entry) : Prop :=
  match last with
  | none => True
  | some prev => comesAfter prev e

instance (last : Option Entry) (e : Entry) : Decidable (orderStepOk last e) := by
  cases last with
  | none => unfold orderStepOk; infer_instance
  | some prev => unfold orderStepOk comesAfter; infer_instance

def sbfOpen (totalStake expectedCount rawLen paddingNonzero : Nat) : Option SbfState :=
  if expectedCount ≥ 1 ∧ expectedCount ≤ MAX_ENTRIES ∧
     totalStake ≥ 1 ∧ rawLen ≥ usedLen expectedCount ∧ paddingNonzero = 0 then
    some {
      totalStake := totalStake
      expectedCount := expectedCount
      rawLen := rawLen
      paddingNonzero := 0
      seen := 0
      cumStake := 0
      lastEntry := none
      agSlowTarget := totalStake - (totalStake * 2) / 5
      superTarget := (totalStake * 2) / 3 + 1
      agFastTarget := totalStake - (totalStake * 1) / 5
      agSlowIdx := 0
      superIdx := 0
      agFastIdx := 0
      agSlowSet := false
      superSet := false
      agFastSet := false
      finalized := false
    }
  else
    none

def sbfCheckEntry (st : SbfState) (e : Entry) : Option SbfState :=
  if st.finalized = false ∧ st.seen < st.expectedCount ∧ e.stake > 0 ∧
     orderStepOk st.lastEntry e ∧ e.stake ≤ st.totalStake - st.cumStake then
    let idx := st.seen
    let nextCum := st.cumStake + e.stake
    some { st with
      seen := idx + 1
      cumStake := nextCum
      lastEntry := some e
      agSlowIdx := if !st.agSlowSet && nextCum ≥ st.agSlowTarget then idx else st.agSlowIdx
      superIdx := if !st.superSet && nextCum ≥ st.superTarget then idx else st.superIdx
      agFastIdx := if !st.agFastSet && nextCum ≥ st.agFastTarget then idx else st.agFastIdx
      agSlowSet := st.agSlowSet || decide (nextCum ≥ st.agSlowTarget)
      superSet := st.superSet || decide (nextCum ≥ st.superTarget)
      agFastSet := st.agFastSet || decide (nextCum ≥ st.agFastTarget)
    }
  else
    none

def sbfRunEntries (st : SbfState) : List Entry → Option SbfState
  | [] => some st
  | e :: tl =>
    match sbfCheckEntry st e with
    | none => none
    | some st' => sbfRunEntries st' tl

def sbfFinalize (st : SbfState) (claimedSlow claimedSuper claimedFast : Nat) : Option SbfState :=
  if st.finalized = false ∧
     st.seen = st.expectedCount ∧
     st.cumStake = st.totalStake ∧
     st.agSlowSet = true ∧ st.superSet = true ∧ st.agFastSet = true ∧
     claimedSlow = st.agSlowIdx ∧
     claimedSuper = st.superIdx ∧
     claimedFast = st.agFastIdx then
    some { st with finalized := true }
  else
    none

/-- Helper: running `sbfRunEntries` accumulates exact `seen` and `cumStake`,
    preserves static header fields, and enforces pairwise `comesAfter`. -/
theorem sbfRunEntries_invariants (xs : List Entry) (st stEnd : SbfState)
    (hrun : sbfRunEntries st xs = some stEnd) :
    stEnd.seen = st.seen + xs.length ∧
    stEnd.cumStake = st.cumStake + sumStakes xs ∧
    stEnd.totalStake = st.totalStake ∧
    stEnd.expectedCount = st.expectedCount ∧
    stEnd.rawLen = st.rawLen ∧
    stEnd.paddingNonzero = st.paddingNonzero ∧
    StrictlyCanonical xs ∧
    (∀ prev, st.lastEntry = some prev → ∀ e ∈ xs, comesAfter prev e) := by
  induction xs generalizing st with
  | nil =>
    simp [sbfRunEntries] at hrun
    subst hrun
    refine ⟨by simp, by simp [sumStakes], rfl, rfl, rfl, rfl, List.Pairwise.nil, ?_⟩
    intro _ _ _ hm; cases hm
  | cons a tl ih =>
    simp only [sbfRunEntries] at hrun
    cases hstep : sbfCheckEntry st a with
    | none => simp [hstep] at hrun
    | some st1 =>
      simp only [hstep] at hrun
      have hrec := ih st1 hrun
      unfold sbfCheckEntry at hstep
      split at hstep
      · rename_i hcond
        injection hstep with hst1
        subst hst1
        rcases hrec with ⟨hseen, hcum, htot, hexp, hraw, hpad, hcan_tl, hprev_tl⟩
        have hrel_a_tl : ∀ e ∈ tl, comesAfter a e := hprev_tl a rfl
        have hcan : StrictlyCanonical (a :: tl) :=
          List.pairwise_cons.mpr ⟨hrel_a_tl, hcan_tl⟩
        have hprev_all : ∀ prev, st.lastEntry = some prev → ∀ e ∈ a :: tl, comesAfter prev e := by
          intro prev hprev e he
          have hpa : comesAfter prev a := by
            have ho := hcond.2.2.2.1
            unfold orderStepOk at ho; rw [hprev] at ho
            exact ho
          rcases List.mem_cons.mp he with rfl | hmem
          · exact hpa
          · exact comesAfter_trans hpa (hrel_a_tl e hmem)
        refine ⟨?_, ?_, htot, hexp, hraw, hpad, hcan, hprev_all⟩
        · simp only [List.length_cons] at hseen ⊢; omega
        · simp only [sumStakes] at hcum ⊢; omega
      · cases hstep

/-- Main S5 Refinement Theorem:
    Any accepted trace `sbfOpen -> sbfRunEntries -> sbfFinalize` guarantees
    wire bounds, canonical zero padding, strict canonical ordering, and exact sum == totalStake. -/
theorem sbf_accepted_refines_model
    {totalStake expectedCount rawLen paddingNonzero claimedSlow claimedSuper claimedFast : Nat}
    {xs : List Entry} {st0 st1 st2 : SbfState}
    (hopen : sbfOpen totalStake expectedCount rawLen paddingNonzero = some st0)
    (hrun : sbfRunEntries st0 xs = some st1)
    (hfin : sbfFinalize st1 claimedSlow claimedSuper claimedFast = some st2) :
    xs.length = expectedCount ∧
    usedLen xs.length ≤ rawLen ∧
    paddingNonzero = 0 ∧
    StrictlyCanonical xs ∧
    sumStakes xs = totalStake ∧
    st0.agSlowTarget = agSlowTarget totalStake ∧
    st0.superTarget = supermajorityTarget totalStake ∧
    st0.agFastTarget = agFastTarget totalStake := by
  unfold sbfOpen at hopen
  split at hopen
  · rename_i hcond
    injection hopen with hst0; subst hst0
    have hinv := sbfRunEntries_invariants xs _ st1 hrun
    rcases hinv with ⟨hseen, hcum, htot, hexp, hraw, hpad, hcan, _⟩
    dsimp at hseen hcum htot hexp hraw hpad
    unfold sbfFinalize at hfin
    split at hfin
    · rename_i hfin_cond
      have hlen : xs.length = expectedCount := by omega
      have hsum : sumStakes xs = totalStake := by omega
      refine ⟨hlen, by rw [hlen]; exact hcond.2.2.2.1, hcond.2.2.2.2, hcan, hsum, ?_, ?_, ?_⟩
      · exact sbf_agSlowTarget_eq totalStake hcond.2.2.1
      · exact sbf_superTarget_eq totalStake
      · exact sbf_agFastTarget_eq totalStake hcond.2.2.1
    · cases hfin
  · cases hopen

end CrustEpochStakes
