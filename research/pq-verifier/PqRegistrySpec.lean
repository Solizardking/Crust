/-!
Independent Lean 4.36.0 reference specification for the CLAWD PQ Key Registry
account decoder, canonical 208-byte intent body serialization, odd-carry Merkle
inclusion proof shape, and registry-intent verification state machine.

Written independently from the Rust `clawd-pq-verifier` v0.2 contract
(Solizardking/pQ-verifier).

Explicit proof scope & assumptions:
- Proves bounded parser safety, canonicality, check precedence, atomic single
  nonce advancement on ok, zero nonce mutation on any failure, replay rejection,
  policy conjunction, and fail-closed refusal when a scheme is unsupported.
- Cryptographic primitives (SHA-256 collision resistance, ML-DSA / SLH-DSA /
  FN-DSA signature unforgeability) are modeled as abstract external parameters,
  NOT proved here.
- Does NOT prove sBPF/x86_64 compiler soundness, constant-time execution,
  Solana RPC/PDA provenance, or FIPS 204/205/206 certification.
-/

namespace CrustPqRegistrySpec

abbrev maxU64 : Nat := 18446744073709551615
abbrev maxKeys : Nat := 8
abbrev recordLen : Nat := 120

/-! ### 1. Registrable schemes (mainnet program 4Qsunq...Dkig, source 9eeb6f0) -/

def isRegistrableScheme (id : Nat) : Bool :=
  id == 1 || id == 16 || id == 17 || id == 32

def schemePkLen (id : Nat) : Nat :=
  if id == 1 then 897
  else if id == 16 || id == 17 then 32
  else if id == 32 then 1312
  else 0

def schemeSigLen (id : Nat) : Nat :=
  if id == 1 then 666
  else if id == 16 || id == 17 then 7856
  else if id == 32 then 2420
  else 0

theorem mldsa65_not_registrable : isRegistrableScheme 0x0021 = false := rfl

theorem registrable_has_nonzero_lengths (id : Nat) :
    isRegistrableScheme id = true → schemePkLen id > 0 ∧ schemeSigLen id > 0 := by
  intro h
  unfold isRegistrableScheme at h
  simp only [Bool.or_eq_true, beq_iff_eq] at h
  rcases h with ((h | h) | h) | h <;> subst h <;> decide

/-! ### 2. Exact little-endian u16 / u64 encoding & round-trip -/

def byteAt (bs : List Nat) (i : Nat) : Nat :=
  bs.getD i 0

def readU16LE (bs : List Nat) (off : Nat) : Nat :=
  byteAt bs off + byteAt bs (off + 1) * 256

def readU64LE (bs : List Nat) (off : Nat) : Nat :=
  byteAt bs off
    + byteAt bs (off + 1) * 256
    + byteAt bs (off + 2) * 65536
    + byteAt bs (off + 3) * 16777216
    + byteAt bs (off + 4) * 4294967296
    + byteAt bs (off + 5) * 1099511627776
    + byteAt bs (off + 6) * 281474976710656
    + byteAt bs (off + 7) * 72057594037927936

def u64ToLeBytes (v : Nat) : List Nat :=
  [ v % 256,
    (v / 256) % 256,
    (v / 65536) % 256,
    (v / 16777216) % 256,
    (v / 4294967296) % 256,
    (v / 1099511627776) % 256,
    (v / 281474976710656) % 256,
    (v / 72057594037927936) % 256 ]

theorem u64ToLeBytes_length (v : Nat) : (u64ToLeBytes v).length = 8 := rfl

theorem readU64LE_u64ToLeBytes (v : Nat) (hv : v ≤ maxU64) :
    readU64LE (u64ToLeBytes v) 0 = v := by
  unfold readU64LE u64ToLeBytes byteAt maxU64 at *
  simp [List.getD]
  omega

theorem u64ToLeBytes_injective (a b : Nat) (ha : a ≤ maxU64) (hb : b ≤ maxU64)
    (h : u64ToLeBytes a = u64ToLeBytes b) : a = b := by
  have h1 := readU64LE_u64ToLeBytes a ha
  have h2 := readU64LE_u64ToLeBytes b hb
  rw [← h1, ← h2, h]

/-! ### 3. Canonical 120-byte registry account decoder -/

inductive RecordError where
  | badLength
  | badDiscriminator
  | badVersion
  | badKeyCount
  | nonZeroReserved
  | nonZeroPadding
  | badSchemes
  | slotOrder
  deriving DecidableEq, Repr

