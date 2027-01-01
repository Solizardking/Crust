/-!
The arithmetic of fees, funding and liquidation in whole numbers, as the book of this milestone does it. This is about the arithmetic only. It says nothing
about the bytes of the program; that those follow the same arithmetic is what the comparison tests.
-/
namespace Crust.Economics

/-- Rounded up, for a positive divisor. -/
def up (n d : Int) : Int := -((-n) / d)

/-- A fee that is rounded up is never less than the exact one, and less than one more. -/
theorem up_bounds (n d : Int) (h : 0 < d) : n ≤ d * up n d ∧ d * up n d < n + d := by
  have a := Int.mul_ediv_add_emod (-n) d
  have b := Int.emod_nonneg (-n) (Int.ne_of_gt h)
  have c := Int.emod_lt_of_pos (-n) h
  have e : d * up n d = -(d * ((-n) / d)) := by simp [up, Int.mul_neg]
  omega

/-- What a trader with this much money really pays. -/
def taken (fee money : Int) : Int := min fee money

/-- A trade moves each side's fee to the market's purse. Nothing appears, nothing is lost, and nobody's money goes below zero. -/
theorem trade_fee_moves (feeA feeB a b purse : Int) :
    (a - taken feeA a) + (b - taken feeB b) + (purse + taken feeA a + taken feeB b) = a + b + purse ∧
    0 ≤ a - taken feeA a ∧ 0 ≤ b - taken feeB b := by
  unfold taken; omega

/-- One step of funding: both sides are rounded down. Together they never gain, and lose less than one. -/
theorem funding_step (x d : Int) (h : 0 < d) : x / d + (-x) / d ≤ 0 ∧ -1 ≤ x / d + (-x) / d := by
  have a := Int.mul_ediv_add_emod x d
  have b := Int.emod_nonneg x (Int.ne_of_gt h)
  have c := Int.emod_lt_of_pos x h
  have a' := Int.mul_ediv_add_emod (-x) d
  have b' := Int.emod_nonneg (-x) (Int.ne_of_gt h)
  have c' := Int.emod_lt_of_pos (-x) h
  have e : d * (x / d + (-x) / d) = d * (x / d) + d * ((-x) / d) := Int.mul_add ..
  constructor
  · apply Int.le_of_lt_add_one
    apply Int.lt_of_mul_lt_mul_left (a := d) _ (Int.le_of_lt h)
    have : d * (0 + 1) = d := by simp
    omega
  · have : -2 < x / d + (-x) / d := by
      apply Int.lt_of_mul_lt_mul_left (a := d) _ (Int.le_of_lt h)
      omega
    omega

/-- What one settlement pays for ``size`` units whose index moved by ``moved``. -/
def paid (size moved whole : Int) : Int := size * moved / whole

/-- The part of the movement that waits for the next settlement. -/
def waiting (size moved whole : Int) : Int := moved - up (paid size moved whole * whole) size

/-- Settling pays no more than is due, and what waits is worth less than one and is never negative. So it does not matter how often an account is settled
by more than what waits. -/
theorem waiting_bounds (size moved whole : Int) (hs : 0 < size) (hw : 0 < whole) :
    0 ≤ waiting size moved whole ∧ size * waiting size moved whole < whole := by
  have a := Int.mul_ediv_add_emod (size * moved) whole
  have b := Int.emod_nonneg (size * moved) (Int.ne_of_gt hw)
  have c := Int.emod_lt_of_pos (size * moved) hw
  have u := up_bounds (paid size moved whole * whole) size hs
  have k : paid size moved whole * whole = whole * (size * moved / whole) := Int.mul_comm ..
  have s : size * waiting size moved whole = size * moved - size * up (paid size moved whole * whole) size := Int.mul_sub ..
  constructor
  · have : -1 < waiting size moved whole := by
      apply Int.lt_of_mul_lt_mul_left (a := size) _ (Int.le_of_lt hs)
      omega
    omega
  · omega

/-- After a liquidation closed ``q`` for the fee ``f``, money and purse together are what they were, and both sides are open by the same amount. -/
theorem liquidation_moves (money purse f long short q : Int) (hf : 0 ≤ f) (same : long = short) (hm : 0 ≤ money) :
    (money - taken f money) + (purse + taken f money) = money + purse ∧ 0 ≤ money - taken f money ∧ money - taken f money ≤ money ∧ long - q = short - q := by
  unfold taken; omega

/-- Each account on the other side keeps its share, rounded down. -/
def shares (open_ paper : Int) : List Int → Int
  | [] => 0
  | mine :: rest => mine * open_ / paper + shares open_ paper rest

def total : List Int → Int
  | [] => 0
  | mine :: rest => mine + total rest

theorem shares_le (open_ paper : Int) (hp : 0 < paper) (all : List Int) : paper * shares open_ paper all ≤ total all * open_ := by
  induction all with
  | nil => simp [shares, total]
  | cons mine rest ih =>
    have := Int.mul_ediv_self_le (x := mine * open_) (Int.ne_of_gt hp)
    simp only [shares, total, Int.mul_add, Int.add_mul]
    omega

/-- The shares together are never more than what is still open. -/
theorem shares_fit (open_ paper : Int) (hp : 0 < paper) (all : List Int) (h : total all = paper) : shares open_ paper all ≤ open_ := by
  have := shares_le open_ paper hp all
  rw [h] at this
  exact Int.le_of_mul_le_mul_left this hp

end Crust.Economics

#print axioms Crust.Economics.up_bounds
#print axioms Crust.Economics.trade_fee_moves
#print axioms Crust.Economics.funding_step
#print axioms Crust.Economics.waiting_bounds
#print axioms Crust.Economics.liquidation_moves
#print axioms Crust.Economics.shares_fit
