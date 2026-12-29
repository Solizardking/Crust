namespace Crust.ExactCanary

def pinnedELF : List UInt8 := [
  127, 69, 76, 70, 2, 1, 1, 0,
  0, 0, 0, 0, 0, 0, 0, 0,
  3, 0, 247, 0, 1, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 0, 0,
  64, 0, 0, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 0, 0, 0, 0,
  3, 0, 0, 0, 64, 0, 56, 0,
  1, 0, 0, 0, 0, 0, 0, 0,
  1, 0, 0, 0, 1, 0, 0, 0,
  120, 0, 0, 0, 0, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 0, 0,
  0, 0, 0, 0, 1, 0, 0, 0,
  112, 0, 0, 0, 0, 0, 0, 0,
  112, 0, 0, 0, 0, 0, 0, 0,
  8, 0, 0, 0, 0, 0, 0, 0,
  121, 18, 0, 0, 0, 0, 0, 0,
  85, 2, 10, 0, 0, 0, 0, 0,
  121, 18, 8, 0, 0, 0, 0, 0,
  85, 2, 8, 0, 24, 0, 0, 0,
  121, 18, 16, 0, 0, 0, 0, 0,
  121, 19, 24, 0, 0, 0, 0, 0,
  121, 20, 32, 0, 0, 0, 0, 0,
  173, 50, 4, 0, 0, 0, 0, 0,
  31, 50, 0, 0, 0, 0, 0, 0,
  93, 66, 2, 0, 0, 0, 0, 0,
  183, 0, 0, 0, 0, 0, 0, 0,
  149, 0, 0, 0, 0, 0, 0, 0,
  183, 0, 0, 0, 1, 0, 0, 0,
  149, 0, 0, 0, 0, 0, 0, 0
]

inductive Instr where
  | load (dst offset : Nat)
  | jneImm (dst skip imm : Nat)
  | jlt (dst src skip : Nat)
  | sub (dst src : Nat)
  | jne (dst src skip : Nat)
  | mov (dst imm : Nat)
  | exit
  deriving DecidableEq, Repr

-- Only the encodings used by this canary are defined here. Other encodings
-- fail closed, including negative offsets, unsupported registers and calls.
def decode : List UInt8 → Option Instr
  | [121, 18, off, 0, 0, 0, 0, 0] => some (.load 2 off.toNat)
  | [121, 19, off, 0, 0, 0, 0, 0] => some (.load 3 off.toNat)
  | [121, 20, off, 0, 0, 0, 0, 0] => some (.load 4 off.toNat)
  | [85, 2, off, 0, imm, 0, 0, 0] => some (.jneImm 2 off.toNat imm.toNat)
  | [173, 50, off, 0, 0, 0, 0, 0] => some (.jlt 2 3 off.toNat)
  | [31, 50, 0, 0, 0, 0, 0, 0] => some (.sub 2 3)
  | [93, 66, off, 0, 0, 0, 0, 0] => some (.jne 2 4 off.toNat)
  | [183, 0, 0, 0, imm, 0, 0, 0] => some (.mov 0 imm.toNat)
  | [149, 0, 0, 0, 0, 0, 0, 0] => some .exit
  | _ => none

def decodeText (text : List UInt8) : Nat → Option (List Instr)
  | 0 => if text.isEmpty then some [] else none
  | n + 1 => do
      let ins ← decode (text.take 8)
      let rest ← decodeText (text.drop 8) n
      return ins :: rest

def program : List Instr :=
  [.load 2 0, .jneImm 2 10 0, .load 2 8, .jneImm 2 8 24,
   .load 2 16, .load 3 24, .load 4 32, .jlt 2 3 4, .sub 2 3,
   .jne 2 4 2, .mov 0 0, .exit, .mov 0 1, .exit]

theorem exact_decode : decodeText (pinnedELF.drop 120) 14 = some program := by decide

def set (regs : Nat → UInt64) (dst : Nat) (value : UInt64) : Nat → UInt64 :=
  fun i => if i = dst then value else regs i

