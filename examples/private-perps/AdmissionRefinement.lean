-- Tier 1 refinement proof for Solizardking/Crust issue #108.
--
-- A faithful Lean 4.36.0 translation of `admission.crust` (`admit`,
-- `post_reserved`, `post_nonce_used`, `post_collateral`, and their helpers),
-- with explicit checked-u64 semantics matching `compiler/interp.py`:
--
--   * checked `+`, `-`, `*`, `/` trap (here: return `none`) on overflow,
--     underflow, or division by zero;
--   * `ceildiv a b d` computes the exact product `a * b`, rounds the
--     quotient up, and traps only when the quotient exceeds `U64_MAX`
--     (or `d = 0`).  Note the argument `size * price` in `margin` is itself
--     a checked multiplication, evaluated before `ceildiv` is called;
--   * `&&` and `||` short-circuit, and chained comparisons such as
--     `0 < imr_bps <= 10000` stop at the first failing comparison, so a
--     guarded subtraction/division is only evaluated when its guard holds.
--
-- `none` means the Crust interpreter would raise `CrustTrap`.  The theorems
-- below prove, for the translation:
--
--   1. `admit` never traps on u64 inputs (`admit_no_trap`);
--   2. `admit` returns `0` exactly when `refusal` in `OrderAdmission.lean`
--      is `none`, and otherwise returns the same refusal code
--      (`admit_eq_step_code`, `admit_zero_iff_refusal_none`,
--      `admit_code_iff_refusal`);
--   3. `post_*`, fed the code `admit` actually returned, produce exactly
--      the state given by the model's `step` (`post_eq_step`), including
--      trap-freedom of `reserved + margin` on acceptance.
--
-- Honest scoping: `post_reserved` with an arbitrary `code = 0` and invalid
-- inputs CAN trap (see `post_reserved_zero_invalid_traps`); trap-freedom
-- for `post_*` is therefore stated for the code produced by `admit`/`step`,
-- which is how the adapter uses it.  Likewise `notional_fits _ 0` traps
-- standalone; inside `admit` it is only reached after `params_ok` has
-- established `price > 0`.
--
-- What this does not cover: the envelope/collateral evidence flags are
-- inputs, not authenticated; no cryptography, encrypted intake, shielded
-- balances, fills, funding, liquidation, settlement, compiled bytes, or
-- anything deployed.  The translation is by hand (Tier 2 mechanisation is
-- separate), and the Python adapter's map handling (Tier 3) is not proved
-- here.
--
-- Reproduce from the repository root with Lean 4.36.0 (commit 611c117):
--
--     lean --version
--     tmp=$(mktemp -d)
--     lean --root=examples/private-perps -o "$tmp/OrderAdmission.olean" \
--       examples/private-perps/OrderAdmission.lean
--     LEAN_PATH="$tmp" lean examples/private-perps/AdmissionRefinement.lean

import OrderAdmission

namespace Crust

/-- Checked u64 addition: `none` (trap) on overflow. -/
def checkedAdd (a b : Nat) : Option Nat :=
  if a + b ≤ U64_MAX then some (a + b) else none

/-- Checked u64 subtraction: `none` (trap) on underflow/overflow. -/
def checkedSub (a b : Nat) : Option Nat :=
  if b ≤ a ∧ a - b ≤ U64_MAX then some (a - b) else none

/-- Checked u64 multiplication: `none` (trap) on overflow. -/
def checkedMul (a b : Nat) : Option Nat :=
  if a * b ≤ U64_MAX then some (a * b) else none

/-- Checked u64 division: `none` (trap) on division by zero/overflow. -/
def checkedDiv (a b : Nat) : Option Nat :=
  if b ≠ 0 ∧ a / b ≤ U64_MAX then some (a / b) else none

/-- `ceildiv a b d` as in `compiler/interp.py`: exact product `a * b`,
quotient rounded up, trapping only when the quotient exceeds `U64_MAX`
(or `d = 0`). -/
def ceildiv (a b d : Nat) : Option Nat :=
  if d ≠ 0 ∧ a * b / d + (if (a * b) % d = 0 then 0 else 1) ≤ U64_MAX then
    some (a * b / d + (if (a * b) % d = 0 then 0 else 1))
  else
    none

/-- `params_ok` from `admission.crust`, including the chained comparison
`0 < imr_bps <= 10000`.  No arithmetic, so it cannot trap. -/
def paramsOk (size price imrBps : Nat) : Bool :=
  decide (0 < size) && decide (0 < price) &&
    (decide (0 < imrBps) && decide (imrBps ≤ 10000))