structure DecodedRecord where
  authority : List Nat
  commitment : List Nat
  schemes : List Nat
  deposit : Nat
  registeredSlot : Nat
  updatedSlot : Nat
  deriving DecidableEq, Repr

def expectedDiscriminator : List Nat := [67, 76, 87, 68, 80, 81, 75, 82]

def allZeroRange (bs : List Nat) (start len : Nat) : Bool :=
  (List.range len).all (fun i => byteAt bs (start + i) == 0)

def extractSchemes (bs : List Nat) (n : Nat) : List Nat :=
  (List.range n).map (fun i => readU16LE bs (80 + 2 * i))

def strictlyAscending : List Nat → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => (a < b) && strictlyAscending (b :: rest)

def schemesValid (schemes : List Nat) : Bool :=
  schemes.all isRegistrableScheme && strictlyAscending schemes

def decodeRecord120 (bs : List Nat) : Except RecordError DecodedRecord :=
  if bs.length != recordLen then .error .badLength
  else if bs.take 8 != expectedDiscriminator then .error .badDiscriminator
  else if byteAt bs 8 != 1 then .error .badVersion
  else if byteAt bs 9 == 0 || byteAt bs 9 > maxKeys then .error .badKeyCount
  else if !allZeroRange bs 10 6 then .error .nonZeroReserved
  else if !allZeroRange bs (80 + 2 * byteAt bs 9) (16 - 2 * byteAt bs 9) then .error .nonZeroPadding
  else if !schemesValid (extractSchemes bs (byteAt bs 9)) then .error .badSchemes
  else if readU64LE bs 104 > readU64LE bs 112 then .error .slotOrder
  else .ok {
    authority := (bs.drop 16).take 32,
    commitment := (bs.drop 48).take 32,
    schemes := extractSchemes bs (byteAt bs 9),
    deposit := readU64LE bs 96,
    registeredSlot := readU64LE bs 104,
    updatedSlot := readU64LE bs 112,
  }

theorem decodeRecord120_bad_length (bs : List Nat) (h : bs.length ≠ recordLen) :
    decodeRecord120 bs = .error .badLength := by
  unfold decodeRecord120
  have hb : (bs.length != recordLen) = true := by simp [h]
  simp [hb]

theorem decodeRecord120_canonical (bs : List Nat) (rec : DecodedRecord)
    (h : decodeRecord120 bs = .ok rec) :
    bs.length = recordLen ∧
    1 ≤ rec.schemes.length ∧
    rec.schemes.length ≤ maxKeys ∧
    rec.registeredSlot ≤ rec.updatedSlot ∧
    schemesValid rec.schemes = true := by
  unfold decodeRecord120 at h
  split at h; · cases h
  rename_i hlen
  split at h; · cases h
  split at h; · cases h
  split at h; · cases h
  rename_i hn
  split at h; · cases h
  split at h; · cases h
  split at h; · cases h
  rename_i hsch
  split at h; · cases h
  rename_i hslot
  cases h
  have hlen' : bs.length = recordLen := by simpa using hlen
  have hsch' : schemesValid (extractSchemes bs (byteAt bs 9)) = true := by simpa using hsch
  have hslot' : readU64LE bs 104 ≤ readU64LE bs 112 := by omega
  have hn1 : byteAt bs 9 ≠ 0 := by intro hz; apply hn; simp [hz]
  have hn2 : ¬ byteAt bs 9 > maxKeys := by intro hgt; apply hn; simp [hgt]
  refine ⟨hlen', ?_, ?_, hslot', hsch'⟩
  · simp [extractSchemes]; omega
  · simp [extractSchemes]; omega

/-! ### 4. Canonical 208-byte intent payload serialization -/

structure IntentBody where
  genesis : List Nat
  registry : List Nat
  verifier : List Nat
  authority : List Nat
  commitment : List Nat
  actionDigest : List Nat
  nonce : Nat
  expiresSlot : Nat
  deriving DecidableEq, Repr

def IntentBody.wellFormed (i : IntentBody) : Prop :=
  i.genesis.length = 32 ∧
  i.registry.length = 32 ∧
  i.verifier.length = 32 ∧
  i.authority.length = 32 ∧
  i.commitment.length = 32 ∧
  i.actionDigest.length = 32 ∧
  i.nonce ≤ maxU64 ∧
  i.expiresSlot ≤ maxU64

def serializeIntentBody (i : IntentBody) : List Nat :=
  i.genesis ++ i.registry ++ i.verifier ++ i.authority ++ i.commitment ++ i.actionDigest
    ++ u64ToLeBytes i.nonce ++ u64ToLeBytes i.expiresSlot

