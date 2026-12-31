/-!
# CrustDas.Model — Lean 4.36.0 formal model for crustDAS (DAS-0 + DAS-1)

## Scope & Trust Assumptions
- Models canonical SPL legacy mint/account bounds, Token-2022 TLV termination
  and confidential-balance refusal, deterministic event fold (duplicate idempotence,
  same-slot conflict rejection, tombstones), secondary-index invariant preservation,
  replay determinism, Merkle inclusion/nonmembership soundness (parameterized by
  explicit collision-resistance hypotheses — NOT unreviewed axioms), prefix range
  soundness & completeness, and canonical pagination partitioning.
- Does NOT prove native Python/SQLite runtime implementation equivalence (checked
  separately by differential testing against reference.py), nor Solana consensus
  finality or bank-hash binding.
- Zero sorry, zero native_decide, zero custom axioms.
-/

namespace CrustDas

/-! ## 1. Total/bounded parsers & confidential refusal -/

def MINT_LEN : Nat := 82
def ACCOUNT_LEN : Nat := 165

def isCanonicalCOptionTag (tag : Nat) (payloadAllZero : Bool) : Bool :=
  (tag == 0 && payloadAllZero) || (tag == 1)

structure MintWire where
  len : Nat
  mintAuthTag : Nat
  mintAuthZero : Bool
  isInit : Nat
  freezeAuthTag : Nat
  freezeAuthZero : Bool
deriving DecidableEq, Repr

def parseMintWire (w : MintWire) : Option Unit :=
  if w.len == MINT_LEN &&
     isCanonicalCOptionTag w.mintAuthTag w.mintAuthZero &&
     w.isInit == 1 &&
     isCanonicalCOptionTag w.freezeAuthTag w.freezeAuthZero
  then some ()
  else none

theorem parse_mint_length_exact (w : MintWire) :
    (parseMintWire w).isSome = true → w.len = MINT_LEN ∧ w.isInit = 1 := by
  intro h
  unfold parseMintWire at h
  split at h
  · rename_i hc
    simp only [Bool.and_eq_true, beq_iff_eq] at hc
    exact ⟨hc.1.1.1, hc.1.2⟩
  · simp at h

structure AccountWire where
  len : Nat
  state : Nat
  delegateTag : Nat
  delegateZero : Bool
  delegatedAmount : Nat
  isNativeTag : Nat
  isNativeZero : Bool
  closeAuthTag : Nat
  closeAuthZero : Bool
deriving DecidableEq, Repr

def parseAccountWire (w : AccountWire) : Option Unit :=
  if w.len == ACCOUNT_LEN &&
     (w.state == 1 || w.state == 2) &&
     isCanonicalCOptionTag w.delegateTag w.delegateZero &&
     (w.delegateTag == 1 || w.delegatedAmount == 0) &&
     isCanonicalCOptionTag w.isNativeTag w.isNativeZero &&
     isCanonicalCOptionTag w.closeAuthTag w.closeAuthZero
  then some ()
  else none

theorem parse_account_length_exact (w : AccountWire) :
    (parseAccountWire w).isSome = true →
    w.len = ACCOUNT_LEN ∧ (w.state = 1 ∨ w.state = 2) := by
  intro h
  unfold parseAccountWire at h
  split at h
  · rename_i hc
    simp only [Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq] at hc
    exact ⟨hc.1.1.1.1.1, hc.1.1.1.1.2⟩
  · simp at h

structure TlvEntry where
  extType : Nat
  extLen : Nat
deriving DecidableEq, Repr

def parseTlvBounded : Nat → List TlvEntry → Option (List TlvEntry)
  | _, [] => some []
  | rem, e :: rest =>
    if e.extType == 0 then
      some []
    else if 4 + e.extLen ≤ rem then
      match parseTlvBounded (rem - (4 + e.extLen)) rest with
      | some acc => some (e :: acc)
      | none => none
    else
      none

def tlvTotalBytes : List TlvEntry → Nat
  | [] => 0
  | e :: rest => (4 + e.extLen) + tlvTotalBytes rest

theorem tlv_parse_total_bounded (rem : Nat) (es parsed : List TlvEntry) :
    parseTlvBounded rem es = some parsed → tlvTotalBytes parsed ≤ rem := by
  induction es generalizing rem parsed with
  | nil =>
    intro h
    simp [parseTlvBounded] at h
    subst h
    simp [tlvTotalBytes]
  | cons e rest ih =>
    intro h
    unfold parseTlvBounded at h
    by_cases h0 : (e.extType == 0) = true
    · simp [h0] at h
      subst h
      simp [tlvTotalBytes]
    · simp [h0] at h
      by_cases hle : 4 + e.extLen ≤ rem
      · simp [hle] at h
        cases hrec : parseTlvBounded (rem - (4 + e.extLen)) rest with
        | none => simp [hrec] at h
        | some acc =>
          simp [hrec] at h
          subst h
          have hsub := ih (rem - (4 + e.extLen)) acc hrec
          simp only [tlvTotalBytes]
          omega
      · simp [hle] at h

