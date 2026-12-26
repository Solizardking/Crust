/-
  Supplementary, NOT part of the frozen 48-workload source: select_bits and update_mask rewritten
  without `~~~` (UInt64.complement, which the pinned lean-svm rejects) as xor with all ones.
  Written after the frozen source failed to compile; measured and reported separately.
-/
import SolanaBench
open LeanSVM

namespace SolanaBenchWorkaround

@[inline] def selectBits (x y z v : UInt64) : UInt64 := (x &&& z) ||| (y &&& (z ^^^ 0xFFFFFFFFFFFFFFFF))
def selectBitsEntry (input : Ptr) : SolanaM Unit := SolanaBench.run input selectBits

@[inline] def updateMask (x y z v : UInt64) : UInt64 := (v &&& (y ^^^ 0xFFFFFFFFFFFFFFFF)) ||| (x &&& y)
def updateMaskEntry (input : Ptr) : SolanaM Unit := SolanaBench.run input updateMask

theorem xor_ones (a : UInt64) : a ^^^ 0xFFFFFFFFFFFFFFFF = ~~~a := by
  apply UInt64.toBitVec_inj.mp
  simp only [UInt64.toBitVec_xor, UInt64.toBitVec_not, UInt64.toBitVec_ofNat]
  rw [show (BitVec.ofNat 64 0xFFFFFFFFFFFFFFFF) = BitVec.allOnes 64 by decide]
  exact BitVec.xor_allOnes

/-- The workaround formulas equal the frozen ones for every input. -/
theorem selectBits_same (x y z v : UInt64) : selectBits x y z v = SolanaBench.selectBits x y z v := by
  simp [selectBits, SolanaBench.selectBits, xor_ones]
theorem updateMask_same (x y z v : UInt64) : updateMask x y z v = SolanaBench.updateMask x y z v := by
  simp [updateMask, SolanaBench.updateMask, xor_ones]

end SolanaBenchWorkaround
