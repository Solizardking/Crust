import LeanSVM.Types
import LeanSVM.Runtime
open LeanSVM
namespace SolanaBenchMatched
set_option linter.unusedVariables false
@[inline] def run (input : Ptr) (f : UInt64 → UInt64 → UInt64 → UInt64 → UInt64) : SolanaM Unit := do
  SolanaM.require ((← loadU64 input 0) == 1) 1
  SolanaM.require ((← loadU8 input 9) == 1) 1
  SolanaM.require ((← loadU8 input 10) == 1) 1
  SolanaM.require ((← loadU64 input 88) == 8) 1
  SolanaM.require ((← loadU64 input 10352) == 32) 1
  SolanaM.require ((← loadU64 input 48) == (← loadU64 input 10392)) 1
  SolanaM.require ((← loadU64 input 56) == (← loadU64 input 10400)) 1
  SolanaM.require ((← loadU64 input 64) == (← loadU64 input 10408)) 1
  SolanaM.require ((← loadU64 input 72) == (← loadU64 input 10416)) 1
  let x ← loadU64 input 10360
  let y ← loadU64 input 10368
  let z ← loadU64 input 10376
  let v ← loadU64 input 10384
  SolanaM.require (x != 0) 2
  SolanaM.require (x <= 10000) 2
  SolanaM.require (y != 0) 2
  SolanaM.require (y <= 10000) 2
  SolanaM.require (z != 0) 2
  SolanaM.require (z <= 10000) 2
  SolanaM.require (v <= 10000) 2
  storeU64 input 96 (f x y z v)

@[inline] def sum (x y z v : UInt64) : UInt64 := x+y
def sumEntry (input : Ptr) : SolanaM Unit := run input sum

@[inline] def multiply (x y z v : UInt64) : UInt64 := x*y
def multiplyEntry (input : Ptr) : SolanaM Unit := run input multiply

@[inline] def divide (x y z v : UInt64) : UInt64 := x/y
def divideEntry (input : Ptr) : SolanaM Unit := run input divide

@[inline] def remainder (x y z v : UInt64) : UInt64 := x%y
def remainderEntry (input : Ptr) : SolanaM Unit := run input remainder

@[inline] def distance (x y z v : UInt64) : UInt64 := if x>y then x-y else y-x
def distanceEntry (input : Ptr) : SolanaM Unit := run input distance

@[inline] def ceilDiv (x y z v : UInt64) : UInt64 := (x+y-1)/y
def ceilDivEntry (input : Ptr) : SolanaM Unit := run input ceilDiv

@[inline] def andMask (x y z v : UInt64) : UInt64 := x &&& y
def andMaskEntry (input : Ptr) : SolanaM Unit := run input andMask

@[inline] def orMask (x y z v : UInt64) : UInt64 := x ||| y
def orMaskEntry (input : Ptr) : SolanaM Unit := run input orMask

@[inline] def toggle (x y z v : UInt64) : UInt64 := x ^^^ y
def toggleEntry (input : Ptr) : SolanaM Unit := run input toggle

@[inline] def selectBits (x y z v : UInt64) : UInt64 := (x &&& z) ||| (y &&& (65535 ^^^ z))
def selectBitsEntry (input : Ptr) : SolanaM Unit := run input selectBits

@[inline] def updateMask (x y z v : UInt64) : UInt64 := v ^^^ ((v ^^^ x) &&& y)
def updateMaskEntry (input : Ptr) : SolanaM Unit := run input updateMask

@[inline] def low12 (x y z v : UInt64) : UInt64 := x &&& 4095
def low12Entry (input : Ptr) : SolanaM Unit := run input low12

@[inline] def minimum (x y z v : UInt64) : UInt64 := if x<y then x else y
def minimumEntry (input : Ptr) : SolanaM Unit := run input minimum

@[inline] def maximum (x y z v : UInt64) : UInt64 := if x>y then x else y
def maximumEntry (input : Ptr) : SolanaM Unit := run input maximum

@[inline] def capSum (x y z v : UInt64) : UInt64 := if x+y<z then x+y else z
def capSumEntry (input : Ptr) : SolanaM Unit := run input capSum

@[inline] def floorSub (x y z v : UInt64) : UInt64 := if v>x then v-x else 0
def floorSubEntry (input : Ptr) : SolanaM Unit := run input floorSub

@[inline] def aboveLimit (x y z v : UInt64) : UInt64 := if x+y>z then 1 else 0
def aboveLimitEntry (input : Ptr) : SolanaM Unit := run input aboveLimit

@[inline] def equal (x y z v : UInt64) : UInt64 := if x==y then 1 else 0
def equalEntry (input : Ptr) : SolanaM Unit := run input equal

@[inline] def ammOut (x y z v : UInt64) : UInt64 := x*y/(z+x)
def ammOutEntry (input : Ptr) : SolanaM Unit := run input ammOut

@[inline] def feeFloor (x y z v : UInt64) : UInt64 := x*y/10000
def feeFloorEntry (input : Ptr) : SolanaM Unit := run input feeFloor

