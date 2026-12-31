/-!
M1 extended bounded-u64 constitution model for Crust Agent Kit.
Standalone Lean 4.36.0 kernel-checked specification; separate from the sBPF
bytecode checker (no mechanized refinement claim from Lean to sBPF ELF).
Models explicit u64 bounds (not unbounded Nat arithmetic alone), immutable
tool-capability manifests, runtime-verified signer identity, trusted slot
expiry, budget reservation/reconciliation, atomic rejection, crash/restart
replay prevention, and trace-level budget safety.
-/
namespace CrustAgentM1

abbrev maxU64 : Nat := 18446744073709551615

def isU64 (n : Nat) : Prop := n ≤ maxU64

structure ToolCap where
  toolId : Nat
  actionKind : Nat
  enabled : Bool
  maxAmount : Nat
  deriving DecidableEq

structure AuthContext where
  verifiedSigner : Nat
  trustedSlot : Nat
  deriving DecidableEq

structure State where
  owner : Nat
  agent : Nat
  manifestDigest : Nat
  manifest : List ToolCap
  limit : Nat
  spent : Nat
  reserved : Nat
  nonce : Nat
  lastIntent : Nat
  deriving DecidableEq

structure Proposal where
  toolId : Nat
  actionKind : Nat
  nonce : Nat
  amount : Nat
  expiresAt : Nat
  deriving DecidableEq

/-- Deterministic abstract binding of intent to immutable manifest, tool, action kind, and proposal fields. -/
def bindIntent (manifestDigest : Nat) (p : Proposal) : Nat :=
  manifestDigest + p.toolId * 3 + p.actionKind * 7 + p.nonce * 11 + p.amount * 13 + p.expiresAt * 17

/-- A tool capability is admissible iff it is present and enabled in the immutable manifest with sufficient cap. -/
def AdmissibleTool (manifest : List ToolCap) (toolId actionKind amount : Nat) : Prop :=
  ∃ cap ∈ manifest, cap.toolId = toolId ∧ cap.actionKind = actionKind ∧ cap.enabled = true ∧ amount ≤ cap.maxAmount

instance (manifest : List ToolCap) (toolId actionKind amount : Nat) :
    Decidable (AdmissibleTool manifest toolId actionKind amount) := by
  unfold AdmissibleTool
  infer_instance

/-- Explicit u64 and budget well-formedness invariant on State. -/
structure ValidState (s : State) : Prop where
  limit_u64 : isU64 s.limit
  spent_u64 : isU64 s.spent
  reserved_u64 : isU64 s.reserved
  nonce_u64 : isU64 s.nonce
  cap_ok : s.spent + s.reserved ≤ s.limit

/-- Explicit u64 bounds on Proposal fields. -/
structure BoundedProposal (p : Proposal) : Prop where
  tool_u64 : isU64 p.toolId
  action_u64 : isU64 p.actionKind
  nonce_u64 : isU64 p.nonce
  amount_u64 : isU64 p.amount
  expires_u64 : isU64 p.expiresAt

/-- Admission guard: verified signer, admissible manifest capability, exact nonce without u64 wrap,
    trusted-clock expiry, positive amount, and remaining unreserved budget. -/
def Allowed (s : State) (ctx : AuthContext) (p : Proposal) : Prop :=
  ctx.verifiedSigner = s.agent ∧
  AdmissibleTool s.manifest p.toolId p.actionKind p.amount ∧
  p.nonce = s.nonce ∧
  s.nonce < maxU64 ∧
  ctx.trustedSlot ≤ p.expiresAt ∧
  0 < p.amount ∧
  s.spent + s.reserved + p.amount ≤ s.limit

instance (s : State) (ctx : AuthContext) (p : Proposal) : Decidable (Allowed s ctx p) := by
  unfold Allowed
  infer_instance

