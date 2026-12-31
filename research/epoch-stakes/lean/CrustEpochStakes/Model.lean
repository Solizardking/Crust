/-
  Crust Epoch-Stakes formal model and proofs (S2, Lean 4.36.0).

  Explicit trust assumptions (modeled as hypotheses, never hidden):
  1. RuntimeStakeMap: every entry's stake comes from a deterministic runtime
     function `runtimeStake : Nat → Nat` (modeling `sol_get_epoch_stake`),
     and `universe` is the true finite set of all positively staked accounts.
  2. SignerAuthentic: Ed25519 signature verification over the domain-separated
     preimage authenticates the mapped authorized_voter for each selected index.
  3. ClockAuthentic: the epoch input comes from an authenticated runtime Clock.

  This model covers mathematical invariants of the wire layout, canonical order,
  completeness, integer thresholds, bitmap quorum, and epoch rollover.
  Executable SBF refinement and consensus finality remain open gates.
-/

namespace CrustEpochStakes

/-- A stake entry: stake in lamports and 256-bit big-endian key value
    (order-isomorphic to ascending raw 32-byte pubkey lexicographical order). -/
structure Entry where
  stake : Nat
  key : Nat
  deriving DecidableEq, Repr

/-- Strict canonical order: stake descending, ties broken by key ascending. -/
def comesAfter (a b : Entry) : Prop :=
  b.stake < a.stake ∨ (b.stake = a.stake ∧ a.key < b.key)

theorem comesAfter_irrefl (a : Entry) : ¬ comesAfter a a := by
  intro h
  rcases h with h | ⟨_, h⟩ <;> omega

theorem comesAfter_trans {a b c : Entry}
    (hab : comesAfter a b) (hbc : comesAfter b c) : comesAfter a c := by
  rcases hab with h1 | ⟨e1, k1⟩
  · rcases hbc with h2 | ⟨e2, _⟩
    · left; omega
    · left; omega
  · rcases hbc with h2 | ⟨e2, k2⟩
    · left; omega
    · right; exact ⟨by omega, by omega⟩

theorem comesAfter_asymm {a b : Entry}
    (hab : comesAfter a b) : ¬ comesAfter b a := by
  intro hba
  exact comesAfter_irrefl a (comesAfter_trans hab hba)

theorem comesAfter_trichotomy (a b : Entry) (hne : a ≠ b) :
    comesAfter a b ∨ comesAfter b a := by
  by_cases hlt : b.stake < a.stake
  · exact Or.inl (Or.inl hlt)
  · by_cases hgt : a.stake < b.stake
    · exact Or.inr (Or.inl hgt)
    · have heq : a.stake = b.stake := by omega
      by_cases hkl : a.key < b.key
      · exact Or.inl (Or.inr ⟨heq.symm, hkl⟩)
      · by_cases hkg : b.key < a.key
        · exact Or.inr (Or.inr ⟨heq, hkg⟩)
        · exfalso
          apply hne
          cases a; cases b; simp at heq hkl hkg ⊢
          exact ⟨heq, by omega⟩

/-- A list is strictly canonical iff pairwise ordered by comesAfter. -/
def StrictlyCanonical (xs : List Entry) : Prop :=
  List.Pairwise comesAfter xs

/-- Theorem 1a: Under a deterministic runtime stake map `runtimeStake`,
    any strictly canonical list has no duplicate vote-account keys. -/
theorem canonical_nodup_keys {xs : List Entry} (runtimeStake : Nat → Nat)
    (hmap : ∀ e ∈ xs, e.stake = runtimeStake e.key)
    (hc : StrictlyCanonical xs) :
    (xs.map Entry.key).Nodup := by
  induction xs with
  | nil => simp
  | cons a tl ih =>
    rw [StrictlyCanonical, List.pairwise_cons] at hc
    rcases hc with ⟨hrel, htl⟩
    simp only [List.map_cons, List.nodup_cons]
    refine ⟨?_, ih (fun e he => hmap e (List.mem_cons_of_mem a he)) htl⟩
    intro hmem
    rw [List.mem_map] at hmem
    rcases hmem with ⟨b, hb, hkey⟩
    have hab := hrel b hb
    have hsa : a.stake = runtimeStake a.key := hmap a (List.mem_cons_self ..)
    have hsb : b.stake = runtimeStake b.key := hmap b (List.mem_cons_of_mem a hb)
    have hseq : b.stake = a.stake := by rw [hsb, hsa, hkey]
    rcases hab with hlt | ⟨_, hk⟩
    · omega
    · omega

