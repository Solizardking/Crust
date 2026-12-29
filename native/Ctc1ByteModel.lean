import CrustToken

/- CTC1 classical transfer: exact-ELF instruction model (roadmap C04, R1-R8).
   Memory is two abstract read functions over the aligned Solana input
   region, one for byte loads and one for 64-bit loads. The program performs
   every load before its first store, so reads see initial memory. The loader,
   input serialization, ELF acceptance and the rest of the ISA are trusted and
   listed in docs/ctc1-refinement-plan.md. -/
namespace Crust.Ctc1ByteModel

set_option maxRecDepth 16384
set_option maxHeartbeats 40000000
set_option linter.unusedSimpArgs false

inductive Insn where
  | load64 (dst off : Nat)
  | load8 (dst off : Nat)
  | movImm (dst value : Nat)
  | addImm (dst value : Nat)
  | addReg (dst src : Nat)
  | subReg (dst src : Nat)
  | jneImm (dst imm skip : Nat)
  | jeqImm (dst imm skip : Nat)
  | jneReg (dst src skip : Nat)
  | jltReg (dst src skip : Nat)
  | store64 (off src : Nat)  -- stxdw [r1 + off], src
  | exit
  deriving DecidableEq, Repr

-- Decoded from the pinned 880-byte image (R1 checks this table encodes to
-- exactly those bytes). What the instructions mean is checked separately,
-- against the specification, by execute_spec below.
def instructionAt : Nat → Option Insn
  | 0 => some (.movImm 0 1)
  | 1 => some (.load64 2 0)
  | 2 => some (.jneImm 2 2 91)
  | 3 => some (.load8 2 8)
  | 4 => some (.jneImm 2 255 89)
  | 5 => some (.load8 2 10)
  | 6 => some (.jneImm 2 1 87)
  | 7 => some (.load8 2 11)
  | 8 => some (.jneImm 2 0 85)
  | 9 => some (.load64 2 88)
  | 10 => some (.jneImm 2 96 83)
  | 11 => some (.load64 2 96)
  | 12 => some (.jneImm 2 826496067 81)
  | 13 => some (.load8 2 10440)
  | 14 => some (.jneImm 2 255 79)
  | 15 => some (.load8 2 10442)
  | 16 => some (.jneImm 2 1 77)
  | 17 => some (.load8 2 10443)
  | 18 => some (.jneImm 2 0 75)
  | 19 => some (.load64 2 10520)
  | 20 => some (.jneImm 2 96 73)
  | 21 => some (.load64 2 10528)
  | 22 => some (.jneImm 2 826496067 71)
  | 23 => some (.load8 2 9)
  | 24 => some (.jneImm 2 1 69)
  | 25 => some (.load64 2 20872)
  | 26 => some (.jneImm 2 24 67)
  | 27 => some (.load64 2 20904)
  | 28 => some (.load64 3 48)
  | 29 => some (.jneReg 2 3 64)
  | 30 => some (.load64 3 10480)
  | 31 => some (.jneReg 2 3 62)
  | 32 => some (.load64 2 16)
  | 33 => some (.load64 3 136)
  | 34 => some (.jneReg 2 3 59)
  | 35 => some (.load64 2 104)
  | 36 => some (.load64 3 10536)
  | 37 => some (.jneReg 2 3 56)
  | 38 => some (.load64 2 20912)
  | 39 => some (.load64 3 56)
  | 40 => some (.jneReg 2 3 53)
  | 41 => some (.load64 3 10488)
  | 42 => some (.jneReg 2 3 51)
  | 43 => some (.load64 2 24)
  | 44 => some (.load64 3 144)
  | 45 => some (.jneReg 2 3 48)
  | 46 => some (.load64 2 112)
  | 47 => some (.load64 3 10544)
  | 48 => some (.jneReg 2 3 45)
  | 49 => some (.load64 2 20920)
  | 50 => some (.load64 3 64)
  | 51 => some (.jneReg 2 3 42)
  | 52 => some (.load64 3 10496)
  | 53 => some (.jneReg 2 3 40)
  | 54 => some (.load64 2 32)
  | 55 => some (.load64 3 152)
  | 56 => some (.jneReg 2 3 37)
  | 57 => some (.load64 2 120)
  | 58 => some (.load64 3 10552)
  | 59 => some (.jneReg 2 3 34)
  | 60 => some (.load64 2 20928)
  | 61 => some (.load64 3 72)
  | 62 => some (.jneReg 2 3 31)
  | 63 => some (.load64 3 10504)
  | 64 => some (.jneReg 2 3 29)
  | 65 => some (.load64 2 40)
  | 66 => some (.load64 3 160)
  | 67 => some (.jneReg 2 3 26)
  | 68 => some (.load64 2 128)
  | 69 => some (.load64 3 10560)
  | 70 => some (.jneReg 2 3 23)
  | 71 => some (.load64 2 184)
  | 72 => some (.jeqImm 2 0 21)
  | 73 => some (.load64 3 20896)
  | 74 => some (.jneReg 2 3 19)
  | 75 => some (.load64 5 10616)
  | 76 => some (.jeqImm 5 0 17)
  | 77 => some (.load64 2 176)
  | 78 => some (.load64 3 20888)
  | 79 => some (.jneReg 2 3 14)
  | 80 => some (.addImm 2 1)
  | 81 => some (.jeqImm 2 0 12)
  | 82 => some (.load64 3 20880)
  | 83 => some (.jeqImm 3 0 10)
  | 84 => some (.load64 4 168)
  | 85 => some (.jltReg 4 3 8)
  | 86 => some (.load64 5 10600)
  | 87 => some (.addReg 5 3)
  | 88 => some (.jltReg 5 3 5)
  | 89 => some (.subReg 4 3)
  | 90 => some (.store64 168 4)
  | 91 => some (.store64 10600 5)
  | 92 => some (.store64 176 2)
  | 93 => some (.movImm 0 0)
  | 94 => some (.exit)
  | _ => none

