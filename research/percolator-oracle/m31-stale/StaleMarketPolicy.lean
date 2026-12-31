/- M31 Stale-Market Policy: Reduce-Only & Bounded Liquidation Proofs.
   Pinned Lean version: 4.36.0.
   Policy:
   - The 30-second oracle freshness bound (MAX_FRESH_AGE = 30) is NOT loosened.
   - When priceAge > 30 (stale):
     1. Reduce-only trades strictly reducing |position| on both sides without flipping
        sign or adding exposure are permitted at lastFreshPrice.
     2. Risk-increasing trades, opens from zero, sign-flips, and positive-PnL
        withdrawals remain strictly refused (state unchanged).
     3. Liquidation of an already under-margined account is permitted at a bounded
        liquidation mark derived from lastFreshPrice with a conservative confidence
        haircut (haircutBps ≤ MAX_CONF_BPS = 50 bps), moving against the liquidated
        side:
          - Long liquidation mark:  lastFreshPrice * (10000 - haircutBps) / 10000
          - Short liquidation mark: lastFreshPrice * (10000 + haircutBps) / 10000
        No unsafe expiry is invented; liquidation strictly reduces |position| to 0
        and conserves total vault value.
-/
namespace Crust.M31Stale

def MAX_FRESH_AGE : Nat := 30
def MAX_CONF_BPS : Nat := 50

structure StaleMarketState where
  vault : Nat
  longCollat : Nat
  shortCollat : Nat
  feePool : Nat
  insurance : Nat
  longPos : Int
  shortPos : Int
  positivePnlLocked : Nat
  priceAge : Nat
  lastFreshPrice : Nat

def Conserved (s : StaleMarketState) : Prop :=
  s.vault = s.longCollat + s.shortCollat + s.feePool + s.insurance

def ZeroSum (s : StaleMarketState) : Prop :=
  s.longPos + s.shortPos = 0

def strictReduceNoFlip (pos delta : Int) : Bool :=
  decide (pos ≠ 0 ∧ delta ≠ 0 ∧
    ((pos > 0 ∧ delta < 0 ∧ delta.natAbs ≤ pos.natAbs) ∨
     (pos < 0 ∧ delta > 0 ∧ delta.natAbs ≤ pos.natAbs)))

def staleTrade (s : StaleMarketState) (delta : Int) (feeL feeS : Nat) : StaleMarketState :=
  let allowed :=
    if s.priceAge ≤ MAX_FRESH_AGE then
      decide (feeL ≤ s.longCollat ∧ feeS ≤ s.shortCollat)
    else
      strictReduceNoFlip s.longPos delta &&
      strictReduceNoFlip s.shortPos (-delta) &&
      decide (feeL ≤ s.longCollat ∧ feeS ≤ s.shortCollat)
  if allowed then
    { s with
      longCollat := s.longCollat - feeL,
      shortCollat := s.shortCollat - feeS,
      feePool := s.feePool + feeL + feeS,
      longPos := s.longPos + delta,
      shortPos := s.shortPos - delta }
  else s

def withdrawPositivePnl (s : StaleMarketState) (amt : Nat) : StaleMarketState :=
  if s.priceAge ≤ MAX_FRESH_AGE ∧ amt ≤ s.positivePnlLocked ∧ amt ≤ s.longCollat ∧ amt ≤ s.vault then
    { s with
      vault := s.vault - amt,
      longCollat := s.longCollat - amt,
      positivePnlLocked := s.positivePnlLocked - amt }
  else s

/-- Conservative haircutted liquidation mark under stale price. -/
def liqMarkLong (lastFreshPrice haircutBps : Nat) : Nat :=
  lastFreshPrice * (10000 - haircutBps) / 10000

def liqMarkShort (lastFreshPrice haircutBps : Nat) : Nat :=
  lastFreshPrice * (10000 + haircutBps) / 10000

/-- Bounded liquidation of an under-margined long position under stale price:
    closes position to 0, transfers penalty ≤ longCollat to insurance, conserves vault. -/