/-- `oracle_fresh` from `admission.crust`.  The `&&` short-circuits, so
`slot - price_slot` is only evaluated when `price_slot ≤ slot`. -/
def oracleFresh (slot priceSlot maxAge : Nat) : Option Bool :=
  if priceSlot ≤ slot then
    (checkedSub slot priceSlot).map (fun age => decide (age ≤ maxAge))
  else
    some false

/-- `notional_fits` from `admission.crust`: `size <= U64_MAX / price`.
Traps standalone when `price = 0`. -/
def notionalFits (size price : Nat) : Option Bool :=
  (checkedDiv U64_MAX price).map (fun q => decide (size ≤ q))

/-- `margin` from `admission.crust`: `ceildiv(size * price, imr_bps, 10000)`,
where `size * price` is a checked multiplication evaluated first. -/
def margin (size price imrBps : Nat) : Option Nat :=
  match checkedMul size price with
  | none => none
  | some notional => ceildiv notional imrBps 10000

/-- `admit` from `admission.crust`, same argument order and same check
order (refusal codes 1..12, then 0).  `none` means a trap. -/
def admit (size price imrBps collateral reserved : Nat)
    (envelopeOk : Bool) (bookMarket market authority scopeAuthority
    scopeMarket epoch expectedEpoch slot expires priceSlot maxAge : Nat)
    (collateralEvidence nonceUsed : Bool) : Option Nat :=
  if paramsOk size price imrBps = false then some 1
  else if collateral < reserved then some 2
  else if envelopeOk = false then some 3
  else if market ≠ bookMarket then some 4
  else if scopeAuthority ≠ authority ∨ scopeMarket ≠ market then some 5
  else if epoch ≠ expectedEpoch then some 6
  else if expires < slot then some 7
  else
    match oracleFresh slot priceSlot maxAge with
    | none => none
    | some false => some 8
    | some true =>
      if collateralEvidence = false then some 9
      else if nonceUsed = true then some 10
      else
        match notionalFits size price with
        | none => none
        | some false => some 11
        | some true =>
          match margin size price imrBps, checkedSub collateral reserved with
          | some m, some free => if free < m then some 12 else some 0
          | _, _ => none

/-- `post_reserved` from `admission.crust`. -/
def postReserved (code reserved size price imrBps : Nat) : Option Nat :=
  if code = 0 then
    match margin size price imrBps with
    | none => none
    | some m => checkedAdd reserved m
  else
    some reserved

/-- `post_nonce_used` from `admission.crust`.  No arithmetic, no trap. -/
def postNonceUsed (code : Nat) (nonceUsed : Bool) : Bool :=
  decide (code = 0) || nonceUsed

/-- `post_collateral` from `admission.crust`.  No arithmetic, no trap. -/
def postCollateral (_code collateral : Nat) : Nat :=
  collateral

-- ---------------------------------------------------------------------------
-- Checked-operation lemmas
-- ---------------------------------------------------------------------------

theorem checkedAdd_eq_some {a b : Nat} (h : a + b ≤ U64_MAX) :
    checkedAdd a b = some (a + b) := by
  simp [checkedAdd, h]

theorem checkedSub_eq_some {a b : Nat} (h : b ≤ a) (ha : a ≤ U64_MAX) :
    checkedSub a b = some (a - b) := by
  simp [checkedSub, h]
  omega

theorem checkedMul_eq_some {a b : Nat} (h : a * b ≤ U64_MAX) :
    checkedMul a b = some (a * b) := by
  simp [checkedMul, h]

theorem checkedDiv_eq_some {a b : Nat} (hb : b ≠ 0) (ha : a ≤ U64_MAX) :
    checkedDiv a b = some (a / b) := by
  have hq : a / b ≤ U64_MAX := Nat.le_trans (Nat.div_le_self a b) ha
  simp [checkedDiv, hb, hq]

theorem paramsOk_eq_true {size price imrBps : Nat} :
    paramsOk size price imrBps = true ↔
      0 < size ∧ 0 < price ∧ 0 < imrBps ∧ imrBps ≤ 10000 := by
  simp [paramsOk, and_assoc]

theorem oracleFresh_eq_some {slot priceSlot maxAge : Nat}
    (hslot : slot ≤ U64_MAX) :
    oracleFresh slot priceSlot maxAge =
      some (decide (priceSlot ≤ slot ∧ slot - priceSlot ≤ maxAge)) := by
  unfold oracleFresh
  by_cases h : priceSlot ≤ slot
  · simp [h, checkedSub_eq_some h hslot]
  · simp [h]