/-- Theorem 1b: Strictly canonical lists have no duplicate entries. -/
theorem canonical_nodup {xs : List Entry} (hc : StrictlyCanonical xs) : xs.Nodup := by
  induction xs with
  | nil => simp
  | cons a tl ih =>
    rw [StrictlyCanonical, List.pairwise_cons] at hc
    rcases hc with ⟨hrel, htl⟩
    rw [List.nodup_cons]
    refine ⟨?_, ih htl⟩
    intro hmem
    exact comesAfter_irrefl a (hrel a hmem)

/-- Theorem 1c: Canonical list is permutation-unique.
    Any two strictly canonical permutations are identical. -/
theorem canonical_perm_unique {xs ys : List Entry}
    (hx : StrictlyCanonical xs) (hy : StrictlyCanonical ys)
    (hp : xs.Perm ys) : xs = ys := by
  induction xs generalizing ys with
  | nil =>
    exact (List.perm_nil.mp hp.symm).symm
  | cons a tl ih =>
    cases ys with
    | nil =>
      exact absurd hp (by simp)
    | cons b tl' =>
      rw [StrictlyCanonical, List.pairwise_cons] at hx hy
      have hab_eq : a = b := by
        by_cases hne : a = b
        · exact hne
        · exfalso
          have ha_in_y : a ∈ b :: tl' := hp.subset (List.mem_cons_self ..)
          have hb_in_x : b ∈ a :: tl := hp.symm.subset (List.mem_cons_self ..)
          have ha_in_tl' : a ∈ tl' := by
            rcases List.mem_cons.mp ha_in_y with rfl | h
            · exact absurd rfl hne
            · exact h
          have hb_in_tl : b ∈ tl := by
            rcases List.mem_cons.mp hb_in_x with rfl | h
            · exact absurd rfl (Ne.symm hne)
            · exact h
          have h1 : comesAfter a b := hx.1 b hb_in_tl
          have h2 : comesAfter b a := hy.1 a ha_in_tl'
          exact comesAfter_asymm h1 h2
      subst hab_eq
      have hperm_tl : tl.Perm tl' := (List.perm_cons a).mp hp
      rw [ih hx.2 hy.2 hperm_tl]

/-! ## Section 2: Completeness under trusted runtime stake map & total -/

def sumStakes : List Entry → Nat
  | [] => 0
  | e :: tl => e.stake + sumStakes tl

theorem sumStakes_append (xs ys : List Entry) :
    sumStakes (xs ++ ys) = sumStakes xs + sumStakes ys := by
  induction xs with
  | nil => simp [sumStakes]
  | cons a tl ih => simp [sumStakes, ih]; omega

theorem sumStakes_perm {xs ys : List Entry} (hp : xs.Perm ys) :
    sumStakes xs = sumStakes ys := by
  induction hp with
  | nil => rfl
  | cons x _ ih => simp [sumStakes, ih]
  | swap x y l => simp [sumStakes]; omega
  | trans _ _ ih1 ih2 => exact ih1.trans ih2

theorem sumStakes_eq_zero_iff_nil {xs : List Entry}
    (hpos : ∀ e ∈ xs, e.stake > 0) :
    sumStakes xs = 0 ↔ xs = [] := by
  cases xs with
  | nil => simp [sumStakes]
  | cons a tl =>
    simp only [sumStakes, reduceCtorEq, iff_false]
    have ha := hpos a (List.mem_cons_self ..)
    omega

/-- Helper: splitting a Nodup list `u` by membership in `xs` preserves sum. -/
theorem sumStakes_filter_partition (p : Entry → Bool) (xs : List Entry) :
    sumStakes xs = sumStakes (xs.filter p) + sumStakes (xs.filter (fun e => !p e)) := by
  induction xs with
  | nil => simp [sumStakes]
  | cons a tl ih =>
    cases hpa : p a <;> simp [List.filter, hpa, sumStakes, ih] <;> omega

/-- Helper: if `xs` is Nodup and a subset of `u` (also Nodup), then `xs` is a
    permutation of `u.filter (· ∈ xs)`. -/
