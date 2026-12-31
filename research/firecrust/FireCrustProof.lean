/-
  FireCrustProof.lean — Lean 4.36.0 formal model for FireCrust bounded core invariants.
  Matches research/firecrust/firecrust_kernel.crust.
  All theorems proved with zero `sorry` and zero custom axioms.

  Scope boundary: proves the bounded arithmetic, span-range, UTF-8 boundary,
  scheduler budget, and fail-closed receipt-status invariants of the pure kernel.
  Does NOT claim to verify host TLS, DNS, OS sockets, or the full HTML parser.
-/

namespace FireCrust

def u64Max : Nat := 2 ^ 64 - 1

def addFits (a b : Nat) : Bool :=
  a <= u64Max && b <= u64Max - a

def spanValid (start stop docLen : Nat) : Bool :=
  start <= stop && stop <= docLen

def spanLen (start stop : Nat) : Nat :=
  if start <= stop then stop - start else 0

def spansDisjointOrdered (s1 e1 s2 e2 docLen : Nat) : Bool :=
  spanValid s1 e1 docLen && spanValid s2 e2 docLen && e1 <= s2

def utf8IsCont (b : Nat) : Bool :=
  128 <= b && b <= 191

def utf8SeqLen (b : Nat) : Nat :=
  if b <= 127 then 1
  else if 194 <= b && b <= 223 then 2
  else if 224 <= b && b <= 239 then 3
  else if 240 <= b && b <= 244 then 4
  else 0

def utf8BoundaryOk (pos docLen byteAtPos : Nat) : Bool :=
  if pos > docLen then false
  else if pos == docLen then true
  else !(utf8IsCont byteAtPos)

def budgetCheck (used delta maxBytes : Nat) : Nat :=
  if !(addFits used delta) then 1
  else if used + delta > maxBytes then 2
  else 0

def outputStep (used delta maxBytes : Nat) : Nat :=
  if budgetCheck used delta maxBytes == 0 then used + delta else used

def crawlCanSchedule
    (pagesStarted maxPages depth maxDepth inFlight maxConcurrency totalBytes maxTotalBytes : Nat) : Bool :=
  pagesStarted < maxPages
    && depth <= maxDepth
    && inFlight < maxConcurrency
    && totalBytes <= maxTotalBytes

def crawlRecordStart (pagesStarted maxPages : Nat) : Nat :=
  if pagesStarted < maxPages then pagesStarted + 1 else pagesStarted

def classifyReceiptStatus
    (policyAllowed inputOk outputTruncated spansOk hashesVerified : Bool) : Nat :=
  if !policyAllowed || !inputOk then 0
  else if outputTruncated || !spansOk then 1
  else if hashesVerified then 2
  else 3

-- 1. Span invariants: valid spans stay within docLen and have non-negative bounded length.
theorem spanValid_bounds (s e docLen : Nat) (h : spanValid s e docLen = true) :
    s <= e ∧ e <= docLen := by
  unfold spanValid at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  exact h

theorem spanLen_bounded (s e docLen : Nat) (h : spanValid s e docLen = true) :
    s + spanLen s e = e ∧ spanLen s e <= docLen := by
  have ⟨hse, hed⟩ := spanValid_bounds s e docLen h
  unfold spanLen
  simp only [hse, ↓reduceIte]
  omega

theorem spansDisjointOrdered_sound (s1 e1 s2 e2 docLen : Nat)
    (h : spansDisjointOrdered s1 e1 s2 e2 docLen = true) :
    s1 <= e1 ∧ e1 <= s2 ∧ s2 <= e2 ∧ e2 <= docLen := by
  unfold spansDisjointOrdered spanValid at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  omega

-- 2. UTF-8 invariants: continuation bytes never have a positive leading sequence length,
--    and valid boundaries are always <= docLen.
theorem utf8_cont_not_leader (b : Nat) (h : utf8IsCont b = true) :
    utf8SeqLen b = 0 := by
  unfold utf8IsCont at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  unfold utf8SeqLen
  have h1 : ¬(b <= 127) := by omega
  have h2 : ¬((194 <= b && b <= 223) = true) := by simp; omega
  have h3 : ¬((224 <= b && b <= 239) = true) := by simp; omega
  have h4 : ¬((240 <= b && b <= 244) = true) := by simp; omega
  simp [h1, h2, h3, h4]