private theorem set_shadow (r : Nat → UInt64) (i : Nat) (x y : UInt64) :
    set (set r i x) i y = set r i y := by
  funext j
  by_cases h : j = i <;> simp [set, h]

def run (text : List Instr) (memory : Nat → Option UInt64) :
    Nat → Nat → (Nat → UInt64) → Option UInt64
  | 0, _, _ => none
  | fuel + 1, pc, regs =>
    match text[pc]? with
    | some (.load dst off) => do
        let v ← memory off
        run text memory fuel (pc + 1) (set regs dst v)
    | some (.jneImm dst skip imm) =>
        run text memory fuel (if regs dst ≠ UInt64.ofNat imm then pc + 1 + skip else pc + 1) regs
    | some (.jlt dst src skip) =>
        run text memory fuel (if regs dst < regs src then pc + 1 + skip else pc + 1) regs
    | some (.jne dst src skip) =>
        run text memory fuel (if regs dst ≠ regs src then pc + 1 + skip else pc + 1) regs
    | some (.sub dst src) =>
        run text memory fuel (pc + 1) (set regs dst (regs dst - regs src))
    | some (.mov dst imm) =>
        run text memory fuel (pc + 1) (set regs dst (UInt64.ofNat imm))
    | some .exit => some (regs 0)
    | none => none

def input (accounts length b a z : UInt64) (offset : Nat) : Option UInt64 :=
  match offset with
  | 0 => some accounts
  | 8 => some length
  | 16 => if length = 24 then some b else none
  | 24 => if length = 24 then some a else none
  | 32 => if length = 24 then some z else none
  | _ => none

def execute (elf : List UInt8) (accounts length b a z : UInt64) : Option UInt64 := do
  if elf = pinnedELF then
    let text ← decodeText (elf.drop 120) 14
    run text (input accounts length b a z) 14 0 (fun _ => 0)
  else none

def regs7 (b a z : UInt64) : Nat → UInt64 :=
  set (set (set (fun _ => 0) 2 b) 3 a) 4 z

theorem decode_exec (b a z : UInt64) :
    execute pinnedELF 0 24 b a z = run program (input 0 24 b a z) 14 0 (fun _ => 0) := by
  unfold execute
  rw [ite_eq_left rfl, exact_decode]
  rfl

-- Decode each concrete program counter once, without symbolically
-- normalizing the recursion to unknown PCs.
private theorem at0 : program[0]? = some (.load 2 0) := rfl
private theorem at1 : program[1]? = some (.jneImm 2 10 0) := rfl
private theorem at2 : program[2]? = some (.load 2 8) := rfl
private theorem at3 : program[3]? = some (.jneImm 2 8 24) := rfl
private theorem at4 : program[4]? = some (.load 2 16) := rfl
private theorem at5 : program[5]? = some (.load 3 24) := rfl
private theorem at6 : program[6]? = some (.load 4 32) := rfl
private theorem at7 : program[7]? = some (.jlt 2 3 4) := rfl
private theorem at8 : program[8]? = some (.sub 2 3) := rfl
private theorem at9 : program[9]? = some (.jne 2 4 2) := rfl
private theorem at10 : program[10]? = some (.mov 0 0) := rfl
private theorem at11 : program[11]? = some (.exit) := rfl
private theorem at12 : program[12]? = some (.mov 0 1) := rfl
private theorem at13 : program[13]? = some (.exit) := rfl
private theorem left_reg (b a z : UInt64) : regs7 b a z 2 = b := rfl
private theorem right_reg (b a z : UInt64) : regs7 b a z 3 = a := rfl
private theorem debit_reg (b a z : UInt64) :
    set (regs7 b a z) 2 (b - a) 2 = b - a := rfl
private theorem expect_reg (b a z : UInt64) :
    set (regs7 b a z) 2 (b - a) 4 = z := rfl