theorem serializeIntentBody_length (i : IntentBody) (hw : i.wellFormed) :
    (serializeIntentBody i).length = 208 := by
  rcases hw with ⟨h1, h2, h3, h4, h5, h6, _, _⟩
  simp [serializeIntentBody, u64ToLeBytes, h1, h2, h3, h4, h5, h6]

private theorem append_eq_of_length_eq {α : Type} {a b c d : List α}
    (hlen : a.length = c.length) (heq : a ++ b = c ++ d) : a = c ∧ b = d := by
  have ha : a = c := by
    have := congrArg (List.take a.length) heq
    rw [List.take_left, hlen, List.take_left] at this
    exact this
  have hb : b = d := by
    have := congrArg (List.drop a.length) heq
    rw [List.drop_left, hlen, List.drop_left] at this
    exact this
  exact ⟨ha, hb⟩

theorem serializeIntentBody_injective (a b : IntentBody)
    (ha : a.wellFormed) (hb : b.wellFormed)
    (h : serializeIntentBody a = serializeIntentBody b) : a = b := by
  rcases a with ⟨g1, r1, v1, au1, c1, ac1, n1, e1⟩
  rcases b with ⟨g2, r2, v2, au2, c2, ac2, n2, e2⟩
  dsimp only [IntentBody.wellFormed] at ha hb
  rcases ha with ⟨hg1, hr1, hv1, hau1, hc1, hac1, hn1, he1⟩
  rcases hb with ⟨hg2, hr2, hv2, hau2, hc2, hac2, hn2, he2⟩
  unfold serializeIntentBody at h
  simp only [List.append_assoc] at h
  have ⟨hg, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hr, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hv, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hau, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hc, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hac, h⟩ := append_eq_of_length_eq (by omega) h
  have ⟨hn, he⟩ := append_eq_of_length_eq (by simp [u64ToLeBytes]) h
  have hn' := u64ToLeBytes_injective n1 n2 hn1 hn2 hn
  have he' := u64ToLeBytes_injective e1 e2 he1 he2 he
  subst hg; subst hr; subst hv; subst hau; subst hc; subst hac; subst hn'; subst he'
  rfl

/-! ### 5. Odd-carry Merkle proof shape (MAX_KEYS = 8 => depth <= 3) -/

def merkleStep (cnt idx : Nat) : Option Bool :=
  let sib := if idx % 2 == 0 then idx + 1 else idx - 1
  if sib < cnt then some (idx % 2 == 1) else none

def merkleShapeAux : Nat → Nat → Nat → List Bool
  | 0, _, _ => []
  | fuel + 1, cnt, idx =>
      if cnt ≤ 1 then []
      else
        let rest := merkleShapeAux fuel ((cnt + 1) / 2) (idx / 2)
        match merkleStep cnt idx with
        | some isLeft => isLeft :: rest
        | none => rest

def merkleShape (keyCount index : Nat) : Option (List Bool) :=
  if keyCount == 0 || keyCount > maxKeys || index ≥ keyCount then none
  else some (merkleShapeAux 3 keyCount index)

theorem merkleShape_single_key : merkleShape 1 0 = some [] := rfl
theorem merkleShape_three_odd_carry : merkleShape 3 2 = some [true] := rfl
theorem merkleShape_out_of_bounds (n i : Nat) (h : i ≥ n) : merkleShape n i = none := by
  unfold merkleShape
  have : (i ≥ n) := h
  simp [h]

/-! ### 6. Registry-intent verification state machine & safety theorems -/

inductive Verdict where
  | ok
  | bindingMismatch
  | expired
  | nonceMismatch
  | nonceExhausted
  | policyMismatch
  | unregisteredKey
  | unsupported
  | signature
  deriving DecidableEq, Repr

structure CheckInputs where
  bindingOk : Bool
  currentSlot : Nat
  expiresSlot : Nat
  intentNonce : Nat
  nextNonce : Nat
  policyOk : Bool
  keysRegistered : Bool
  sigsSupported : Bool
  sigsValid : Bool
  deriving DecidableEq, Repr

def verifyVerdict (c : CheckInputs) : Verdict :=
  if !c.bindingOk then .bindingMismatch
  else if c.currentSlot > c.expiresSlot then .expired
  else if c.intentNonce != c.nextNonce then .nonceMismatch
  else if c.nextNonce == maxU64 then .nonceExhausted
  else if !c.policyOk then .policyMismatch
  else if !c.keysRegistered then .unregisteredKey
  else if !c.sigsSupported then .unsupported
  else if c.sigsValid then .ok
  else .signature