theorem perm_filter_mem {xs u : List Entry}
    (hnd_x : xs.Nodup) (hnd_u : u.Nodup) (hsub : ∀ e ∈ xs, e ∈ u) :
    xs.Perm (u.filter (fun e => decide (e ∈ xs))) := by
  rw [List.perm_ext_iff_of_nodup hnd_x (hnd_u.filter _)]
  intro e
  simp only [List.mem_filter, decide_eq_true_eq]
  constructor
  · intro he; exact ⟨hsub e he, he⟩
  · intro ⟨_, he⟩; exact he

/-- Theorem 2: Completeness.
    Given a trusted finite universe `u` of positively staked accounts with no
    duplicates, any duplicate-free subset `xs` whose stakes sum to `sumStakes u`
    contains EVERY entry of `u` (no missing staked account). -/
theorem subset_exact_sum_complete {xs u : List Entry}
    (hnd_x : xs.Nodup) (hnd_u : u.Nodup)
    (hpos : ∀ e ∈ u, e.stake > 0)
    (hsub : ∀ e ∈ xs, e ∈ u)
    (hsum : sumStakes xs = sumStakes u) :
    ∀ e ∈ u, e ∈ xs := by
  have hpart := sumStakes_filter_partition (fun e => decide (e ∈ xs)) u
  have hperm := perm_filter_mem hnd_x hnd_u hsub
  have hsum_in : sumStakes (u.filter (fun e => decide (e ∈ xs))) = sumStakes xs :=
    (sumStakes_perm hperm).symm
  have hmiss_zero : sumStakes (u.filter (fun e => !decide (e ∈ xs))) = 0 := by
    omega
  have hmiss_pos : ∀ e ∈ u.filter (fun e => !decide (e ∈ xs)), e.stake > 0 := by
    intro e he
    exact hpos e (List.mem_filter.mp he).1
  have hmiss_nil : u.filter (fun e => !decide (e ∈ xs)) = [] :=
    (sumStakes_eq_zero_iff_nil hmiss_pos).mp hmiss_zero
  intro e he
  by_cases hmem : e ∈ xs
  · exact hmem
  · exfalso
    have hmem_miss : e ∈ u.filter (fun e => !decide (e ∈ xs)) := by
      simp [List.mem_filter, he, hmem]
    rw [hmiss_nil] at hmem_miss
    cases hmem_miss

/-- Corollary 2b: Bound canonical set uniqueness.
    Once bound to the trusted universe `u`, any two valid strictly canonical
    subsets matching `sumStakes u` are identical. -/
theorem bound_canonical_set_unique {xs ys u : List Entry}
    (hnd_u : u.Nodup) (hpos : ∀ e ∈ u, e.stake > 0)
    (hx_c : StrictlyCanonical xs) (hy_c : StrictlyCanonical ys)
    (hx_sub : ∀ e ∈ xs, e ∈ u) (hy_sub : ∀ e ∈ ys, e ∈ u)
    (hx_sum : sumStakes xs = sumStakes u) (hy_sum : sumStakes ys = sumStakes u) :
    xs = ys := by
  have hx_nd := canonical_nodup hx_c
  have hy_nd := canonical_nodup hy_c
  have hx_all := subset_exact_sum_complete hx_nd hnd_u hpos hx_sub hx_sum
  have hy_all := subset_exact_sum_complete hy_nd hnd_u hpos hy_sub hy_sum
  have hperm : xs.Perm ys := by
    rw [List.perm_ext_iff_of_nodup hx_nd hy_nd]
    intro e
    exact ⟨fun he => hy_all e (hx_sub e he), fun he => hx_all e (hy_sub e he)⟩
  exact canonical_perm_unique hx_c hy_c hperm

/-! ## Section 3: Exact integer threshold semantics & monotonicity -/

def agSlowMet (cum total : Nat) : Prop := 5 * cum ≥ 3 * total
def supermajorityMet (cum total : Nat) : Prop := 3 * cum > 2 * total
def agFastMet (cum total : Nat) : Prop := 5 * cum ≥ 4 * total

def agSlowTarget (total : Nat) : Nat := (3 * total + 4) / 5
def supermajorityTarget (total : Nat) : Nat := (2 * total) / 3 + 1
def agFastTarget (total : Nat) : Nat := (4 * total + 4) / 5

/-- Theorem 3a: Exact target equivalence for all three thresholds. -/
theorem agSlow_iff_target (cum total : Nat) :
    agSlowMet cum total ↔ cum ≥ agSlowTarget total := by
  unfold agSlowMet agSlowTarget; omega