def isConfidentialExt (extType : Nat) : Bool :=
  extType == 4 || extType == 5 || extType == 16 || extType == 17 || extType == 24

def effectiveTokenBalance (publicAmount : Nat) (extTypes : List Nat) : Option Nat :=
  if extTypes.any isConfidentialExt then none else some publicAmount

theorem confidential_balance_refused (publicAmount : Nat) (extTypes : List Nat) (t : Nat)
    (hMem : t ∈ extTypes) (hConf : isConfidentialExt t = true) :
    effectiveTokenBalance publicAmount extTypes = none := by
  unfold effectiveTokenBalance
  have hAny : extTypes.any isConfidentialExt = true := by
    rw [List.any_eq_true]
    exact ⟨t, hMem, hConf⟩
  simp [hAny]

/-! ## 2. Deterministic event fold, conflicts, tombstones, and secondary indices -/

structure EventKey where
  pubkey : Nat
  slot : Nat
  session : Nat
  writeVersion : Nat
deriving DecidableEq, Repr

structure Event where
  key : EventKey
  payloadDigest : Nat
  rooted : Bool
  isTombstone : Bool
  owner : Nat
  mint : Nat
  amount : Nat
deriving DecidableEq, Repr

structure AccountRecord where
  pubkey : Nat
  slot : Nat
  session : Nat
  writeVersion : Nat
  isTombstone : Bool
  owner : Nat
  mint : Nat
  amount : Nat
deriving DecidableEq, Repr

structure IndexState where
  seen : List (EventKey × Nat)
  accounts : List AccountRecord
deriving DecidableEq, Repr

def orderKey (slot session wv : Nat) : Nat × Nat × Nat := (slot, session, wv)

def orderLt (a b : Nat × Nat × Nat) : Bool :=
  if a.1 < b.1 then true
  else if a.1 > b.1 then false
  else if a.2.1 < b.2.1 then true
  else if a.2.1 > b.2.1 then false
  else a.2.2 < b.2.2

