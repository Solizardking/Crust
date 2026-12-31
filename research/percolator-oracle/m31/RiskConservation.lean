/- M31 scoped stateful risk-engine & conservation invariants.
   Pinned Lean version: 4.36.0.
   Scope disclaimer:
   - Proves accounting conservation, zero-sum matched position updates,
     stale-price risk-increase refusal, and signer-authorization preservation
     over a bounded two-party market state model.
   - Does NOT claim protocol-wide soundness or compiled sBPF ELF equivalence
     beyond the separately checked LiteSVM lifecycle replay.
-/
namespace Crust.M31

structure MarketState where
  vault : Nat
  longCollat : Nat
  shortCollat : Nat
  feePool : Nat
  longPos : Int
  shortPos : Int
  priceAge : Nat
  authority : Nat

def MAX_FRESH_AGE : Nat := 30

def Conserved (s : MarketState) : Prop :=
  s.vault = s.longCollat + s.shortCollat + s.feePool

def ZeroSumPositions (s : MarketState) : Prop :=
  s.longPos + s.shortPos = 0

def depositLong (s : MarketState) (caller : Nat) (owner : Nat) (amt : Nat) : MarketState :=
  if caller = owner then
    { s with vault := s.vault + amt, longCollat := s.longCollat + amt }
  else s

def withdrawLong (s : MarketState) (caller : Nat) (owner : Nat) (amt : Nat) : MarketState :=
  if caller = owner ∧ amt ≤ s.longCollat ∧ amt ≤ s.vault then
    { s with vault := s.vault - amt, longCollat := s.longCollat - amt }
  else s

def matchedTrade (s : MarketState) (delta : Int) (feeLong feeShort : Nat) : MarketState :=
  if s.priceAge ≤ MAX_FRESH_AGE ∧ feeLong ≤ s.longCollat ∧ feeShort ≤ s.shortCollat then
    { s with
      longCollat := s.longCollat - feeLong,
      shortCollat := s.shortCollat - feeShort,
      feePool := s.feePool + feeLong + feeShort,
      longPos := s.longPos + delta,
      shortPos := s.shortPos - delta }
  else s

theorem deposit_conserves_value (s : MarketState) (caller owner amt : Nat)
    (hc : Conserved s) :
    Conserved (depositLong s caller owner amt) := by
  unfold Conserved at hc ⊢
  unfold depositLong
  by_cases h : caller = owner <;> simp [h] <;> omega

theorem withdraw_conserves_value (s : MarketState) (caller owner amt : Nat)
    (hc : Conserved s) :
    Conserved (withdrawLong s caller owner amt) := by
  unfold Conserved at hc ⊢
  unfold withdrawLong
  by_cases h : caller = owner ∧ amt ≤ s.longCollat ∧ amt ≤ s.vault <;> simp [h] <;> omega

theorem matched_trade_conserves_value (s : MarketState) (delta : Int) (fL fS : Nat)
    (hc : Conserved s) :
    Conserved (matchedTrade s delta fL fS) := by
  unfold Conserved at hc ⊢
  unfold matchedTrade
  by_cases h : s.priceAge ≤ MAX_FRESH_AGE ∧ fL ≤ s.longCollat ∧ fS ≤ s.shortCollat <;> simp [h] <;> omega

theorem matched_trade_zero_sum_positions (s : MarketState) (delta : Int) (fL fS : Nat)
    (hz : ZeroSumPositions s) :
    ZeroSumPositions (matchedTrade s delta fL fS) := by
  unfold ZeroSumPositions at hz ⊢
  unfold matchedTrade
  by_cases h : s.priceAge ≤ MAX_FRESH_AGE ∧ fL ≤ s.longCollat ∧ fS ≤ s.shortCollat <;> simp [h] <;> omega

theorem stale_price_blocks_risk_increase (s : MarketState) (delta : Int) (fL fS : Nat)
    (hstale : s.priceAge > MAX_FRESH_AGE) :
    matchedTrade s delta fL fS = s := by
  unfold matchedTrade
  have hnot : ¬ (s.priceAge ≤ MAX_FRESH_AGE ∧ fL ≤ s.longCollat ∧ fS ≤ s.shortCollat) := by omega
  simp [hnot]

theorem unauthorized_deposit_preserves_state (s : MarketState) (caller owner amt : Nat)
    (hne : caller ≠ owner) :
    depositLong s caller owner amt = s := by
  unfold depositLong
  simp [hne]

theorem unauthorized_withdraw_preserves_state (s : MarketState) (caller owner amt : Nat)
    (hne : caller ≠ owner) :
    withdrawLong s caller owner amt = s := by
  unfold withdrawLong
  have hnot : ¬ (caller = owner ∧ amt ≤ s.longCollat ∧ amt ≤ s.vault) := by intro h; exact hne h.1
  simp [hnot]

end Crust.M31