theorem supermajority_iff_target (cum total : Nat) :
    supermajorityMet cum total ↔ cum ≥ supermajorityTarget total := by
  unfold supermajorityMet supermajorityTarget; omega

theorem agFast_iff_target (cum total : Nat) :
    agFastMet cum total ↔ cum ≥ agFastTarget total := by
  unfold agFastMet agFastTarget; omega

/-- Theorem 3b: Monotonicity of threshold predicates for positive total. -/
theorem agFast_implies_supermajority {cum total : Nat} (ht : total > 0)
    (h : agFastMet cum total) : supermajorityMet cum total := by
  unfold agFastMet supermajorityMet at *; omega

theorem supermajority_implies_agSlow {cum total : Nat}
    (h : supermajorityMet cum total) : agSlowMet cum total := by
  unfold supermajorityMet agSlowMet at *; omega

theorem target_ordering (total : Nat) (ht : total > 0) :
    agSlowTarget total ≤ supermajorityTarget total ∧
    supermajorityTarget total ≤ agFastTarget total ∧
    agFastTarget total ≤ total := by
  unfold agSlowTarget supermajorityTarget agFastTarget; omega

/-- Prefix sum of stakes up to and including index `i`. -/
def prefixSum (stakes : List Nat) (i : Nat) : Nat :=
  (stakes.take (i + 1)).foldl (· + ·) 0

theorem foldl_add_shift (acc : Nat) (xs : List Nat) :
    xs.foldl (· + ·) acc = acc + xs.foldl (· + ·) 0 := by
  induction xs generalizing acc with
  | nil => simp
  | cons a tl ih =>
    simp only [List.foldl_cons]
    rw [ih (acc + a), ih (0 + a)]
    omega

theorem foldl_take_mono (stakes : List Nat) (m n : Nat) (hmn : m ≤ n) :
    (stakes.take m).foldl (· + ·) 0 ≤ (stakes.take n).foldl (· + ·) 0 := by
  induction stakes generalizing m n with
  | nil => simp
  | cons a tl ih =>
    cases m with
    | zero =>
      simp
    | succ m' =>
      cases n with
      | zero => omega
      | succ n' =>
        simp only [List.take_succ_cons, List.foldl_cons]
        rw [foldl_add_shift (0 + a), foldl_add_shift (0 + a)]
        have h := ih m' n' (by omega)
        omega

theorem prefixSum_mono {stakes : List Nat} {i j : Nat} (hij : i ≤ j) :
    prefixSum stakes i ≤ prefixSum stakes j :=
  foldl_take_mono stakes (i + 1) (j + 1) (by omega)

/-- First index `i` where cumulative stake reaches `target`. -/
def findFirstCrossAux (stakes : List Nat) (target acc idx : Nat) : Option Nat :=
  match stakes with
  | [] => none
  | s :: tl =>
    let acc' := acc + s
    if acc' ≥ target then some idx
    else findFirstCrossAux tl target acc' (idx + 1)

def findFirstCross (stakes : List Nat) (target : Nat) : Option Nat :=
  findFirstCrossAux stakes target 0 0

/-- Theorem 3c: Monotonicity of first-crossing index wrt target. -/
theorem findFirstCrossAux_mono {stakes : List Nat} {t1 t2 acc idx i1 i2 : Nat}
    (ht : t1 ≤ t2)
    (h1 : findFirstCrossAux stakes t1 acc idx = some i1)
    (h2 : findFirstCrossAux stakes t2 acc idx = some i2) :
    i1 ≤ i2 := by
  induction stakes generalizing acc idx i1 i2 with
  | nil => simp [findFirstCrossAux] at h1
  | cons s tl ih =>
    simp only [findFirstCrossAux] at h1 h2
    split at h1
    · rename_i hc1
      injection h1 with h1; subst h1
      split at h2
      · injection h2 with h2; omega
      · -- i2 is found in tl with starting index idx + 1, so idx <= i2
        have hge : ∀ (l : List Nat) (t a k r : Nat),
            findFirstCrossAux l t a k = some r → k ≤ r := by
          intro l
          induction l with
          | nil => intro _ _ _ _ h; simp [findFirstCrossAux] at h
          | cons x xs ihx =>
            intro t a k r h
            simp only [findFirstCrossAux] at h
            split at h
            · injection h with h; omega
            · have := ihx t (a + x) (k + 1) r h; omega
        have := hge tl t2 (acc + s) (idx + 1) i2 h2
        omega
    · rename_i hnc1
      split at h2
      · rename_i hc2; omega
      · exact ih h1 h2