theorem notionalFits_eq_some {size price : Nat} (hprice : 0 < price) :
    notionalFits size price = some (decide (size ≤ U64_MAX / price)) := by
  unfold notionalFits
  rw [checkedDiv_eq_some (Nat.pos_iff_ne_zero.mp hprice) (Nat.le_refl _)]
  rfl

/-- The overflow guard is exact: `size ≤ U64_MAX / price` iff the notional
fits in u64, for `price > 0`. -/
theorem fits_iff {size price : Nat} (hprice : 0 < price) :
    size ≤ U64_MAX / price ↔ size * price ≤ U64_MAX :=
  Nat.le_div_iff_mul_le hprice

/-- Under the notional guard and `imr_bps ≤ 10000`, the Crust `margin`
never traps and equals the model's margin formula.  The `ceildiv`
quotient is at most the notional, hence at most `U64_MAX`. -/
theorem margin_eq_some {size price imrBps : Nat}
    (hnotional : size * price ≤ U64_MAX) (himr : imrBps ≤ 10000) :
    margin size price imrBps =
      some ((size * price * imrBps + 9999) / 10000) := by
  have hceil : (size * price) * imrBps / 10000 +
        (if (size * price) * imrBps % 10000 = 0 then 0 else 1) =
      (size * price * imrBps + 9999) / 10000 := by
    by_cases h : (size * price) * imrBps % 10000 = 0 <;> simp [h] <;> omega
  have hbound : (size * price * imrBps + 9999) / 10000 ≤ size * price := by
    have h2 : size * price * imrBps ≤ size * price * 10000 :=
      Nat.mul_le_mul_left _ himr
    omega
  unfold margin ceildiv
  rw [checkedMul_eq_some hnotional]
  have hcond : ¬(10000 : Nat) = 0 ∧ (size * price) * imrBps / 10000 +
      (if (size * price) * imrBps % 10000 = 0 then 0 else 1) ≤ U64_MAX :=
    ⟨by decide, by rw [hceil]; exact Nat.le_trans hbound hnotional⟩
  dsimp only
  rw [ite_eq_left hcond, hceil]