@[inline] def feeCeil (x y z v : UInt64) : UInt64 := (x*y+9999)/10000
def feeCeilEntry (input : Ptr) : SolanaM Unit := run input feeCeil

@[inline] def afterFee (x y z v : UInt64) : UInt64 := x-x*y/10000
def afterFeeEntry (input : Ptr) : SolanaM Unit := run input afterFee

@[inline] def impactBps (x y z v : UInt64) : UInt64 := x*10000/(x+y)
def impactBpsEntry (input : Ptr) : SolanaM Unit := run input impactBps

@[inline] def grossUp (x y z v : UInt64) : UInt64 := (x*10000+y-1)/y
def grossUpEntry (input : Ptr) : SolanaM Unit := run input grossUp

@[inline] def shareFloor (x y z v : UInt64) : UInt64 := x*y/z
def shareFloorEntry (input : Ptr) : SolanaM Unit := run input shareFloor

@[inline] def shareCeil (x y z v : UInt64) : UInt64 := (x*y+z-1)/z
def shareCeilEntry (input : Ptr) : SolanaM Unit := run input shareCeil

@[inline] def vesting (x y z v : UInt64) : UInt64 := if y>=z then x else x*y/z
def vestingEntry (input : Ptr) : SolanaM Unit := run input vesting

@[inline] def residual (x y z v : UInt64) : UInt64 := x-(x/y)*y
def residualEntry (input : Ptr) : SolanaM Unit := run input residual

@[inline] def credit (x y z v : UInt64) : UInt64 := v+x
def creditEntry (input : Ptr) : SolanaM Unit := run input credit

@[inline] def interest (x y z v : UInt64) : UInt64 := v+v*y/10000
def interestEntry (input : Ptr) : SolanaM Unit := run input interest

@[inline] def mean3 (x y z v : UInt64) : UInt64 := (x+y+z)/3
def mean3Entry (input : Ptr) : SolanaM Unit := run input mean3

@[inline] def weightedMean (x y z v : UInt64) : UInt64 := (x*y+v*z)/(y+z)
def weightedMeanEntry (input : Ptr) : SolanaM Unit := run input weightedMean

@[inline] def norm2 (x y z v : UInt64) : UInt64 := x*x+y*y+z*z
def norm2Entry (input : Ptr) : SolanaM Unit := run input norm2

@[inline] def movingAverage (x y z v : UInt64) : UInt64 := (v*3+x)/4
def movingAverageEntry (input : Ptr) : SolanaM Unit := run input movingAverage

@[inline] def midpoint (x y z v : UInt64) : UInt64 := (x+y)/2
def midpointEntry (input : Ptr) : SolanaM Unit := run input midpoint

@[inline] def squaredDifference (x y z v : UInt64) : UInt64 := x*x+y*y-2*x*y
def squaredDifferenceEntry (input : Ptr) : SolanaM Unit := run input squaredDifference

@[inline] def utilization (x y z v : UInt64) : UInt64 := x*10000/(y+z)
def utilizationEntry (input : Ptr) : SolanaM Unit := run input utilization

@[inline] def healthy (x y z v : UInt64) : UInt64 := if x*y>=z*10000 then 1 else 0
def healthyEntry (input : Ptr) : SolanaM Unit := run input healthy

@[inline] def shortfall (x y z v : UInt64) : UInt64 := if x+y>v then x+y-v else 0
def shortfallEntry (input : Ptr) : SolanaM Unit := run input shortfall

@[inline] def haircut (x y z v : UInt64) : UInt64 := x*(10000-y)/10000
def haircutEntry (input : Ptr) : SolanaM Unit := run input haircut

@[inline] def coverageBps (x y z v : UInt64) : UInt64 := v*10000/x
def coverageBpsEntry (input : Ptr) : SolanaM Unit := run input coverageBps

@[inline] def escrow (x y z v : UInt64) : UInt64 := if v>=x then x else 0
def escrowEntry (input : Ptr) : SolanaM Unit := run input escrow

@[inline] def priorityFee (x y z v : UInt64) : UInt64 := (x*y+999999)/1000000
def priorityFeeEntry (input : Ptr) : SolanaM Unit := run input priorityFee

@[inline] def cuHeadroom (x y z v : UInt64) : UInt64 := if y>x then y-x else 0
def cuHeadroomEntry (input : Ptr) : SolanaM Unit := run input cuHeadroom

@[inline] def fitsBudget (x y z v : UInt64) : UInt64 := if x+y<=z then 1 else 0
def fitsBudgetEntry (input : Ptr) : SolanaM Unit := run input fitsBudget

@[inline] def epochIndex (x y z v : UInt64) : UInt64 := v/y
def epochIndexEntry (input : Ptr) : SolanaM Unit := run input epochIndex

@[inline] def slotInEpoch (x y z v : UInt64) : UInt64 := v%y
def slotInEpochEntry (input : Ptr) : SolanaM Unit := run input slotInEpoch

@[inline] def paddedBytes (x y z v : UInt64) : UInt64 := ((x+7)/8)*8
def paddedBytesEntry (input : Ptr) : SolanaM Unit := run input paddedBytes

end SolanaBenchMatched