def leBytes : Nat → Nat → List Nat
  | 0, _ => []
  | n + 1, v => (v % 256) :: leBytes n (v / 256)

def row (op dst src off imm : Nat) : List Nat :=
  [op, dst + 16 * src] ++ leBytes 2 off ++ leBytes 4 imm

def encodeInsn : Insn → List Nat
  | .load64 dst off => row 0x79 dst 1 off 0
  | .load8 dst off => row 0x71 dst 1 off 0
  | .movImm dst value => row 0xb7 dst 0 0 value
  | .addImm dst value => row 0x07 dst 0 0 value
  | .addReg dst src => row 0x0f dst src 0 0
  | .subReg dst src => row 0x1f dst src 0 0
  | .jneImm dst imm skip => row 0x55 dst 0 skip imm
  | .jeqImm dst imm skip => row 0x15 dst 0 skip imm
  | .jneReg dst src skip => row 0x5d dst src skip 0
  | .jltReg dst src skip => row 0xad dst src skip 0
  | .store64 off src => row 0x7b 1 src off 0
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
  leBytes 8 760 ++ leBytes 8 760 ++ leBytes 8 8

def canonicalElf : List Nat :=
  elfHeader ++ segmentHeader ++
  (List.range 95).flatMap fun pc =>
    match instructionAt pc with
    | some i => encodeInsn i
    | none => []

/-! ## Execution model -/

def W : Nat := 2 ^ 64
def MAGIC : Nat := 826496067  -- "CTC1" little-endian, mode and reserved bytes zero

abbrev Mem := Nat → Nat
abbrev Regs := Nat → Nat
abbrev Writes := List (Nat × Nat)

def setReg (regs : Regs) (dst value : Nat) : Regs :=
  fun r => if r = dst then value else regs r

def addWord (x y : Nat) : Nat := (x + y) % W
def subWord (x y : Nat) : Nat := (x + W - y) % W

-- r1 holds the input pointer and is never written by this program, so loads
-- and stores address the input region directly by offset.
def run (m8 m64 : Mem) : Nat → Nat → Regs → Writes → Option (Nat × Writes)
  | 0, _, _, _ => none
  | fuel+1, pc, regs, ws =>
    match instructionAt pc with
    | none => none
    | some (.load64 dst off) => run m8 m64 fuel (pc+1) (setReg regs dst (m64 off)) ws
    | some (.load8 dst off) => run m8 m64 fuel (pc+1) (setReg regs dst (m8 off)) ws
    | some (.movImm dst value) => run m8 m64 fuel (pc+1) (setReg regs dst value) ws
    | some (.addImm dst value) =>
      run m8 m64 fuel (pc+1) (setReg regs dst (addWord (regs dst) value)) ws
    | some (.addReg dst src) =>
      run m8 m64 fuel (pc+1) (setReg regs dst (addWord (regs dst) (regs src))) ws
    | some (.subReg dst src) =>
      run m8 m64 fuel (pc+1) (setReg regs dst (subWord (regs dst) (regs src))) ws
    | some (.jneImm dst imm skip) =>
      run m8 m64 fuel (if regs dst = imm then pc+1 else pc+1+skip) regs ws
    | some (.jeqImm dst imm skip) =>
      run m8 m64 fuel (if regs dst = imm then pc+1+skip else pc+1) regs ws
    | some (.jneReg dst src skip) =>
      run m8 m64 fuel (if regs dst = regs src then pc+1 else pc+1+skip) regs ws
    | some (.jltReg dst src skip) =>
      run m8 m64 fuel (if regs dst < regs src then pc+1+skip else pc+1) regs ws
    | some (.store64 off src) => run m8 m64 fuel (pc+1) regs (ws ++ [(off, regs src)])
    | some .exit => some (regs 0, ws)