theorem instruction_result (b a z : UInt64) :
    execute pinnedELF 0 24 b a z = some (if b < a then 1 else if b - a = z then 0 else 1) := by
  rw [decode_exec]
  rw [run, at0]
  change run program (input 0 24 b a z) 13 1 (set (fun _ => 0) 2 0) = _
  rw [run, at1]
  change run program (input 0 24 b a z) 12 2 (set (fun _ => 0) 2 0) = _
  rw [run, at2]
  change run program (input 0 24 b a z) 11 3 (set (set (fun _ => 0) 2 0) 2 24) = _
  rw [run, at3]
  change run program (input 0 24 b a z) 10 4 (set (set (fun _ => 0) 2 0) 2 24) = _
  rw [run, at4]
  change run program (input 0 24 b a z) 9 5 (set (set (set (fun _ => 0) 2 0) 2 24) 2 b) = _
  rw [set_shadow, set_shadow]
  rw [run, at5]
  change run program (input 0 24 b a z) 8 6 (set (set (fun _ => 0) 2 b) 3 a) = _
  rw [run, at6]
  change run program (input 0 24 b a z) 7 7 (regs7 b a z) = _
  rw [run, at7]
  change run program (input 0 24 b a z) 6 (if regs7 b a z 2 < regs7 b a z 3 then 12 else 8) (regs7 b a z) = _
  rw [left_reg, right_reg]
  by_cases h : b < a
  · simp only [h, ite_true]
    rfl
  · simp only [h, ite_false]
    rw [run, at8]
    change run program (input 0 24 b a z) 5 9 (set (regs7 b a z) 2 (regs7 b a z 2 - regs7 b a z 3)) = _
    rw [left_reg, right_reg]
    change run program (input 0 24 b a z) 5 9 (set (regs7 b a z) 2 (b-a)) = _
    rw [run, at9]
    change run program (input 0 24 b a z) 4 (if set (regs7 b a z) 2 (b-a) 2 ≠ set (regs7 b a z) 2 (b-a) 4 then 12 else 10) (set (regs7 b a z) 2 (b-a)) = _
    rw [debit_reg, expect_reg]
    by_cases he : b - a = z
    · simp only [he, ne_eq, not_true_eq_false, ite_false, ite_true]
      rfl
    · simp only [he, ne_eq, not_false_eq_true, ite_true, ite_false]
      rfl

theorem natural_result (b a z : UInt64) :
    execute pinnedELF 0 24 b a z = some 0 ↔ a.toNat ≤ b.toNat ∧ b.toNat - a.toNat = z.toNat := by
  rw [instruction_result]
  have ltCmp : b < a ↔ b.toNat < a.toNat := Iff.rfl
  by_cases h : b < a
  · have hn := ltCmp.mp h
    simp [h, show ¬ a.toNat ≤ b.toNat by omega]
  · have ha : a ≤ b := by
      have hn : ¬ b.toNat < a.toNat := fun hh => h (ltCmp.mpr hh)
      change a.toNat ≤ b.toNat
      omega
    have hsub : (b - a).toNat = b.toNat - a.toNat := UInt64.toNat_sub_of_le b a ha
    have he : b - a = z ↔ b.toNat - a.toNat = z.toNat := by
      rw [← hsub]
      exact UInt64.toNat_inj.symm
    simp [h, he, show a.toNat ≤ b.toNat by exact ha]

#print axioms exact_decode
#print axioms instruction_result
#print axioms natural_result
end Crust.ExactCanary

def main (args : List String) : IO UInt32 := do
  match args with
  | [path] =>
    let bytes ← IO.FS.readBinFile path
    if bytes.data.toList == Crust.ExactCanary.pinnedELF then
      IO.println "Exact ELF matched; scoped instruction theorem checked."
      return 0
    else
      IO.eprintln "ELF differs from the proven reference image."
      return 2
  | _ =>
    IO.eprintln "Usage: lean --run native/ExactCanary.lean <checked-debit.so>"
    return 2