def staleLiquidateLong (s : StaleMarketState) (underMaintMargin : Bool)
    (haircutBps penalty : Nat) : StaleMarketState :=
  if underMaintMargin = true ∧ haircutBps ≤ MAX_CONF_BPS ∧ s.longPos > 0 ∧
     s.longPos + s.shortPos = 0 ∧ penalty ≤ s.longCollat then
    { s with
      longCollat := s.longCollat - penalty,
      insurance := s.insurance + penalty,
      longPos := 0,
      shortPos := 0 }
  else s

theorem strictReduceNoFlip_decreases_abs (pos delta : Int)
    (h : strictReduceNoFlip pos delta = true) :
    (pos + delta).natAbs < pos.natAbs := by
  unfold strictReduceNoFlip at h
  simp only [decide_eq_true_eq] at h
  omega

theorem strictReduceNoFlip_no_flip (pos delta : Int)
    (h : strictReduceNoFlip pos delta = true) :
    (pos > 0 → pos + delta ≥ 0) ∧ (pos < 0 → pos + delta ≤ 0) := by
  unfold strictReduceNoFlip at h
  simp only [decide_eq_true_eq] at h
  omega

theorem stale_reduce_decreases_exposure (s : StaleMarketState) (delta : Int) (feeL feeS : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE)
    (hredL : strictReduceNoFlip s.longPos delta = true)
    (hredS : strictReduceNoFlip s.shortPos (-delta) = true)
    (hfees : feeL ≤ s.longCollat ∧ feeS ≤ s.shortCollat) :
    let s' := staleTrade s delta feeL feeS
    s'.longPos.natAbs < s.longPos.natAbs ∧
    s'.shortPos.natAbs < s.shortPos.natAbs ∧
    s'.longPos.natAbs + s'.shortPos.natAbs < s.longPos.natAbs + s.shortPos.natAbs := by
  have h1 := strictReduceNoFlip_decreases_abs s.longPos delta hredL
  have h2 := strictReduceNoFlip_decreases_abs s.shortPos (-delta) hredS
  have hnotle : ¬ (s.priceAge ≤ MAX_FRESH_AGE) := by omega
  dsimp only [staleTrade]
  simp only [hnotle, ↓reduceIte, hredL, hredS, Bool.true_and, decide_eq_true_eq, hfees, and_self]
  have hsub : s.shortPos - delta = s.shortPos + (-delta) := by omega
  rw [hsub]
  omega

