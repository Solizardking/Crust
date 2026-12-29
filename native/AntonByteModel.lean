import AntonTrade

/- Exact fixed-layout sBPF instruction model. The supplied frame consists
   of already decoded accessible u64 words. Solana's loader, memory parser,
   complete ISA, compiler and authorization are outside the theorem. -/
namespace Crust.AntonByteModel

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

inductive Insn where
  | load64 (dst off : Nat)
  | movImm (dst value : Nat)
  | jneImm (dst imm skip : Nat)
  | jeqImm (dst imm skip : Nat)
  | jneReg (dst src skip : Nat)
  | jltReg (dst src skip : Nat)
  | subReg (dst src : Nat)
  | exit
  deriving DecidableEq, Repr

-- Independently reviewed canonical instruction table, original argument order.
def instructionAt : Nat → Option Insn
  | 0 => some (.movImm 0 1)
  | 1 => some (.load64 2 0)
  | 2 => some (.jneImm 2 0 29)
  | 3 => some (.load64 2 8)
  | 4 => some (.jneImm 2 80 27)
  | 5 => some (.load64 3 24)
  | 6 => some (.jeqImm 3 0 25)
  | 7 => some (.load64 2 32)
  | 8 => some (.load64 4 40)
  | 9 => some (.jneReg 2 4 22)
  | 10 => some (.load64 2 16)
  | 11 => some (.jltReg 2 3 20)
  | 12 => some (.subReg 2 3)
  | 13 => some (.load64 4 64)
  | 14 => some (.jneReg 2 4 17)
  | 15 => some (.load64 2 72)
  | 16 => some (.jltReg 2 3 15)
  | 17 => some (.subReg 2 3)
  | 18 => some (.load64 4 48)
  | 19 => some (.jneReg 2 4 12)
  | 20 => some (.movImm 3 1)
  | 21 => some (.load64 2 80)
  | 22 => some (.jeqImm 2 0 9)
  | 23 => some (.subReg 2 3)
  | 24 => some (.load64 4 56)
  | 25 => some (.jneReg 2 4 6)
  | 26 => some (.load64 2 88)
  | 27 => some (.jeqImm 2 0 4)
  | 28 => some (.subReg 2 3)
  | 29 => some (.load64 4 32)
  | 30 => some (.jneReg 2 4 1)
  | 31 => some (.movImm 0 0)
  | 32 => some .exit
  | _ => none

def leBytes : Nat → Nat → List Nat
  | 0, _ => []
  | n + 1, v => (v % 256) :: leBytes n (v / 256)

def row (op dst src off imm : Nat) : List Nat :=
  [op, dst + 16 * src] ++ leBytes 2 off ++ leBytes 4 imm

def encodeInsn : Insn → List Nat
  | .load64 dst off => row 0x79 dst 1 off 0
  | .movImm dst value => row 0xb7 dst 0 0 value
  | .jneImm dst imm skip => row 0x55 dst 0 skip imm
  | .jeqImm dst imm skip => row 0x15 dst 0 skip imm
  | .jneReg dst src skip => row 0x5d dst src skip 0
  | .jltReg dst src skip => row 0xad dst src skip 0
  | .subReg dst src => row 0x1f dst src 0 0
  | .exit => row 0x95 0 0 0 0

def elfHeader : List Nat :=
  [127, 69, 76, 70, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0] ++
  leBytes 2 3 ++ leBytes 2 247 ++ leBytes 4 1 ++
  leBytes 8 (2^32) ++ leBytes 8 64 ++ leBytes 8 0 ++
  leBytes 4 3 ++ leBytes 2 64 ++ leBytes 2 56 ++ leBytes 2 1 ++
  leBytes 2 0 ++ leBytes 2 0 ++ leBytes 2 0

def segmentHeader : List Nat :=
  leBytes 4 1 ++ leBytes 4 1 ++ leBytes 8 120 ++
  leBytes 8 (2^32) ++ leBytes 8 (2^32) ++
  leBytes 8 264 ++ leBytes 8 264 ++ leBytes 8 8

def canonicalElf : List Nat :=
  elfHeader ++ segmentHeader ++
  (List.range 33).flatMap fun pc =>
    match instructionAt pc with
    | some i => encodeInsn i
    | none => []

abbrev Mem := Nat → Nat
abbrev Regs := Nat → Nat