def execute (m8 m64 : Mem) : Option (Nat × Writes) := run m8 m64 95 0 (fun _ => 0) []

/-! ## Input layout (aligned serialization, two non-duplicate accounts)

Account A (source) at 8, account B (destination) at 10440, instruction at
20872. Within an account: dup marker +0, signer +1, writable +2,
executable +3, key +8, owner +40, data length +80, data +88. Within a
96-byte CTC1 cell: header +0, mint +8, authority +40, balance +72,
nonce +80, epoch +88. Instruction: length, then amount, nonce, epoch,
then the 32-byte program id. -/

def A := 8
def B := 10440
def IX := 20872

def accountOk (m8 m64 : Mem) (base : Nat) : Prop :=
  m8 base = 255 ∧ m8 (base+2) = 1 ∧ m8 (base+3) = 0 ∧
  m64 (base+80) = 96 ∧ m64 (base+88) = MAGIC

def word32Eq (m64 : Mem) (x y : Nat) : Prop :=
  m64 x = m64 y ∧ m64 (x+8) = m64 (y+8) ∧ m64 (x+16) = m64 (y+16) ∧ m64 (x+24) = m64 (y+24)

-- Named fields of the frame.
def amount (m64 : Mem) := m64 (IX+8)
def ixNonce (m64 : Mem) := m64 (IX+16)
def ixEpoch (m64 : Mem) := m64 (IX+24)
def srcBal (m64 : Mem) := m64 (A+88+72)
def srcNonce (m64 : Mem) := m64 (A+88+80)
def srcEpoch (m64 : Mem) := m64 (A+88+88)
def dstBal (m64 : Mem) := m64 (B+88+72)
def dstEpoch (m64 : Mem) := m64 (B+88+88)

/-- Account and authority guards: exactly two accounts, both well-formed
    writable non-executable CTC1 cells owned by the program, the source
    signed with a key equal to its stored authority, and the same mint. -/
def accountGuards (m8 m64 : Mem) : Prop :=
  m64 0 = 2 ∧ accountOk m8 m64 A ∧ accountOk m8 m64 B ∧ m8 (A+1) = 1 ∧
  m64 IX = 24 ∧
  word32Eq m64 (IX+32) (A+40) ∧ word32Eq m64 (IX+32) (B+40) ∧
  word32Eq m64 (A+8) (A+88+40) ∧ word32Eq m64 (A+88+8) (B+88+8)

/-- Replay and epoch guards. -/
def replayGuards (m64 : Mem) : Prop :=
  srcEpoch m64 ≠ 0 ∧ srcEpoch m64 = ixEpoch m64 ∧ dstEpoch m64 ≠ 0 ∧
  srcNonce m64 = ixNonce m64

/-- Arithmetic guard: exactly CrustToken.allowed on the u64 domain. -/
def arithmetic (m64 : Mem) : Prop :=
  Crust.Token.allowed (W - 1) (srcBal m64) (dstBal m64) (amount m64) (srcNonce m64)

def accepts (m8 m64 : Mem) : Prop :=
  accountGuards m8 m64 ∧ replayGuards m64 ∧ arithmetic m64

/-- The three writes the specification requires, in program order. -/
def specWrites (m64 : Mem) : Writes :=
  [(A+88+72, srcBal m64 - amount m64), (B+88+72, dstBal m64 + amount m64),
   (A+88+80, srcNonce m64 + 1)]

/-! ## R3/R6: exact behaviour of the decoded image -/