/-- Characterization of the Crust `admit` translation: it never traps when
`slot` and `collateral` are u64 values (the only bounds the checked
subtractions need), and it returns the first failing check's code in
order, or `0`.  Check 11 is stated as the notional bound, which is
equivalent to the `size <= U64_MAX / price` guard by `fits_iff`. -/
theorem admit_eq {size price imrBps collateral reserved bookMarket market authority
    scopeAuthority scopeMarket epoch expectedEpoch slot expires priceSlot maxAge : Nat}
    {envelopeOk collateralEvidence nonceUsed : Bool}
    (hslot : slot ≤ U64_MAX) (hcoll : collateral ≤ U64_MAX) :
    admit size price imrBps collateral reserved envelopeOk bookMarket market authority
        scopeAuthority scopeMarket epoch expectedEpoch slot expires priceSlot maxAge
        collateralEvidence nonceUsed =
      if ¬(0 < size ∧ 0 < price ∧ 0 < imrBps ∧ imrBps ≤ 10000) then some 1
      else if ¬reserved ≤ collateral then some 2
      else if envelopeOk = false then some 3
      else if market ≠ bookMarket then some 4
      else if scopeAuthority ≠ authority ∨ scopeMarket ≠ market then some 5
      else if epoch ≠ expectedEpoch then some 6
      else if expires < slot then some 7
      else if ¬(priceSlot ≤ slot ∧ slot - priceSlot ≤ maxAge) then some 8
      else if collateralEvidence = false then some 9
      else if nonceUsed = true then some 10
      else if ¬size * price ≤ U64_MAX then some 11
      else if collateral - reserved < (size * price * imrBps + 9999) / 10000 then some 12
      else some 0 := by
  by_cases h1 : (0 < size ∧ 0 < price ∧ 0 < imrBps ∧ imrBps ≤ 10000)
  ·
    have hp : paramsOk size price imrBps = true := paramsOk_eq_true.mpr h1
    by_cases h2 : reserved ≤ collateral
    ·
      have hc2 : ¬collateral < reserved := by omega
      by_cases h3 : envelopeOk = false
      ·
        simp [admit, hp, hc2, h1, h2, h3]
      ·
        by_cases h4 : market ≠ bookMarket
        ·
          simp [admit, hp, hc2, h1, h2, h3, h4]
        ·
          by_cases h5 : (scopeAuthority ≠ authority ∨ scopeMarket ≠ market)
          ·
            simp [admit, hp, hc2, h1, h2, h3, h4, h5]
          ·
            by_cases h6 : epoch ≠ expectedEpoch
            ·
              simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6]
            ·
              by_cases h7 : expires < slot
              ·
                simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7]
              ·
                by_cases h8 : (priceSlot ≤ slot ∧ slot - priceSlot ≤ maxAge)
                ·
                  by_cases h9 : collateralEvidence = false
                  ·
                    simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, h9, oracleFresh_eq_some hslot]
                  ·
                    by_cases h10 : nonceUsed = true
                    ·
                      simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, oracleFresh_eq_some hslot]
                    ·
                      by_cases h11 : size * price ≤ U64_MAX
                      ·
                        have hf : decide (size ≤ U64_MAX / price) = true := by simp [(fits_iff h1.2.1).mpr h11]
                        by_cases h12 : collateral - reserved < (size * price * imrBps + 9999) / 10000
                        ·
                          simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, oracleFresh_eq_some hslot, notionalFits_eq_some h1.2.1, hf, margin_eq_some h11 h1.2.2.2, checkedSub_eq_some h2 hcoll]
                        ·
                          simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, oracleFresh_eq_some hslot, notionalFits_eq_some h1.2.1, hf, margin_eq_some h11 h1.2.2.2, checkedSub_eq_some h2 hcoll]
                      ·
                        have hf : decide (size ≤ U64_MAX / price) = false := by simp [show ¬size ≤ U64_MAX / price from fun h => h11 ((fits_iff h1.2.1).mp h)]
                        simp [admit, hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, oracleFresh_eq_some hslot, notionalFits_eq_some h1.2.1, hf]
                ·
                  have hd : decide (priceSlot ≤ slot ∧ slot - priceSlot ≤ maxAge) = false := by
                    simp only [decide_eq_false_iff_not]; exact h8
                  unfold admit
                  rw [oracleFresh_eq_some hslot, hd]
                  simp only [hp, hc2, h1, h2, h3, h4, h5, h6, h7, h8, Bool.true_eq_false,
                    ↓reduceIte]
                  simp
    ·
      have hc2 : collateral < reserved := by omega
      simp [admit, hp, hc2, h1, h2]
  ·
    have hp : paramsOk size price imrBps = false := by
      rw [Bool.eq_false_iff]; simp [paramsOk_eq_true, h1]
    simp [admit, hp, h1]