/-- Atomic reserve transition: reserves budget, advances nonce, and binds intent digest. -/
def reserve (s : State) (ctx : AuthContext) (p : Proposal) : State :=
  if Allowed s ctx p then
    { s with
      reserved := s.reserved + p.amount
      nonce := s.nonce + 1
      lastIntent := bindIntent s.manifestDigest p }
  else s

/-- Reconcile a completed reservation: move actual ≤ reserved into spent and clear reserved. -/
def reconcileCommit (s : State) (actual : Nat) : State :=
  if actual ≤ s.reserved then
    { s with spent := s.spent + actual, reserved := s.reserved - actual }
  else s

/-- Reconcile a cancelled/failed reservation: release reserved amount back to available budget. -/
def reconcileRelease (s : State) (amount : Nat) : State :=
  if amount ≤ s.reserved then
    { s with reserved := s.reserved - amount }
  else s

/-- Durable journal restart: persisted state is restored without resetting nonce or budget. -/
def restart (s : State) : State := s

inductive TraceOp where
  | reserve (ctx : AuthContext) (p : Proposal)
  | commit (actual : Nat)
  | release (amount : Nat)
  | restart

def applyOp (s : State) : TraceOp → State
  | .reserve ctx p => reserve s ctx p
  | .commit actual => reconcileCommit s actual
  | .release amount => reconcileRelease s amount
  | .restart => restart s

/-! ### Core M1 Theorems -/

theorem refused_unchanged (s : State) (ctx : AuthContext) (p : Proposal) (h : ¬ Allowed s ctx p) :
    reserve s ctx p = s := by
  simp [reserve, h]

theorem expired_refused (s : State) (ctx : AuthContext) (p : Proposal) (hexp : p.expiresAt < ctx.trustedSlot) :
    reserve s ctx p = s := by
  apply refused_unchanged
  intro ha
  have hslot : ctx.trustedSlot ≤ p.expiresAt := ha.2.2.2.2.1
  omega

theorem wrong_signer_refused (s : State) (ctx : AuthContext) (p : Proposal) (hsig : ctx.verifiedSigner ≠ s.agent) :
    reserve s ctx p = s := by
  apply refused_unchanged
  intro ha
  exact hsig ha.1

theorem inadmissible_tool_refused (s : State) (ctx : AuthContext) (p : Proposal)
    (htool : ¬ AdmissibleTool s.manifest p.toolId p.actionKind p.amount) :
    reserve s ctx p = s := by
  apply refused_unchanged
  intro ha
  exact htool ha.2.1

theorem identity_and_manifest_immutable (s : State) (op : TraceOp) :
    (applyOp s op).owner = s.owner ∧
    (applyOp s op).agent = s.agent ∧
    (applyOp s op).limit = s.limit ∧
    (applyOp s op).manifestDigest = s.manifestDigest ∧
    (applyOp s op).manifest = s.manifest := by
  cases op with
  | reserve ctx p =>
    simp only [applyOp, reserve]
    split <;> simp
  | commit actual =>
    simp only [applyOp, reconcileCommit]
    split <;> simp
  | release amount =>
    simp only [applyOp, reconcileRelease]
    split <;> simp
  | restart =>
    simp [applyOp, restart]

theorem nonce_monotone (s : State) (op : TraceOp) :
    s.nonce ≤ (applyOp s op).nonce := by
  cases op with
  | reserve ctx p =>
    simp only [applyOp, reserve]
    split <;> simp
  | commit actual =>
    simp only [applyOp, reconcileCommit]
    split <;> simp
  | release amount =>
    simp only [applyOp, reconcileRelease]
    split <;> simp
  | restart =>
    simp [applyOp, restart]

theorem admitted_nonce_strict (s : State) (ctx : AuthContext) (p : Proposal) (h : Allowed s ctx p) :
    (reserve s ctx p).nonce = s.nonce + 1 := by
  simp [reserve, h]