def setReg (regs : Regs) (dst value : Nat) : Regs :=
  fun r => if r = dst then value else regs r

def subWord (x y : Nat) : Nat :=
  if y ≤ x then x - y else (2^64 + x - y) % (2^64)

def run (mem : Mem) : Nat → Nat → Regs → Option Nat
  | 0, _, _ => none
  | fuel+1, pc, regs =>
    match instructionAt pc with
    | none => none
    | some (.load64 dst off) => run mem fuel (pc+1) (setReg regs dst (mem off))
    | some (.movImm dst value) => run mem fuel (pc+1) (setReg regs dst value)
    | some (.jneImm dst imm skip) =>
      run mem fuel (if regs dst = imm then pc+1 else pc+1+skip) regs
    | some (.jeqImm dst imm skip) =>
      run mem fuel (if regs dst = imm then pc+1+skip else pc+1) regs
    | some (.jneReg dst src skip) =>
      run mem fuel (if regs dst = regs src then pc+1 else pc+1+skip) regs
    | some (.jltReg dst src skip) =>
      run mem fuel (if regs dst < regs src then pc+1+skip else pc+1) regs
    | some (.subReg dst src) =>
      run mem fuel (pc+1) (setReg regs dst (subWord (regs dst) (regs src)))
    | some .exit => some (regs 0)

def execute (mem : Mem) := run mem 33 0 (fun _ => 0)

def runImage (bytes : List Nat) (mem : Mem) : Option Nat :=
  if bytes = canonicalElf then execute mem else none

-- One branch per rejection condition, followed by the only success path.
-- A valid frame's ten data offsets are tied to the abstract AntonTrade model.
theorem execute_accepts_iff (mem : Mem)
    (b a n e v c b' v' c' n' : Nat)
    (h0 : mem 0 = 0) (h8 : mem 8 = 80)
    (hb : mem 16 = b) (ha : mem 24 = a) (hn : mem 32 = n)
    (he : mem 40 = e) (hv : mem 48 = v) (hc : mem 56 = c)
    (hb' : mem 64 = b') (hv' : mem 72 = v') (hc' : mem 80 = c')
    (hn' : mem 88 = n') :
    execute mem = some 0 ↔ Crust.AntonTrade.accepts b a n e v c b' v' c' n' := by
  by_cases az : a = 0
  · simp [execute, run, instructionAt, setReg, Crust.AntonTrade.accepts, *]
  by_cases ne : n ≠ e
  · simp [execute, run, instructionAt, setReg, Crust.AntonTrade.accepts, *]
  have nen : n = e := by omega
  by_cases ba : b < a
  · have ab : ¬ a ≤ b := by omega
    simp [execute, run, instructionAt, setReg, Crust.AntonTrade.accepts, *]
  have ab : a ≤ b := by omega
  by_cases bd : b - a ≠ b'
  · simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have bde : b - a = b' := by omega
  by_cases va : v' < a
  · have av : ¬ a ≤ v' := by omega
    simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have av : a ≤ v' := by omega
  by_cases vd : v' - a ≠ v
  · simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have vde : v' - a = v := by omega
  by_cases cz : c' = 0
  · simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have cge : 1 ≤ c' := by omega
  by_cases cd : c' - 1 ≠ c
  · simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have cde : c' - 1 = c := by omega
  by_cases nz : n' = 0
  · simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have nge : 1 ≤ n' := by omega
  by_cases nd : n' - 1 ≠ n
  · have nde' : n' - 1 ≠ e := by omega
    simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]
  have nde : n' - 1 = n := by omega
  have nde' : n' - 1 = e := by omega
  simp [execute, run, instructionAt, setReg, subWord, Crust.AntonTrade.accepts, *]

theorem wrong_account_count (mem : Mem) (h : mem 0 ≠ 0) :
    execute mem = some 1 := by
  simp [execute, run, instructionAt, setReg, h]

theorem wrong_payload_length (mem : Mem) (h0 : mem 0 = 0) (h : mem 8 ≠ 80) :
    execute mem = some 1 := by
  simp [execute, run, instructionAt, setReg, h0, h]

#print axioms execute_accepts_iff
#print axioms wrong_account_count
#print axioms wrong_payload_length

end Crust.AntonByteModel