def nonceAfter (v : Verdict) (nextNonce : Nat) : Nat :=
  if v == .ok then nextNonce + 1 else nextNonce

def permitsLiveAuthorization (_v : Verdict) : Bool := false

theorem permits_live_auth_always_false (v : Verdict) :
    permitsLiveAuthorization v = false := rfl

theorem no_nonce_advance_on_failure (c : CheckInputs) (h : verifyVerdict c ≠ .ok) :
    nonceAfter (verifyVerdict c) c.nextNonce = c.nextNonce := by
  unfold nonceAfter
  have : (verifyVerdict c == .ok) = false := beq_false_of_ne h
  simp [this]

theorem ok_implies_full_policy_conjunction (c : CheckInputs)
    (hBound : c.nextNonce ≤ maxU64) (hOk : verifyVerdict c = .ok) :
    c.bindingOk = true ∧
    c.currentSlot ≤ c.expiresSlot ∧
    c.intentNonce = c.nextNonce ∧
    c.nextNonce < maxU64 ∧
    c.policyOk = true ∧
    c.keysRegistered = true ∧
    c.sigsSupported = true ∧
    c.sigsValid = true := by
  unfold verifyVerdict at hOk
  split at hOk; · cases hOk
  rename_i h1
  split at hOk; · cases hOk
  rename_i h2
  split at hOk; · cases hOk
  rename_i h3
  split at hOk; · cases hOk
  rename_i h4
  split at hOk; · cases hOk
  rename_i h5
  split at hOk; · cases hOk
  rename_i h6
  split at hOk; · cases hOk
  rename_i h7
  split at hOk
  · rename_i h8
    refine ⟨by simpa using h1, by omega, by simpa using h3, ?_, by simpa using h5, by simpa using h6, by simpa using h7, h8⟩
    have hne : c.nextNonce ≠ maxU64 := by simpa using h4
    omega
  · cases hOk

theorem atomic_once_advance_on_ok (c : CheckInputs)
    (hBound : c.nextNonce ≤ maxU64) (hOk : verifyVerdict c = .ok) :
    c.nextNonce < maxU64 ∧
    nonceAfter (verifyVerdict c) c.nextNonce = c.nextNonce + 1 ∧
    nonceAfter (verifyVerdict c) c.nextNonce ≤ maxU64 := by
  have hConj := ok_implies_full_policy_conjunction c hBound hOk
  have hlt := hConj.2.2.2.1
  refine ⟨hlt, ?_, ?_⟩
  · simp [nonceAfter, hOk]
  · simp [nonceAfter, hOk]; omega

theorem no_fallback_when_unsupported (c : CheckInputs) (h : c.sigsSupported = false) :
    verifyVerdict c ≠ .ok := by
  intro hOk
  unfold verifyVerdict at hOk
  repeat (split at hOk <;> try cases hOk)
  simp [h] at *

theorem replay_rejected_after_ok (c : CheckInputs)
    (hBound : c.nextNonce ≤ maxU64) (hOk : verifyVerdict c = .ok) :
    let next' := nonceAfter (verifyVerdict c) c.nextNonce
    let replay : CheckInputs := { c with nextNonce := next' }
    verifyVerdict replay = .nonceMismatch ∧
    nonceAfter (verifyVerdict replay) next' = next' := by
  have hConj := ok_implies_full_policy_conjunction c hBound hOk
  rcases hConj with ⟨hb, hexp, hnonce, hlt, _, _, _, _⟩
  dsimp only
  have hnext : nonceAfter (verifyVerdict c) c.nextNonce = c.nextNonce + 1 := by
    simp [nonceAfter, hOk]
  rw [hnext]
  have hv : verifyVerdict { c with nextNonce := c.nextNonce + 1 } = .nonceMismatch := by
    unfold verifyVerdict
    simp [hb, hnonce]
    omega
  exact ⟨hv, by simp [nonceAfter, hv]⟩

/-! ### 7. Axiom audit (must use only standard Lean axioms, zero sorry) -/
#print axioms decodeRecord120_canonical
#print axioms serializeIntentBody_injective
#print axioms ok_implies_full_policy_conjunction
#print axioms atomic_once_advance_on_ok
#print axioms no_nonce_advance_on_failure
#print axioms no_fallback_when_unsupported
#print axioms replay_rejected_after_ok

end CrustPqRegistrySpec