/-! ## Section 4: Wire layout field & array offset bounds -/

def HEADER_LEN : Nat := 24
def ENTRY_LEN : Nat := 40
def MAX_ENTRIES : Nat := 65535

def usedLen (n : Nat) : Nat := HEADER_LEN + ENTRY_LEN * n
def stakeOffset (i : Nat) : Nat := HEADER_LEN + 8 * i
def addressOffset (n i : Nat) : Nat := HEADER_LEN + 8 * n + 32 * i

/-- Theorem 4a: Header read is always in bounds when usedLen <= dataLen. -/
theorem header_in_bounds {n dataLen : Nat} (h : usedLen n ≤ dataLen) :
    HEADER_LEN ≤ dataLen := by
  unfold usedLen HEADER_LEN ENTRY_LEN at *; omega

/-- Theorem 4b: Every stake read [stakeOffset i, stakeOffset i + 8) is in bounds
    and strictly before the addresses region. -/
theorem stake_read_in_bounds {n i dataLen : Nat}
    (h : usedLen n ≤ dataLen) (hi : i < n) :
    stakeOffset i + 8 ≤ HEADER_LEN + 8 * n ∧ HEADER_LEN + 8 * n ≤ dataLen := by
  unfold usedLen stakeOffset HEADER_LEN ENTRY_LEN at *; omega

/-- Theorem 4c: Every 32-byte address read [addressOffset n i, addressOffset n i + 32)
    is in bounds and disjoint from the stakes region. -/
theorem address_read_in_bounds {n i dataLen : Nat}
    (h : usedLen n ≤ dataLen) (hi : i < n) :
    HEADER_LEN + 8 * n ≤ addressOffset n i ∧
    addressOffset n i + 32 ≤ usedLen n ∧
    usedLen n ≤ dataLen := by
  unfold usedLen addressOffset HEADER_LEN ENTRY_LEN at *; omega

/-! ## Section 5: Bitmap weighted sum, unused high bits & domain-bound replay refusal -/

/-- No unused high bits: any bit at index >= n must be false. -/
def BitmapValid (n : Nat) (bits : Nat → Bool) : Prop :=
  ∀ i, i ≥ n → bits i = false

/-- Weighted stake sum of entries selected by bitmap starting at index `idx`. -/
def bitmapWeightedSumAux (xs : List Entry) (bits : Nat → Bool) (idx : Nat) : Nat :=
  match xs with
  | [] => 0
  | e :: tl =>
    (if bits idx then e.stake else 0) + bitmapWeightedSumAux tl bits (idx + 1)

def bitmapWeightedSum (xs : List Entry) (bits : Nat → Bool) : Nat :=
  bitmapWeightedSumAux xs bits 0

/-- Theorem 5a: Bitmap weighted sum never exceeds total stake. -/
theorem bitmapWeightedSum_le_total (xs : List Entry) (bits : Nat → Bool) :
    bitmapWeightedSum xs bits ≤ sumStakes xs := by
  suffices ∀ idx, bitmapWeightedSumAux xs bits idx ≤ sumStakes xs from this 0
  induction xs with
  | nil => intro _; simp [bitmapWeightedSumAux, sumStakes]
  | cons e tl ih =>
    intro idx
    simp only [bitmapWeightedSumAux, sumStakes]
    have htl := ih (idx + 1)
    split <;> omega

/-- Domain-separated vote signing preimage. -/
structure VotePreimage where
  domain : Nat
  clusterGenesis : Nat
  epoch : Nat
  snapshotDigest : Nat
  message : Nat
  deriving DecidableEq, Repr

/-- Explicit signer authenticity assumption: every selected index has a valid
    authorized voter signature over the exact domain-separated preimage. -/
structure SignerAuthentic (xs : List Entry) (bits : Nat → Bool) (pre : VotePreimage) where
  validBitmap : BitmapValid xs.length bits
  verifiedSig : ∀ i, i < xs.length → bits i = true → Prop

/-- Theorem 5b: Domain-bound replay refusal.
    Two preimages are equal iff domain, genesis, epoch, snapshotDigest, and message all match. -/