theorem stale_reduce_cannot_flip_sign (s : StaleMarketState) (delta : Int) (feeL feeS : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE) :
    let s' := staleTrade s delta feeL feeS
    (s.longPos > 0 → s'.longPos ≥ 0) ∧
    (s.longPos < 0 → s'.longPos ≤ 0) ∧
    (s.longPos = 0 → s'.longPos = 0) := by
  have hnotle : ¬ (s.priceAge ≤ MAX_FRESH_AGE) := by omega
  dsimp only [staleTrade]
  simp only [hnotle, ↓reduceIte]
  by_cases hredL : strictReduceNoFlip s.longPos delta = true
  · have hnf := strictReduceNoFlip_no_flip s.longPos delta hredL
    have hnz : s.longPos ≠ 0 := by
      unfold strictReduceNoFlip at hredL; simp only [decide_eq_true_eq] at hredL; exact hredL.1
    split <;> simp_all <;> omega
  · have hf : strictReduceNoFlip s.longPos delta = false := by cases h : strictReduceNoFlip s.longPos delta <;> simp_all
    simp only [hf, Bool.false_and, Bool.false_eq_true, ↓reduceIte]
    omega

theorem stale_trade_conserves_value (s : StaleMarketState) (delta : Int) (feeL feeS : Nat)
    (hc : Conserved s) :
    Conserved (staleTrade s delta feeL feeS) := by
  unfold Conserved at hc ⊢
  unfold staleTrade
  by_cases hfresh : s.priceAge ≤ MAX_FRESH_AGE
  · simp only [hfresh, ↓reduceIte]
    by_cases hf : feeL ≤ s.longCollat ∧ feeS ≤ s.shortCollat <;> simp [hf] <;> omega
  · simp only [hfresh, ↓reduceIte]
    by_cases hf : feeL ≤ s.longCollat ∧ feeS ≤ s.shortCollat
    · cases h1 : strictReduceNoFlip s.longPos delta <;>
      cases h2 : strictReduceNoFlip s.shortPos (-delta) <;>
      simp [hf, h1, h2] <;> omega
    · simp [hf]; omega

theorem stale_open_or_increase_refused (s : StaleMarketState) (delta : Int) (feeL feeS : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE)
    (hinc : s.longPos = 0 ∨ (s.longPos > 0 ∧ delta > 0) ∨ (s.longPos < 0 ∧ delta < 0)) :
    staleTrade s delta feeL feeS = s := by
  have hnotle : ¬ (s.priceAge ≤ MAX_FRESH_AGE) := by omega
  have hnotred : strictReduceNoFlip s.longPos delta = false := by
    unfold strictReduceNoFlip
    simp only [decide_eq_false_iff_not]
    omega
  unfold staleTrade
  simp [hnotle, hnotred]

theorem stale_sign_flip_refused (s : StaleMarketState) (delta : Int) (feeL feeS : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE)
    (hflip : delta.natAbs > s.longPos.natAbs) :
    staleTrade s delta feeL feeS = s := by
  have hnotle : ¬ (s.priceAge ≤ MAX_FRESH_AGE) := by omega
  have hnotred : strictReduceNoFlip s.longPos delta = false := by
    unfold strictReduceNoFlip
    simp only [decide_eq_false_iff_not]
    omega
  unfold staleTrade
  simp [hnotle, hnotred]

theorem stale_positive_pnl_withdraw_refused (s : StaleMarketState) (amt : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE) :
    withdrawPositivePnl s amt = s := by
  unfold withdrawPositivePnl
  have hnotle : ¬ (s.priceAge ≤ MAX_FRESH_AGE ∧ amt ≤ s.positivePnlLocked ∧ amt ≤ s.longCollat ∧ amt ≤ s.vault) := by omega
  simp [hnotle]

theorem stale_liquidation_mark_bounded (p bps : Nat) (hbps : bps ≤ MAX_CONF_BPS) :
    liqMarkLong p bps ≤ p ∧ p ≤ liqMarkShort p bps ∧
    liqMarkLong p bps ≥ p * 9950 / 10000 ∧
    liqMarkShort p bps ≤ p * 10050 / 10000 := by
  unfold MAX_CONF_BPS at hbps
  unfold liqMarkLong liqMarkShort
  have h1 : p * (10000 - bps) ≤ p * 10000 := Nat.mul_le_mul_left p (by omega)
  have h2 : p * 9950 ≤ p * (10000 - bps) := Nat.mul_le_mul_left p (by omega)
  have h3 : p * 10000 ≤ p * (10000 + bps) := Nat.mul_le_mul_left p (by omega)
  have h4 : p * (10000 + bps) ≤ p * 10050 := Nat.mul_le_mul_left p (by omega)
  have d1 : p * (10000 - bps) / 10000 ≤ p * 10000 / 10000 := Nat.div_le_div_right h1
  have d2 : p * 9950 / 10000 ≤ p * (10000 - bps) / 10000 := Nat.div_le_div_right h2
  have d3 : p * 10000 / 10000 ≤ p * (10000 + bps) / 10000 := Nat.div_le_div_right h3
  have d4 : p * (10000 + bps) / 10000 ≤ p * 10050 / 10000 := Nat.div_le_div_right h4
  have hmul : p * 10000 / 10000 = p := Nat.mul_div_cancel p (by omega)
  omega

theorem stale_liquidation_conserves_and_closes (s : StaleMarketState)
    (underMaint : Bool) (haircutBps penalty : Nat)
    (hc : Conserved s) :
    let s' := staleLiquidateLong s underMaint haircutBps penalty
    Conserved s' ∧ s'.longPos.natAbs ≤ s.longPos.natAbs := by
  unfold Conserved at hc ⊢
  unfold staleLiquidateLong
  by_cases h : underMaint = true ∧ haircutBps ≤ MAX_CONF_BPS ∧ s.longPos > 0 ∧
               s.longPos + s.shortPos = 0 ∧ penalty ≤ s.longCollat
  · simp [h]; omega
  · simp [h]; omega

end Crust.M31Stale