theorem no_replay_after_restart (s : State) (ctx ctx' : AuthContext) (p : Proposal) (h : Allowed s ctx p) :
    ¬ Allowed (restart (reserve s ctx p)) ctx' p := by
  intro ha
  have hn1 : p.nonce = s.nonce := h.2.2.1
  have hn2 : p.nonce = (restart (reserve s ctx p)).nonce := ha.2.2.1
  simp only [restart, admitted_nonce_strict s ctx p h] at hn2
  omega

theorem intent_bound_on_admit (s : State) (ctx : AuthContext) (p : Proposal) (h : Allowed s ctx p) :
    (reserve s ctx p).lastIntent = bindIntent s.manifestDigest p := by
  simp [reserve, h]

theorem reserve_preserves_valid (s : State) (ctx : AuthContext) (p : Proposal) (hv : ValidState s) :
    ValidState (reserve s ctx p) := by
  unfold reserve
  split
  · rename_i ha
    have hlim := hv.limit_u64
    have hsp := hv.spent_u64
    have hres := hv.reserved_u64
    have hnon := hv.nonce_u64
    have hcap := hv.cap_ok
    have hnw : s.nonce < maxU64 := ha.2.2.2.1
    have hbud : s.spent + s.reserved + p.amount ≤ s.limit := ha.2.2.2.2.2.2
    refine ⟨hlim, hsp, ?_, ?_, ?_⟩
    · simp only [isU64] at *; omega
    · simp only [isU64] at *; omega
    · simp only []; omega
  · exact hv

theorem commit_preserves_valid (s : State) (actual : Nat) (hv : ValidState s) :
    ValidState (reconcileCommit s actual) := by
  unfold reconcileCommit
  split
  · rename_i hle
    have hlim := hv.limit_u64
    have hsp := hv.spent_u64
    have hres := hv.reserved_u64
    have hnon := hv.nonce_u64
    have hcap := hv.cap_ok
    refine ⟨hlim, ?_, ?_, hnon, ?_⟩
    · simp only [isU64] at *; omega
    · simp only [isU64] at *; omega
    · simp only []; omega
  · exact hv

theorem release_preserves_valid (s : State) (amount : Nat) (hv : ValidState s) :
    ValidState (reconcileRelease s amount) := by
  unfold reconcileRelease
  split
  · rename_i hle
    have hlim := hv.limit_u64
    have hsp := hv.spent_u64
    have hres := hv.reserved_u64
    have hnon := hv.nonce_u64
    have hcap := hv.cap_ok
    refine ⟨hlim, hsp, ?_, hnon, ?_⟩
    · simp only [isU64] at *; omega
    · simp only []; omega
  · exact hv

theorem trace_preserves_valid (ops : List TraceOp) (s : State) (hv : ValidState s) :
    ValidState (ops.foldl applyOp s) := by
  induction ops generalizing s with
  | nil => exact hv
  | cons op ops ih =>
    apply ih
    cases op with
    | reserve ctx p => exact reserve_preserves_valid s ctx p hv
    | commit actual => exact commit_preserves_valid s actual hv
    | release amount => exact release_preserves_valid s amount hv
    | restart => exact hv

theorem trace_cap_and_u64_bound (ops : List TraceOp) (s : State) (hv : ValidState s) :
    (ops.foldl applyOp s).spent + (ops.foldl applyOp s).reserved ≤ s.limit ∧
    isU64 (ops.foldl applyOp s).spent ∧
    isU64 (ops.foldl applyOp s).reserved ∧
    isU64 (ops.foldl applyOp s).nonce := by
  have hvalid := trace_preserves_valid ops s hv
  have hlim_eq : ∀ (os : List TraceOp) (st : State), (os.foldl applyOp st).limit = st.limit := by
    intro os
    induction os with
    | nil => intro st; rfl
    | cons o os ih =>
      intro st
      simp only [List.foldl]
      rw [ih (applyOp st o)]
      exact (identity_and_manifest_immutable st o).2.2.1
  have hl := hlim_eq ops s
  refine ⟨?_, hvalid.spent_u64, hvalid.reserved_u64, hvalid.nonce_u64⟩
  rw [← hl]
  exact hvalid.cap_ok

end CrustAgentM1