theorem utf8BoundaryOk_le_docLen (pos docLen b : Nat) (h : utf8BoundaryOk pos docLen b = true) :
    pos <= docLen := by
  unfold utf8BoundaryOk at h
  split at h
  · cases h
  · omega

-- 3. Budget accounting invariant: outputStep never exceeds maxBytes if used <= maxBytes.
theorem budgetCheck_ok_implies_no_overflow (used delta maxBytes : Nat)
    (h : budgetCheck used delta maxBytes = 0) :
    used + delta <= u64Max ∧ used + delta <= maxBytes := by
  unfold budgetCheck addFits at h
  split at h
  · cases h
  · next hfit =>
    split at h
    · cases h
    · next hle =>
      have hfit' : used <= u64Max ∧ delta <= u64Max - used := by
        cases h1 : (decide (used <= u64Max) && decide (delta <= u64Max - used))
        · simp [h1] at hfit
        · simp only [Bool.and_eq_true, decide_eq_true_eq] at h1; exact h1
      omega

theorem outputStep_preserves_bound (used delta maxBytes : Nat)
    (hUsed : used <= maxBytes) :
    outputStep used delta maxBytes <= maxBytes := by
  unfold outputStep
  split
  · next h =>
    have h0 : budgetCheck used delta maxBytes = 0 := by simpa using h
    exact (budgetCheck_ok_implies_no_overflow used delta maxBytes h0).2
  · exact hUsed

-- 4. Scheduler budget invariants: crawlRecordStart never exceeds maxPages,
--    and crawlCanSchedule enforces every declared quota.
theorem crawlRecordStart_bounded (started maxPages : Nat) (h : started <= maxPages) :
    crawlRecordStart started maxPages <= maxPages := by
  unfold crawlRecordStart
  split <;> omega

theorem crawlCanSchedule_enforces_quotas
    (p mp d md c mc b mb : Nat)
    (h : crawlCanSchedule p mp d md c mc b mb = true) :
    p < mp ∧ d <= md ∧ c < mc ∧ b <= mb := by
  unfold crawlCanSchedule at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  omega

-- 5. Fail-closed receipt status: verified (2) is unreachable unless policyAllowed,
--    inputOk, !outputTruncated, spansOk, and hashesVerified all hold.
theorem receipt_verified_requires_all_checks
    (policyAllowed inputOk outputTruncated spansOk hashesVerified : Bool)
    (h : classifyReceiptStatus policyAllowed inputOk outputTruncated spansOk hashesVerified = 2) :
    policyAllowed = true ∧ inputOk = true ∧ outputTruncated = false ∧
    spansOk = true ∧ hashesVerified = true := by
  unfold classifyReceiptStatus at h
  cases policyAllowed <;> cases inputOk <;> cases outputTruncated <;>
    cases spansOk <;> cases hashesVerified <;> simp at h ⊢

-- 6. Policy refusal always yields status 0 (refused), never partial or verified.
theorem receipt_refused_on_policy_deny
    (inputOk outputTruncated spansOk hashesVerified : Bool) :
    classifyReceiptStatus false inputOk outputTruncated spansOk hashesVerified = 0 := by
  rfl

-- Confirm zero custom axioms on every theorem:
#print axioms spanValid_bounds
#print axioms spanLen_bounded
#print axioms spansDisjointOrdered_sound
#print axioms utf8_cont_not_leader
#print axioms utf8BoundaryOk_le_docLen
#print axioms budgetCheck_ok_implies_no_overflow
#print axioms outputStep_preserves_bound
#print axioms crawlRecordStart_bounded
#print axioms crawlCanSchedule_enforces_quotas
#print axioms receipt_verified_requires_all_checks
#print axioms receipt_refused_on_policy_deny

end FireCrust