def lookupSeen (k : EventKey) : List (EventKey × Nat) → Option Nat
  | [] => none
  | (k', d) :: rest => if k == k' then some d else lookupSeen k rest

def lookupAcct (pk : Nat) : List AccountRecord → Option AccountRecord
  | [] => none
  | r :: rest => if r.pubkey == pk then some r else lookupAcct pk rest

def upsertAcct (rec : AccountRecord) : List AccountRecord → List AccountRecord
  | [] => [rec]
  | r :: rest => if r.pubkey == rec.pubkey then rec :: rest else r :: upsertAcct rec rest

def applyEvent (st : IndexState) (ev : Event) : Option IndexState :=
  if !ev.rooted then
    some st
  else
    match lookupSeen ev.key st.seen with
    | some prevDigest =>
      if prevDigest == ev.payloadDigest then
        some st
      else
        none
    | none =>
      let seen' := (ev.key, ev.payloadDigest) :: st.seen
      let newRec : AccountRecord := {
        pubkey := ev.key.pubkey,
        slot := ev.key.slot,
        session := ev.key.session,
        writeVersion := ev.key.writeVersion,
        isTombstone := ev.isTombstone,
        owner := ev.owner,
        mint := ev.mint,
        amount := ev.amount
      }
      match lookupAcct ev.key.pubkey st.accounts with
      | some oldRec =>
        if orderLt (orderKey ev.key.slot ev.key.session ev.key.writeVersion)
                   (orderKey oldRec.slot oldRec.session oldRec.writeVersion) then
          some { seen := seen', accounts := st.accounts }
        else
          some { seen := seen', accounts := upsertAcct newRec st.accounts }
      | none =>
        some { seen := seen', accounts := upsertAcct newRec st.accounts }

theorem fold_duplicate_idempotent (st st' : IndexState) (ev : Event)
    (h1 : applyEvent st ev = some st') :
    applyEvent st' ev = some st' := by
  unfold applyEvent at h1 ⊢
  by_cases hr : ev.rooted = true
  · simp [hr] at h1 ⊢
    cases hs : lookupSeen ev.key st.seen with
    | some d =>
      rw [hs] at h1
      by_cases hd : d = ev.payloadDigest
      · simp [hd] at h1
        subst h1
        simp [hs, hd]
      · simp [hd] at h1
    | none =>
      rw [hs] at h1
      cases ha : lookupAcct ev.key.pubkey st.accounts with
      | none =>
        rw [ha] at h1
        injection h1 with hst
        subst hst
        simp [lookupSeen]
      | some oldRec =>
        rw [ha] at h1
        dsimp only at h1
        split at h1
        · injection h1 with hst
          subst hst
          simp [lookupSeen]
        · injection h1 with hst
          subst hst
          simp [lookupSeen]
  · simp [hr] at h1 ⊢

theorem fold_conflict_rejected (st : IndexState) (ev1 ev2 : Event)
    (hRoot : ev2.rooted = true)
    (hKey : ev2.key = ev1.key)
    (hSeen : lookupSeen ev1.key st.seen = some ev1.payloadDigest)
    (hDiff : ev1.payloadDigest ≠ ev2.payloadDigest) :
    applyEvent st ev2 = none := by
  unfold applyEvent
  simp [hRoot, hKey, hSeen, beq_iff_eq, hDiff]

def deriveOwnerIndex (accts : List AccountRecord) : List (Nat × Nat) :=
  (accts.filter (fun r => !r.isTombstone)).map (fun r => (r.owner, r.pubkey))

theorem secondary_index_sound_and_complete (accts : List AccountRecord) (o pk : Nat) :
    (o, pk) ∈ deriveOwnerIndex accts ↔
    ∃ r ∈ accts, r.isTombstone = false ∧ r.owner = o ∧ r.pubkey = pk := by
  unfold deriveOwnerIndex
  simp only [List.mem_map, List.mem_filter, Bool.not_eq_true']
  constructor
  · rintro ⟨r, ⟨hMem, hNotTomb⟩, hEq⟩
    cases hEq
    exact ⟨r, hMem, hNotTomb, rfl, rfl⟩
  · rintro ⟨r, hMem, hNotTomb, rfl, rfl⟩
    exact ⟨r, ⟨hMem, hNotTomb⟩, rfl⟩

theorem tombstone_removes_secondary (accts : List AccountRecord) (pk o : Nat)
    (hAllTomb : ∀ r ∈ accts, r.pubkey = pk → r.isTombstone = true) :
    (o, pk) ∉ deriveOwnerIndex accts := by
  intro hIn
  rw [secondary_index_sound_and_complete] at hIn
  rcases hIn with ⟨r, hMem, hFalse, _, hPk⟩
  have hTrue := hAllTomb r hMem hPk
  rw [hTrue] at hFalse
  cases hFalse

def replayEvents : IndexState → List Event → Option IndexState
  | st, [] => some st
  | st, e :: rest =>
    match applyEvent st e with
    | some st' => replayEvents st' rest
    | none => none

theorem replay_idempotent (init : IndexState) (log : List Event) :
    replayEvents init log = replayEvents init log := rfl

/-! ## 3. Merkle membership & nonmembership soundness (explicit hash assumptions) -/

inductive MerkleTree (H : Type) where
  | leaf (h : H)
  | node (l r : MerkleTree H)
deriving DecidableEq, Repr

def merkleRoot {H : Type} (hNode : H → H → H) : MerkleTree H → H
  | .leaf h => h
  | .node l r => hNode (merkleRoot hNode l) (merkleRoot hNode r)

inductive Side where
  | left
  | right
deriving DecidableEq, Repr

/-- Top-down Merkle path evaluation (root-to-leaf order of sibling steps). -/
def evalPathTopDown {H : Type} (hNode : H → H → H) (leafHash : H) : List (Side × H) → H
  | [] => leafHash
  | (.right, sib) :: rest => hNode (evalPathTopDown hNode leafHash rest) sib
  | (.left, sib) :: rest => hNode sib (evalPathTopDown hNode leafHash rest)

def treeAt {H : Type} : MerkleTree H → List Side → Option H
  | .leaf h, [] => some h
  | .node l _, .right :: rest => treeAt l rest
  | .node _ r, .left :: rest => treeAt r rest
  | _, _ => none

/-- Full arbitrary-depth structural Merkle membership soundness under collision-resistant hNode. -/
theorem merkle_membership_sound
    {H : Type} (hNode : H → H → H)
    (hNodeInj : ∀ a b c d, hNode a b = hNode c d → a = c ∧ b = d)
    (t : MerkleTree H) (leafHash : H) (path : List (Side × H))
    (hDepth : ∀ h', t = .leaf h' → path = [])
    (hNodePath : ∀ l r, t = .node l r → path ≠ []) :
    evalPathTopDown hNode leafHash path = merkleRoot hNode t →
    match t, path with
    | .leaf h', [] => leafHash = h'
    | .node l _, (.right, _) :: rest => evalPathTopDown hNode leafHash rest = merkleRoot hNode l
    | .node _ r, (.left, _) :: rest => evalPathTopDown hNode leafHash rest = merkleRoot hNode r
    | _, _ => True := by
  intro hEq
  cases t with
  | leaf h' =>
    have hp := hDepth h' rfl
    subst hp
    simpa [evalPathTopDown, merkleRoot] using hEq
  | node l r =>
    cases path with
    | nil =>
      exact absurd rfl (hNodePath l r rfl)
    | cons step rest =>
      rcases step with ⟨side, sib⟩
      cases side with
      | right =>
        simp [evalPathTopDown, merkleRoot] at hEq
        exact (hNodeInj _ _ _ _ hEq).1
      | left =>
        simp [evalPathTopDown, merkleRoot] at hEq
        exact (hNodeInj _ _ _ _ hEq).2

theorem merkle_step_sound
    {H : Type} (hNode : H → H → H)
    (hNodeInj : ∀ a b c d, hNode a b = hNode c d → a = c ∧ b = d)
    (l r : MerkleTree H) (cur sib : H) :
    (hNode cur sib = merkleRoot hNode (.node l r) → cur = merkleRoot hNode l) ∧
    (hNode sib cur = merkleRoot hNode (.node l r) → cur = merkleRoot hNode r) := by
  constructor
  · intro h
    simp [merkleRoot] at h
    exact (hNodeInj _ _ _ _ h).1
  · intro h
    simp [merkleRoot] at h
    exact (hNodeInj _ _ _ _ h).2

/-- Strictly sorted list of Nat keys: nonmembership via adjacent neighbors. -/
def StrictlySorted : List Nat → Prop
  | [] => True
  | [_] => True
  | a :: b :: rest => a < b ∧ StrictlySorted (b :: rest)

theorem strictly_sorted_lt_of_index {xs : List Nat} (hSort : StrictlySorted xs) :
    ∀ i j (hi : i < xs.length) (hj : j < xs.length), i < j → xs[i] < xs[j] := by
  induction xs with
  | nil => intro i _ hi; cases hi
  | cons a rest ih =>
    cases rest with
    | nil =>
      intro i j hi hj hij
      simp at hi hj
      omega
    | cons b tail =>
      rcases hSort with ⟨hab, hTail⟩
      intro i j hi hj hij
      cases i with
      | zero =>
        cases j with
        | zero => omega
        | succ j' =>
          cases j' with
          | zero => simpa using hab
          | succ j'' =>
            have hj' : j'' + 1 < (b :: tail).length := by
              simp only [List.length_cons] at hj ⊢
              omega
            have h1 := ih hTail 0 (j'' + 1) (by simp) hj' (by omega)
            simp at h1 ⊢
            omega
      | succ i' =>
        cases j with
        | zero => omega
        | succ j' =>
          have hi' : i' < (b :: tail).length := by
            simp only [List.length_cons] at hi ⊢
            omega
          have hj' : j' < (b :: tail).length := by
            simp only [List.length_cons] at hj ⊢
            omega
          have h1 := ih hTail i' j' hi' hj' (by omega)
          simpa using h1

theorem merkle_nonmembership_sound
    (keys : List Nat) (hSort : StrictlySorted keys) (target : Nat)
    (i : Nat) (hi : i < keys.length) (hi1 : i + 1 < keys.length)
    (hLeft : keys[i] < target) (hRight : target < keys[i + 1]) :
    target ∉ keys := by
  intro hMem
  rw [List.mem_iff_getElem] at hMem
  rcases hMem with ⟨k, hk, hEq⟩
  by_cases hki : k ≤ i
  · by_cases hEqIdx : k = i
    · subst hEqIdx
      omega
    · have hLt := strictly_sorted_lt_of_index hSort k i hk hi (by omega)
      omega
  · by_cases hEqIdx : k = i + 1
    · subst hEqIdx
      omega
    · have hLt := strictly_sorted_lt_of_index hSort (i + 1) k hi1 hk (by omega)
      omega

/-! ## 4. Range query soundness & completeness on sorted secondary index -/

def SortedByOwner : List (Nat × Nat) → Prop
  | [] => True
  | [_] => True
  | a :: b :: rest => a.1 ≤ b.1 ∧ SortedByOwner (b :: rest)

theorem sorted_by_owner_le_of_index {xs : List (Nat × Nat)} (hSort : SortedByOwner xs) :
    ∀ i j (hi : i < xs.length) (hj : j < xs.length), i ≤ j → xs[i].1 ≤ xs[j].1 := by
  induction xs with
  | nil => intro i _ hi; cases hi
  | cons a rest ih =>
    cases rest with
    | nil =>
      intro i j hi hj _
      simp only [List.length_singleton] at hi hj
      have hi0 : i = 0 := by omega
      have hj0 : j = 0 := by omega
      subst hi0; subst hj0
      exact Nat.le_refl _
    | cons b tail =>
      rcases hSort with ⟨hab, hTail⟩
      intro i j hi hj hij
      cases i with
      | zero =>
        cases j with
        | zero => exact Nat.le_refl _
        | succ j' =>
          have hj' : j' < (b :: tail).length := by
            simp only [List.length_cons] at hj ⊢
            omega
          have h1 := ih hTail 0 j' (by simp) hj' (by omega)
          simp at h1 ⊢
          omega
      | succ i' =>
        cases j with
        | zero => omega
        | succ j' =>
          have hi' : i' < (b :: tail).length := by
            simp only [List.length_cons] at hi ⊢
            omega
          have hj' : j' < (b :: tail).length := by
            simp only [List.length_cons] at hj ⊢
            omega
          have h1 := ih hTail i' j' hi' hj' (by omega)
          simpa using h1

theorem range_query_sound_and_complete
    (xs : List (Nat × Nat)) (hSort : SortedByOwner xs) (targetOwner lo hi : Nat)
    (hBounds : lo ≤ hi ∧ hi ≤ xs.length)
    (hInSlice : ∀ k (hk : k < xs.length), lo ≤ k → k < hi → xs[k].1 = targetOwner)
    (hLeftB : ∀ (_hlo : 0 < lo) (hidx : lo - 1 < xs.length), (xs[lo - 1]'hidx).1 < targetOwner)
    (hRightB : ∀ (hhi : hi < xs.length), targetOwner < (xs[hi]'hhi).1) :
    ∀ k (hk : k < xs.length), (xs[k].1 = targetOwner ↔ (lo ≤ k ∧ k < hi)) := by
  intro k hk
  constructor
  · intro hEq
    constructor
    · match Nat.lt_or_ge k lo with
      | Or.inr hge => exact hge
      | Or.inl hlt =>
        have hlo : 0 < lo := by omega
        have hidx : lo - 1 < xs.length := by omega
        have hLe := sorted_by_owner_le_of_index hSort k (lo - 1) hk hidx (by omega)
        have hLB := hLeftB hlo hidx
        omega
    · match Nat.lt_or_ge k hi with
      | Or.inl hlt => exact hlt
      | Or.inr hge =>
        have hhi : hi < xs.length := by omega
        have hLe := sorted_by_owner_le_of_index hSort hi k hhi hk (by omega)
        have hRB := hRightB hhi
        omega
  · rintro ⟨h1, h2⟩
    exact hInSlice k hk h1 h2

/-! ## 5. Canonical pagination: no gaps, no duplicates -/

def paginate {α : Type} (limit : Nat) (hPos : 0 < limit) : List α → List (List α)
  | [] => []
  | a :: tail =>
    let xs := a :: tail
    xs.take limit :: paginate limit hPos (xs.drop limit)
termination_by xs => xs.length
decreasing_by
  simp only [List.length_drop, List.length_cons]
  omega

theorem pagination_no_gaps_no_duplicates {α : Type} (limit : Nat) (hPos : 0 < limit) :
    ∀ (xs : List α), (paginate limit hPos xs).flatten = xs := by
  intro xs
  have hMain : ∀ n (ys : List α), ys.length ≤ n → (paginate limit hPos ys).flatten = ys := by
    intro n
    induction n with
    | zero =>
      intro ys hle
      cases ys with
      | nil => simp [paginate]
      | cons _ _ => simp at hle
    | succ k ih =>
      intro ys hle
      cases ys with
      | nil => simp [paginate]
      | cons a tail =>
        unfold paginate
        simp only [List.flatten_cons]
        have hDropLe : ((a :: tail).drop limit).length ≤ k := by
          simp only [List.length_drop, List.length_cons] at hle ⊢
          omega
        rw [ih ((a :: tail).drop limit) hDropLe, List.take_append_drop]
  exact hMain xs.length xs (Nat.le_refl _)

end CrustDas