/-- Trap-freedom of `admit` over the whole u64 input domain: every
argument in `0..2^64-1`, the result is always a code `0..12`, never a
trap.  This covers `U64_MAX / price` (guarded by `params_ok`),
`size * price` (guarded by `notional_fits`), the `ceildiv` quotient
bound, `slot - price_slot` (guarded by the short-circuit), and
`collateral - reserved` (guarded by check 2). -/
theorem admit_no_trap {size price imrBps collateral reserved bookMarket market
    authority scopeAuthority scopeMarket epoch expectedEpoch slot expires
    priceSlot maxAge : Nat} {envelopeOk collateralEvidence nonceUsed : Bool}
    (_hsize : size ≤ U64_MAX) (_hprice : price ≤ U64_MAX)
    (_himr : imrBps ≤ U64_MAX) (hcoll : collateral ≤ U64_MAX)
    (_hres : reserved ≤ U64_MAX) (_hbook : bookMarket ≤ U64_MAX)
    (_hmkt : market ≤ U64_MAX) (_hauth : authority ≤ U64_MAX)
    (_hsa : scopeAuthority ≤ U64_MAX) (_hsm : scopeMarket ≤ U64_MAX)
    (_hepoch : epoch ≤ U64_MAX) (_hexp : expectedEpoch ≤ U64_MAX)
    (hslot : slot ≤ U64_MAX) (_hexpires : expires ≤ U64_MAX)
    (_hps : priceSlot ≤ U64_MAX) (_hage : maxAge ≤ U64_MAX) :
    ∃ code, code ≤ 12 ∧
      admit size price imrBps collateral reserved envelopeOk bookMarket market
        authority scopeAuthority scopeMarket epoch expectedEpoch slot expires
        priceSlot maxAge collateralEvidence nonceUsed = some code := by
  rw [admit_eq hslot hcoll]
  by_cases h1 : ¬(0 < size ∧ 0 < price ∧ 0 < imrBps ∧ imrBps ≤ 10000)
  · exact ⟨1, by omega, by simp [h1]⟩
  ·
    by_cases h2 : ¬reserved ≤ collateral
    · exact ⟨2, by omega, by simp [h1, h2]⟩
    ·
      by_cases h3 : envelopeOk = false
      · exact ⟨3, by omega, by simp [h1, h2, h3]⟩
      ·
        by_cases h4 : market ≠ bookMarket
        · exact ⟨4, by omega, by simp [h1, h2, h3, h4]⟩
        ·
          by_cases h5 : (scopeAuthority ≠ authority ∨ scopeMarket ≠ market)
          · exact ⟨5, by omega, by simp [h1, h2, h3, h4, h5]⟩
          ·
            by_cases h6 : epoch ≠ expectedEpoch
            · exact ⟨6, by omega, by simp [h1, h2, h3, h4, h5, h6]⟩
            ·
              by_cases h7 : expires < slot
              · exact ⟨7, by omega, by simp [h1, h2, h3, h4, h5, h6, h7]⟩
              ·
                by_cases h8 : ¬(priceSlot ≤ slot ∧ slot - priceSlot ≤ maxAge)
                · exact ⟨8, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, ↓reduceIte]; simp⟩
                ·
                  by_cases h9 : collateralEvidence = false
                  · exact ⟨9, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, ↓reduceIte]; simp⟩
                  ·
                    by_cases h10 : nonceUsed = true
                    · exact ⟨10, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, ↓reduceIte]; simp⟩
                    ·
                      by_cases h11 : ¬size * price ≤ U64_MAX
                      · exact ⟨11, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, ↓reduceIte]; simp⟩
                      ·
                        by_cases h12 : collateral - reserved < (size * price * imrBps + 9999) / 10000
                        · exact ⟨12, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, ↓reduceIte]; simp⟩
                        ·
                          exact ⟨0, by omega, by simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, ↓reduceIte]; simp⟩