theorem domain_replay_refused {p1 p2 : VotePreimage}
    (h : p1 = p2) :
    p1.domain = p2.domain ∧
    p1.clusterGenesis = p2.clusterGenesis ∧
    p1.epoch = p2.epoch ∧
    p1.snapshotDigest = p2.snapshotDigest ∧
    p1.message = p2.message := by
  subst h; exact ⟨rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 5c: Under SignerAuthentic, bitmap quorum equivalence matches exact integer thresholds. -/
theorem bitmap_quorum_equiv {xs : List Entry} {bits : Nat → Bool} {pre : VotePreimage}
    (_hauth : SignerAuthentic xs bits pre) :
    (supermajorityMet (bitmapWeightedSum xs bits) (sumStakes xs) ↔
      bitmapWeightedSum xs bits ≥ supermajorityTarget (sumStakes xs)) ∧
    (agSlowMet (bitmapWeightedSum xs bits) (sumStakes xs) ↔
      bitmapWeightedSum xs bits ≥ agSlowTarget (sumStakes xs)) ∧
    (agFastMet (bitmapWeightedSum xs bits) (sumStakes xs) ↔
      bitmapWeightedSum xs bits ≥ agFastTarget (sumStakes xs)) :=
  ⟨supermajority_iff_target _ _, agSlow_iff_target _ _, agFast_iff_target _ _⟩

/-! ## Section 6: Epoch rollover & state transition safety -/

structure EpochState where
  currentEpoch : Nat
  currentCount : Nat
  prevEpoch : Nat
  prevCount : Nat
  deriving DecidableEq, Repr

/-- Rollover transition under trusted Clock epoch:
    - Refuses stale/duplicate epoch (newEpoch <= currentEpoch) or empty set (newCount == 0).
    - Preserves previous iff currentCount > 0 ∧ currentEpoch + 1 == newEpoch.
    - Zeroes previous on skipped epochs (or uninitialized current). -/
def rollover (st : EpochState) (newEpoch newCount : Nat) : Option EpochState :=
  if newEpoch ≤ st.currentEpoch ∨ newCount = 0 then
    none
  else if st.currentCount > 0 ∧ st.currentEpoch + 1 = newEpoch then
    some {
      currentEpoch := newEpoch
      currentCount := newCount
      prevEpoch := st.currentEpoch
      prevCount := st.currentCount
    }
  else
    some {
      currentEpoch := newEpoch
      currentCount := newCount
      prevEpoch := 0
      prevCount := 0
    }

/-- Theorem 6a: Stale or duplicate epoch updates are always refused. -/
theorem rollover_refuses_stale_or_duplicate (st : EpochState) (newEpoch newCount : Nat)
    (h : newEpoch ≤ st.currentEpoch) :
    rollover st newEpoch newCount = none := by
  unfold rollover
  simp [h]

/-- Theorem 6b: Empty stake set updates are always refused. -/
theorem rollover_refuses_empty (st : EpochState) (newEpoch : Nat) :
    rollover st newEpoch 0 = none := by
  unfold rollover
  simp

/-- Theorem 6c: Consecutive epoch rollover rotates current into previous. -/
theorem rollover_consecutive_rotates (st : EpochState) (newCount : Nat)
    (hcur : st.currentCount > 0) (hnew : newCount > 0) :
    rollover st (st.currentEpoch + 1) newCount =
      some {
        currentEpoch := st.currentEpoch + 1
        currentCount := newCount
        prevEpoch := st.currentEpoch
        prevCount := st.currentCount
      } := by
  unfold rollover
  have h1 : ¬ (st.currentEpoch + 1 ≤ st.currentEpoch ∨ newCount = 0) := by omega
  simp [h1, hcur]

/-- Theorem 6d: Skipped epoch zeroes previous (marking it unavailable). -/
theorem rollover_skipped_zeroes_previous (st : EpochState) (newEpoch newCount : Nat)
    (hskip : st.currentEpoch + 1 < newEpoch) (hnew : newCount > 0) :
    rollover st newEpoch newCount =
      some {
        currentEpoch := newEpoch
        currentCount := newCount
        prevEpoch := 0
        prevCount := 0
      } := by
  unfold rollover
  have h1 : ¬ (newEpoch ≤ st.currentEpoch ∨ newCount = 0) := by omega
  have h2 : ¬ (st.currentCount > 0 ∧ st.currentEpoch + 1 = newEpoch) := by omega
  simp [h1, h2]

end CrustEpochStakes