/-- Every check the image performs, in program order, as a continue-condition. -/
def rawGuards (m8 m64 : Mem) : Prop :=
  m64 0 = 2 ∧
  m8 8 = 255 ∧
  m8 10 = 1 ∧
  m8 11 = 0 ∧
  m64 88 = 96 ∧
  m64 96 = 826496067 ∧
  m8 10440 = 255 ∧
  m8 10442 = 1 ∧
  m8 10443 = 0 ∧
  m64 10520 = 96 ∧
  m64 10528 = 826496067 ∧
  m8 9 = 1 ∧
  m64 20872 = 24 ∧
  m64 20904 = m64 48 ∧
  m64 20904 = m64 10480 ∧
  m64 16 = m64 136 ∧
  m64 104 = m64 10536 ∧
  m64 20912 = m64 56 ∧
  m64 20912 = m64 10488 ∧
  m64 24 = m64 144 ∧
  m64 112 = m64 10544 ∧
  m64 20920 = m64 64 ∧
  m64 20920 = m64 10496 ∧
  m64 32 = m64 152 ∧
  m64 120 = m64 10552 ∧
  m64 20928 = m64 72 ∧
  m64 20928 = m64 10504 ∧
  m64 40 = m64 160 ∧
  m64 128 = m64 10560 ∧
  ¬ (m64 184 = 0) ∧
  m64 184 = m64 20896 ∧
  ¬ (m64 10616 = 0) ∧
  m64 176 = m64 20888 ∧
  ¬ (addWord (m64 176) 1 = 0) ∧
  ¬ (m64 20880 = 0) ∧
  ¬ (m64 168 < m64 20880) ∧
  ¬ (addWord (m64 10600) (m64 20880) < m64 20880)

/-- The image's writes on the success path, in program order. -/
def rawWrites (m64 : Mem) : Writes :=
  [(168, subWord (m64 168) (m64 20880)), (10600, addWord (m64 10600) (m64 20880)), (176, addWord (m64 176) 1)]

open Classical in
theorem execute_raw (m8 m64 : Mem) :
    execute m8 m64 = if rawGuards m8 m64 then some (0, rawWrites m64) else some (1, []) := by
  by_cases h0 : m64 0 = 2
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_false h0, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h1 : m8 8 = 255
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_false h1, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h2 : m8 10 = 1
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_false h2, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h3 : m8 11 = 0
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_false h3, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h4 : m64 88 = 96
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_false h4, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h5 : m64 96 = 826496067
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_false h5, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h6 : m8 10440 = 255
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_false h6, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h7 : m8 10442 = 1
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_false h7, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h8 : m8 10443 = 0
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_false h8, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h9 : m64 10520 = 96
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_false h9, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h10 : m64 10528 = 826496067
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_false h10, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h11 : m8 9 = 1
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_false h11, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h12 : m64 20872 = 24
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_false h12, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h13 : m64 20904 = m64 48
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_false h13, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h14 : m64 20904 = m64 10480
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_false h14, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h15 : m64 16 = m64 136
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_false h15, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h16 : m64 104 = m64 10536
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_false h16, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h17 : m64 20912 = m64 56
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_false h17, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h18 : m64 20912 = m64 10488
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_false h18, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h19 : m64 24 = m64 144
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_false h19, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h20 : m64 112 = m64 10544
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_false h20, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h21 : m64 20920 = m64 64
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_false h21, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h22 : m64 20920 = m64 10496
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_false h22, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h23 : m64 32 = m64 152
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_false h23, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h24 : m64 120 = m64 10552
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_false h24, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h25 : m64 20928 = m64 72
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_false h25, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h26 : m64 20928 = m64 10504
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_false h26, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h27 : m64 40 = m64 160
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_false h27, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h28 : m64 128 = m64 10560
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_false h28, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h29 : m64 184 = 0
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_true h29, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h30 : m64 184 = m64 20896
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_false h30, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h31 : m64 10616 = 0
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_true h31, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h32 : m64 176 = m64 20888
  case neg => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_false h32, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h33 : addWord (m64 176) 1 = 0
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_true h32, eq_true h33, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h34 : m64 20880 = 0
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_true h32, eq_false h33, eq_true h34, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h35 : m64 168 < m64 20880
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_true h32, eq_false h33, eq_false h34, eq_true h35, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  by_cases h36 : addWord (m64 10600) (m64 20880) < m64 20880
  case pos => simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_true h32, eq_false h33, eq_false h34, eq_false h35, eq_true h36, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true]
  simp only [execute, run, instructionAt, setReg, rawGuards, rawWrites, eq_true h0, eq_true h1, eq_true h2, eq_true h3, eq_true h4, eq_true h5, eq_true h6, eq_true h7, eq_true h8, eq_true h9, eq_true h10, eq_true h11, eq_true h12, eq_true h13, eq_true h14, eq_true h15, eq_true h16, eq_true h17, eq_true h18, eq_true h19, eq_true h20, eq_true h21, eq_true h22, eq_true h23, eq_true h24, eq_true h25, eq_true h26, eq_true h27, eq_true h28, eq_false h29, eq_true h30, eq_false h31, eq_true h32, eq_false h33, eq_false h34, eq_false h35, eq_false h36, Nat.reduceAdd, ↓reduceIte, Nat.reduceEqDiff, true_and, and_true, false_and, and_false, not_true_eq_false, not_false_eq_true, List.nil_append, List.cons_append, List.append_assoc]

#print axioms execute_raw

end Crust.Ctc1ByteModel