/-- Characterization of the model's `refusal` as the same first-failing
check chain, for comparison with `admit_eq`. -/
theorem refusal_eq (c : Cfg) (s : State) (i : Intent) :
    refusal c s i =
      if ¬(0 < i.size ∧ 0 < i.price ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000) then some 1
      else if ¬s.reserved i.authority ≤ s.collateral i.authority then some 2
      else if i.envelopeOk = false then some 3
      else if i.market ≠ c.market then some 4
      else if i.scopeAuthority ≠ i.authority ∨ i.scopeMarket ≠ i.market then some 5
      else if i.epoch ≠ c.epoch then some 6
      else if i.expires < i.slot then some 7
      else if ¬(i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge) then some 8
      else if i.collateralEvidence = false then some 9
      else if s.used i.authority i.market i.nonce = true then some 10
      else if ¬i.size * i.price ≤ U64_MAX then some 11
      else if s.collateral i.authority - s.reserved i.authority <
          (i.size * i.price * c.imrBps + 9999) / 10000 then some 12
      else none := by
  by_cases h1 : (0 < i.size ∧ 0 < i.price ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000)
  ·
    have hd1 : decide (i.size ≠ 0 ∧ i.price ≠ 0 ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000) = true := by
      simp only [decide_eq_true_eq]; exact ⟨by omega, by omega, h1.2.2.1, h1.2.2.2⟩
    by_cases h2 : s.reserved i.authority ≤ s.collateral i.authority
    ·
      have hd2 : decide (s.reserved i.authority ≤ s.collateral i.authority) = true := by simp [h2]
      by_cases h3 : i.envelopeOk = false
      ·
        have hd3 : i.envelopeOk = false := h3
        simp only [refusal, checks, firstFail, hd1, hd2, hd3, ↓reduceIte]
        simp only [h1, h2]
        simp_all
      ·
        have hd3 : i.envelopeOk = true := by cases hb : i.envelopeOk <;> simp_all
        by_cases h4 : i.market ≠ c.market
        ·
          have hd4 : decide (i.market = c.market) = false := by simp [h4]
          simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, ↓reduceIte]
          simp only [h1, h2]
          simp_all
        ·
          have hd4 : decide (i.market = c.market) = true := by simp only [decide_eq_true_eq]; omega
          by_cases h5 : (i.scopeAuthority ≠ i.authority ∨ i.scopeMarket ≠ i.market)
          ·
            have hd5 : decide (i.scopeAuthority = i.authority ∧ i.scopeMarket = i.market) = false := by
              simp only [decide_eq_false_iff_not]
              intro h
              rcases h5 with h5 | h5
              · exact h5 h.1
              · exact h5 h.2
            simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, ↓reduceIte]
            simp only [h1, h2, h4, h5, ↓reduceIte]
            simp_all
          ·
            have hd5 : decide (i.scopeAuthority = i.authority ∧ i.scopeMarket = i.market) = true := by
              simp only [decide_eq_true_eq]; constructor <;> omega
            by_cases h6 : i.epoch ≠ c.epoch
            ·
              have hd6 : decide (i.epoch = c.epoch) = false := by simp [h6]
              simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, ↓reduceIte]
              simp only [h1, h2, h4, h5, ↓reduceIte]
              simp_all
            ·
              have hd6 : decide (i.epoch = c.epoch) = true := by simp only [decide_eq_true_eq]; omega
              by_cases h7 : i.expires < i.slot
              ·
                have hd7 : decide (i.slot ≤ i.expires) = false := by simp only [decide_eq_false_iff_not]; omega
                simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, ↓reduceIte]
                simp only [h1, h2, h4, h5, h6, h7, ↓reduceIte]
                simp_all
              ·
                have hd7 : decide (i.slot ≤ i.expires) = true := by simp only [decide_eq_true_eq]; omega
                by_cases h8 : (i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge)
                ·
                  have hd8 : decide (i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge) = true := by simp [h8]
                  by_cases h9 : i.collateralEvidence = false
                  ·
                    have hd9 : i.collateralEvidence = false := h9
                    simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, hd9, ↓reduceIte]
                    simp only [h1, h2, h4, h5, h6, h7, h8, ↓reduceIte]
                    simp_all
                  ·
                    have hd9 : i.collateralEvidence = true := by cases hb : i.collateralEvidence <;> simp_all
                    by_cases h10 : s.used i.authority i.market i.nonce = true
                    ·
                      have hd10 : (!s.used i.authority i.market i.nonce) = false := by simp [h10]
                      simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, hd9, hd10, ↓reduceIte]
                      simp only [h1, h2, h4, h5, h6, h7, h8, h10, ↓reduceIte]
                      simp_all
                    ·
                      have hd10 : (!s.used i.authority i.market i.nonce) = true := by cases hb : s.used i.authority i.market i.nonce <;> simp_all
                      by_cases h11 : i.size * i.price ≤ U64_MAX
                      ·
                        have hd11 : decide (notional i ≤ U64_MAX) = true := by simp [notional, h11]
                        by_cases h12 : s.collateral i.authority - s.reserved i.authority < (i.size * i.price * c.imrBps + 9999) / 10000
                        ·
                          have hd12 : decide (_root_.margin c i ≤ s.collateral i.authority - s.reserved i.authority) = false := by
                            rw [decide_eq_false_iff_not]; simp only [_root_.margin, notional]; exact Nat.not_le_of_gt h12
                          simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, hd9, hd10, hd11, hd12, ↓reduceIte]
                          simp only [h1, h2, h4, h5, h6, h7, h8, h10, h11, h12, ↓reduceIte]
                          simp_all
                        ·
                          have hd12 : decide (_root_.margin c i ≤ s.collateral i.authority - s.reserved i.authority) = true := by
                            rw [decide_eq_true_eq]; simp only [_root_.margin, notional]; exact Nat.le_of_not_gt h12
                          simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, hd9, hd10, hd11, hd12, ↓reduceIte]
                          simp only [h1, h2, h4, h5, h6, h7, h8, h10, h11, h12, ↓reduceIte]
                          simp_all
                      ·
                        have hd11 : decide (notional i ≤ U64_MAX) = false := by simp [notional, h11]
                        simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, hd9, hd10, hd11, ↓reduceIte]
                        simp only [h1, h2, h4, h5, h6, h7, h8, h10, h11, ↓reduceIte]
                        simp_all
                ·
                  have hd8 : decide (i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge) = false := by
                    simp only [decide_eq_false_iff_not]; exact h8
                  simp only [refusal, checks, firstFail, hd1, hd2, hd3, hd4, hd5, hd6, hd7, hd8, ↓reduceIte]
                  simp only [h1, h2, h4, h5, h6, h7, h8, ↓reduceIte]
                  simp_all
    ·
      have hd2 : decide (s.reserved i.authority ≤ s.collateral i.authority) = false := by simp [h2]
      simp only [refusal, checks, firstFail, hd1, hd2, ↓reduceIte]
      simp only [h1, h2]
      simp_all
  ·
    have hd1 : decide (i.size ≠ 0 ∧ i.price ≠ 0 ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000) = false := by
      simp only [decide_eq_false_iff_not]; intro h; exact h1 ⟨by omega, by omega, h.2.2.1, h.2.2.2⟩
    simp only [refusal, checks, firstFail, hd1]
    simp only [h1]
    simp_all

/-- The Crust `admit`, fed the flat arguments corresponding to a model
configuration/state/intent, returns exactly the model's `step` code.
Only `slot` and `collateral` need u64 bounds (for the checked
subtractions); equality-only fields need none. -/
theorem admit_eq_step_code (c : Cfg) (s : State) (i : Intent)
    (hslot : i.slot ≤ U64_MAX)
    (hcoll : s.collateral i.authority ≤ U64_MAX) :
    admit i.size i.price c.imrBps (s.collateral i.authority)
        (s.reserved i.authority) i.envelopeOk c.market i.market i.authority
        i.scopeAuthority i.scopeMarket i.epoch c.epoch i.slot i.expires
        i.priceSlot c.maxAge i.collateralEvidence
        (s.used i.authority i.market i.nonce) =
      some (step c s i).2 := by
  rw [admit_eq hslot hcoll]
  unfold step
  rw [refusal_eq c s i]
  by_cases h1 : ¬(0 < i.size ∧ 0 < i.price ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000)
  · simp [h1]
  · by_cases h2 : ¬s.reserved i.authority ≤ s.collateral i.authority
    · simp [h1, h2]
    · by_cases h3 : i.envelopeOk = false
      · simp [h1, h2, h3]
      · by_cases h4 : i.market ≠ c.market
        · simp [h1, h2, h3, h4]
        · by_cases h5 : (i.scopeAuthority ≠ i.authority ∨ i.scopeMarket ≠ i.market)
          · simp [h1, h2, h3, h4, h5]
          · by_cases h6 : i.epoch ≠ c.epoch
            · simp [h1, h2, h3, h4, h5, h6]
            · by_cases h7 : i.expires < i.slot
              · simp [h1, h2, h3, h4, h5, h6, h7]
              · by_cases h8 : ¬(i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge)
                · simp only [h1, h2, h3, h4, h5, h6, h7, h8, ↓reduceIte]
                  simp
                · by_cases h9 : i.collateralEvidence = false
                  · simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, ↓reduceIte]
                    simp
                  · by_cases h10 : s.used i.authority i.market i.nonce = true
                    · simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, ↓reduceIte]
                      simp
                    · by_cases h11 : ¬i.size * i.price ≤ U64_MAX
                      · simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, ↓reduceIte]
                        simp
                      · by_cases h12 : s.collateral i.authority - s.reserved i.authority <
                            (i.size * i.price * c.imrBps + 9999) / 10000
                        · simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, ↓reduceIte]
                          simp
                        · simp only [h1, h2, h3, h4, h5, h6, h7, h8, h9, h10, h11, h12, ↓reduceIte]
                          simp

/-- `admit` returns `0` exactly when the model's `refusal` is `none`. -/
theorem admit_zero_iff_refusal_none (c : Cfg) (s : State) (i : Intent)
    (hslot : i.slot ≤ U64_MAX)
    (hcoll : s.collateral i.authority ≤ U64_MAX) :
    admit i.size i.price c.imrBps (s.collateral i.authority)
        (s.reserved i.authority) i.envelopeOk c.market i.market i.authority
        i.scopeAuthority i.scopeMarket i.epoch c.epoch i.slot i.expires
        i.priceSlot c.maxAge i.collateralEvidence
        (s.used i.authority i.market i.nonce) = some 0 ↔
      refusal c s i = none := by
  rw [admit_eq_step_code c s i hslot hcoll]
  unfold step
  cases hr : refusal c s i with
  | none => simp
  | some code =>
    have hpos : 0 < code := refusal_code_pos c s i code hr
    simp
    omega

/-- `admit` returns a nonzero code `k` exactly when the model's
`refusal` is `some k`: same refusal codes, not just accept/reject. -/
theorem admit_code_iff_refusal (c : Cfg) (s : State) (i : Intent)
    (hslot : i.slot ≤ U64_MAX)
    (hcoll : s.collateral i.authority ≤ U64_MAX)
    {k : Nat} (hk : k ≠ 0) :
    admit i.size i.price c.imrBps (s.collateral i.authority)
        (s.reserved i.authority) i.envelopeOk c.market i.market i.authority
        i.scopeAuthority i.scopeMarket i.epoch c.epoch i.slot i.expires
        i.priceSlot c.maxAge i.collateralEvidence
        (s.used i.authority i.market i.nonce) = some k ↔
      refusal c s i = some k := by
  rw [admit_eq_step_code c s i hslot hcoll]
  unfold step
  cases hr : refusal c s i with
  | none =>
    simp only [Option.some.injEq, reduceCtorEq, iff_false]
    omega
  | some code => simp

/-- The `post_*` functions, fed the code the transition actually
returned, produce exactly the state given by the model's `step`: same
reserved amount and collateral for the authority, and the nonce marked
used if and only if the request was accepted.  In particular
`post_reserved` does not trap here: on acceptance the margin fits and
`reserved + margin ≤ collateral ≤ U64_MAX`; on refusal it returns the
unchanged reservation. -/
theorem post_eq_step (c : Cfg) (s : State) (i : Intent)
    (hcoll : s.collateral i.authority ≤ U64_MAX) :
    postReserved (step c s i).2 (s.reserved i.authority) i.size i.price
        c.imrBps =
      some ((step c s i).1.reserved i.authority) ∧
    postNonceUsed (step c s i).2 (s.used i.authority i.market i.nonce) =
      (step c s i).1.used i.authority i.market i.nonce ∧
    postCollateral (step c s i).2 (s.collateral i.authority) =
      (step c s i).1.collateral i.authority := by
  cases hr : refusal c s i with
  | some code =>
    have hcode : code ≠ 0 := by
      have hpos := refusal_code_pos c s i code hr
      omega
    refine ⟨?_, ?_, ?_⟩ <;>
      simp [step, hr, postReserved, postNonceUsed, postCollateral, hcode]
  | none =>
    have hc := accepted_conditions c s i hr
    have hall := firstFail_none _ hr
    have h1 := hall (decide (i.size ≠ 0 ∧ i.price ≠ 0 ∧ 0 < c.imrBps ∧
      c.imrBps ≤ 10000), 1) (by simp [checks])
    simp only [decide_eq_true_eq] at h1
    have hmarg : margin i.size i.price c.imrBps =
        some ((i.size * i.price * c.imrBps + 9999) / 10000) :=
      margin_eq_some (by simpa [notional] using hc.2.2.1) h1.2.2.2
    have hmargin_le := hc.2.2.2
    simp only [_root_.margin, notional] at hmargin_le
    have hadd : checkedAdd (s.reserved i.authority)
        ((i.size * i.price * c.imrBps + 9999) / 10000) =
        some (s.reserved i.authority +
          (i.size * i.price * c.imrBps + 9999) / 10000) :=
      checkedAdd_eq_some (by omega)
    refine ⟨?_, ?_, ?_⟩
    · simp [step, hr, postReserved, hmarg, hadd, _root_.admit, _root_.margin,
        notional]
    · simp [step, hr, postNonceUsed, _root_.admit]
    · simp [step, hr, postCollateral, _root_.admit]

/-- Honest scoping: `post_reserved` with an arbitrary `code = 0` CAN
trap — here `reserved + margin` overflows u64.  Trap-freedom for
`post_*` therefore only holds for the code `admit` actually returned,
as in `post_eq_step`. -/
theorem postReserved_zero_invalid_traps :
    postReserved 0 U64_MAX 1 1 10000 = none := by
  decide

/-- Honest scoping: `notional_fits` traps standalone at `price = 0`
(division by zero).  Inside `admit` it is only reached after
`params_ok` has established `price > 0`. -/
theorem notionalFits_zero_price_traps :
    notionalFits 1 0 = none := by
  decide

#print axioms checkedAdd_eq_some
#print axioms checkedSub_eq_some
#print axioms checkedMul_eq_some
#print axioms checkedDiv_eq_some
#print axioms paramsOk_eq_true
#print axioms oracleFresh_eq_some
#print axioms notionalFits_eq_some
#print axioms fits_iff
#print axioms margin_eq_some
#print axioms admit_eq
#print axioms admit_no_trap
#print axioms refusal_eq
#print axioms admit_eq_step_code
#print axioms admit_zero_iff_refusal_none
#print axioms admit_code_iff_refusal
#print axioms post_eq_step
#print axioms postReserved_zero_invalid_traps
#print axioms notionalFits_zero_price_traps

end Crust
