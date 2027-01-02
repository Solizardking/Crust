import Schedules
/-!
The exact bytes of one small program, and what they do with every input.

`elf` is the whole file `settle_price.so`. It is decoded here byte by byte, and run by a small model of sBPF. The model knows the fifteen kinds of instruction that this file uses.
Anything else stops it.

1. `decoded`: these 568 bytes are these 56 instructions.
2. `program_is`: what the file does on any memory at all, in the machine's own 64-bit arithmetic.
3. `paid_exactly`: it returns 0 exactly when the right whole number is now in the account and nothing else has changed.
4. `calls_are_the_model`, `nobody_gains_together`: any number of calls is `Crust.Schedules.run` of M35. So however often everybody settles, together they gain nothing.

What has to be believed: that this model of sBPF is right, that the runtime starts the text at its first instruction with the input where `Shape` says and the other registers at zero,
and that the memory it reads is there. `vm.py` compares that with a real virtual machine, on many calls and not on all.
-/
namespace Crust.Bytes

def elf : List UInt8 := [
  127, 69, 76, 70, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 247, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0,
  64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 64, 0, 56, 0, 1, 0, 0, 0, 0, 0, 0, 0,
  1, 0, 0, 0, 1, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0,
  192, 1, 0, 0, 0, 0, 0, 0, 192, 1, 0, 0, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 0, 0, 121, 18, 0, 0, 0, 0, 0, 0,
  85, 2, 42, 0, 1, 0, 0, 0, 97, 18, 8, 0, 0, 0, 0, 0, 85, 2, 40, 0, 255, 1, 1, 0, 121, 18, 88, 0, 0, 0, 0, 0,
  85, 2, 38, 0, 8, 0, 0, 0, 121, 18, 112, 40, 0, 0, 0, 0, 85, 2, 36, 0, 32, 0, 0, 0, 121, 18, 48, 0, 0, 0, 0, 0,
  121, 19, 152, 40, 0, 0, 0, 0, 93, 50, 33, 0, 0, 0, 0, 0, 121, 18, 56, 0, 0, 0, 0, 0, 121, 19, 160, 40, 0, 0, 0, 0,
  93, 50, 30, 0, 0, 0, 0, 0, 121, 18, 64, 0, 0, 0, 0, 0, 121, 19, 168, 40, 0, 0, 0, 0, 93, 50, 27, 0, 0, 0, 0, 0,
  121, 18, 72, 0, 0, 0, 0, 0, 121, 19, 176, 40, 0, 0, 0, 0, 93, 50, 24, 0, 0, 0, 0, 0, 121, 18, 120, 40, 0, 0, 0, 0,
  121, 19, 128, 40, 0, 0, 0, 0, 121, 20, 136, 40, 0, 0, 0, 0, 121, 21, 144, 40, 0, 0, 0, 0, 181, 3, 23, 0, 0, 0, 0, 0,
  37, 3, 24, 0, 0, 202, 154, 59, 37, 4, 25, 0, 0, 202, 154, 59, 37, 5, 26, 0, 0, 202, 154, 59, 173, 69, 7, 0, 0, 0, 0, 0,
  31, 69, 0, 0, 0, 0, 0, 0, 47, 83, 0, 0, 0, 0, 0, 0, 55, 3, 0, 0, 64, 66, 15, 0, 15, 50, 0, 0, 0, 0, 0, 0,
  173, 50, 12, 0, 0, 0, 0, 0, 123, 33, 96, 0, 0, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 31, 84, 0, 0, 0, 0, 0, 0,
  47, 67, 0, 0, 0, 0, 0, 0, 7, 3, 0, 0, 63, 66, 15, 0, 55, 3, 0, 0, 64, 66, 15, 0, 173, 50, 5, 0, 0, 0, 0, 0,
  31, 50, 0, 0, 0, 0, 0, 0, 123, 33, 96, 0, 0, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 1, 0, 0, 0,
  149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 2, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 112, 23, 0, 0,
  149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 113, 23, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 114, 23, 0, 0,
  149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 115, 23, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0]

/-! ## Decoding -/

inductive Ins where
  | load (dst src : Nat) (off : UInt64)      -- 8 bytes
  | load4 (dst src : Nat) (off : UInt64)     -- 4 bytes
  | store (dst src : Nat) (off : UInt64)     -- 8 bytes
  | add (dst src : Nat) | sub (dst src : Nat) | mul (dst src : Nat)
  | addI (dst : Nat) (imm : UInt64) | divI (dst : Nat) (imm : UInt64) | movI (dst : Nat) (imm : UInt64)
  | neI (dst : Nat) (imm : UInt64) (skip : Nat) | leI (dst : Nat) (imm : UInt64) (skip : Nat) | gtI (dst : Nat) (imm : UInt64) (skip : Nat)
  | ne (dst src skip : Nat) | lt (dst src skip : Nat)
  | exit
  deriving DecidableEq, Repr

/-- One instruction: the code, two registers in one byte, two bytes of offset and four of number. Numbers and offsets below zero are not used in this file and stop here. -/
def decode : List UInt8 → Option Ins
  | [op, rg, o0, o1, i0, i1, i2, i3] =>
    let dst := rg.toNat % 16; let src := rg.toNat / 16
    let off := o0.toNat + 256 * o1.toNat
    let imm := i0.toNat + 256 * i1.toNat + 65536 * i2.toNat + 16777216 * i3.toNat
    if off < 32768 ∧ imm < 2147483648 ∧ dst < 10 ∧ src < 10 then
      match op.toNat, src, off, imm with
      | 0x79, _, _, 0 => some (.load dst src (UInt64.ofNat off))
      | 0x61, _, _, 0 => some (.load4 dst src (UInt64.ofNat off))
      | 0x7b, _, _, 0 => some (.store dst src (UInt64.ofNat off))
      | 0x0f, _, 0, 0 => some (.add dst src)
      | 0x1f, _, 0, 0 => some (.sub dst src)
      | 0x2f, _, 0, 0 => some (.mul dst src)
      | 0x07, 0, 0, _ => some (.addI dst (UInt64.ofNat imm))
      | 0x37, 0, 0, _ => if imm = 0 then none else some (.divI dst (UInt64.ofNat imm))
      | 0xb7, 0, 0, _ => some (.movI dst (UInt64.ofNat imm))
      | 0x55, 0, _, _ => some (.neI dst (UInt64.ofNat imm) off)
      | 0xb5, 0, _, _ => some (.leI dst (UInt64.ofNat imm) off)
      | 0x25, 0, _, _ => some (.gtI dst (UInt64.ofNat imm) off)
      | 0x5d, _, _, 0 => some (.ne dst src off)
      | 0xad, _, _, 0 => some (.lt dst src off)
      | 0x95, 0, 0, 0 => if dst = 0 then some .exit else none
      | _, _, _, _ => none
    else none
  | _ => none

def decodeAll : Nat → List UInt8 → Option (List Ins)
  | 0, rest => if rest.isEmpty then some [] else none
  | n + 1, bytes => do return (← decode (bytes.take 8)) :: (← decodeAll n (bytes.drop 8))

/-- The program text starts after the 64 bytes of the file header and the 56 of its one segment. -/
def text : List Ins := [
  .load 2 1 0, .neI 2 1 42, .load4 2 1 8, .neI 2 66047 40, .load 2 1 88, .neI 2 8 38, .load 2 1 10352, .neI 2 32 36,
  .load 2 1 48, .load 3 1 10392, .ne 2 3 33, .load 2 1 56, .load 3 1 10400, .ne 2 3 30,
  .load 2 1 64, .load 3 1 10408, .ne 2 3 27, .load 2 1 72, .load 3 1 10416, .ne 2 3 24,
  .load 2 1 10360, .load 3 1 10368, .load 4 1 10376, .load 5 1 10384,
  .leI 3 0 23, .gtI 3 1000000000 24, .gtI 4 1000000000 25, .gtI 5 1000000000 26,
  .lt 5 4 7, .sub 5 4, .mul 3 5, .divI 3 1000000, .add 2 3, .lt 2 3 12, .store 1 2 96, .exit,
  .sub 4 5, .mul 3 4, .addI 3 999999, .divI 3 1000000, .lt 2 3 5, .sub 2 3, .store 1 2 96, .exit,
  .movI 0 1, .exit, .movI 0 2, .exit, .movI 0 6000, .exit, .movI 0 6001, .exit, .movI 0 6002, .exit, .movI 0 6003, .exit]

theorem decoded : decodeAll 56 (elf.drop 120) = some text := by decide +kernel

/-! ## Running -/

abbrev Mem := UInt64 → UInt8

def read (m : Mem) (at_ : UInt64) : Nat → UInt64
  | 0 => 0
  | n + 1 => (m at_).toUInt64 + 256 * read m (at_ + 1) n

def write (m : Mem) (at_ v : UInt64) : Mem := fun a =>
  if a - at_ < 8 then (v >>> (8 * (a - at_))).toUInt8 else m a

structure Regs where
  (r0 r1 r2 r3 r4 r5 : UInt64)

/-- The registers that the file uses. Any other one stops the program. -/
def Regs.get (r : Regs) : Nat → Option UInt64
  | 0 => some r.r0 | 1 => some r.r1 | 2 => some r.r2 | 3 => some r.r3 | 4 => some r.r4 | 5 => some r.r5 | _ => none
def Regs.set (r : Regs) (v : UInt64) : Nat → Option Regs
  | 0 => some { r with r0 := v } | 2 => some { r with r2 := v } | 3 => some { r with r3 := v } | 4 => some { r with r4 := v } | 5 => some { r with r5 := v } | _ => none

/-- One instruction at `pc`, and then `go` with the next place, the registers and the memory. A register that is not one of these stops. -/
def one (go : Nat → Regs → Mem → Option (UInt64 × Mem)) (pc : Nat) (r : Regs) (m : Mem) : Ins → Option (UInt64 × Mem)
  | .load d s o => (r.get s).bind fun a => (r.set (read m (a + o) 8) d).bind fun r => go (pc + 1) r m
  | .load4 d s o => (r.get s).bind fun a => (r.set (read m (a + o) 4) d).bind fun r => go (pc + 1) r m
  | .store d s o => (r.get d).bind fun a => (r.get s).bind fun v => go (pc + 1) r (write m (a + o) v)
  | .add d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a + b) d).bind fun r => go (pc + 1) r m
  | .sub d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a - b) d).bind fun r => go (pc + 1) r m
  | .mul d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a * b) d).bind fun r => go (pc + 1) r m
  | .addI d v => (r.get d).bind fun a => (r.set (a + v) d).bind fun r => go (pc + 1) r m
  | .divI d v => (r.get d).bind fun a => (r.set (a / v) d).bind fun r => go (pc + 1) r m
  | .movI d v => (r.set v d).bind fun r => go (pc + 1) r m
  | .neI d v k => (r.get d).bind fun a => if a = v then go (pc + 1) r m else go (pc + 1 + k) r m
  | .leI d v k => (r.get d).bind fun a => if a ≤ v then go (pc + 1 + k) r m else go (pc + 1) r m
  | .gtI d v k => (r.get d).bind fun a => if v < a then go (pc + 1 + k) r m else go (pc + 1) r m
  | .ne d s k => (r.get d).bind fun a => (r.get s).bind fun b => if a = b then go (pc + 1) r m else go (pc + 1 + k) r m
  | .lt d s k => (r.get d).bind fun a => (r.get s).bind fun b => if a < b then go (pc + 1 + k) r m else go (pc + 1) r m
  | .exit => some (r.r0, m)

/-- What the call returns in register 0, and the memory. `none` if the text runs out or the steps do. -/
def run (p : List Ins) : Nat → Nat → Regs → Mem → Option (UInt64 × Mem)
  | 0, _, _, _ => none
  | n + 1, pc, r, m => (p[pc]?).bind (one (run p n) pc r m)

theorem step {p : List Ins} {pc : Nat} {i : Ins} (h : p[pc]? = some i) (n : Nat) (r : Regs) (m : Mem) : run p (n + 1) pc r m = one (run p n) pc r m i := by
  rw [run, h, Option.bind_some]

/-- Where the runtime puts the input. Register 1 points at it, and the others start at zero. -/
def BASE : UInt64 := 0x400000000

/-- The whole file on any memory. -/
def execute (file : List UInt8) (m : Mem) : Option (UInt64 × Mem) := do
  run (← decodeAll 56 (file.drop 120)) 56 0 ⟨0, BASE, 0, 0, 0, 0⟩ m

section Steps
/-! One line for each of the 56 instructions: what it does to any registers and any memory. All by definition. -/
variable (n : Nat) (a b c d e f : UInt64) (m : Mem)
theorem s0 : run text (n + 1) 0 ⟨a, b, c, d, e, f⟩ m = run text n 1 ⟨a, b, read m (b + 0) 8, d, e, f⟩ m := (step (pc := 0) (i := .load 2 1 0) rfl n _ m).trans rfl
theorem s1 : run text (n + 1) 1 ⟨a, b, c, d, e, f⟩ m = if c = 1 then run text n 2 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 1) (i := .neI 2 1 42) rfl n _ m).trans rfl
theorem s2 : run text (n + 1) 2 ⟨a, b, c, d, e, f⟩ m = run text n 3 ⟨a, b, read m (b + 8) 4, d, e, f⟩ m := (step (pc := 2) (i := .load4 2 1 8) rfl n _ m).trans rfl
theorem s3 : run text (n + 1) 3 ⟨a, b, c, d, e, f⟩ m = if c = 66047 then run text n 4 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 3) (i := .neI 2 66047 40) rfl n _ m).trans rfl
theorem s4 : run text (n + 1) 4 ⟨a, b, c, d, e, f⟩ m = run text n 5 ⟨a, b, read m (b + 88) 8, d, e, f⟩ m := (step (pc := 4) (i := .load 2 1 88) rfl n _ m).trans rfl
theorem s5 : run text (n + 1) 5 ⟨a, b, c, d, e, f⟩ m = if c = 8 then run text n 6 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 5) (i := .neI 2 8 38) rfl n _ m).trans rfl
theorem s6 : run text (n + 1) 6 ⟨a, b, c, d, e, f⟩ m = run text n 7 ⟨a, b, read m (b + 10352) 8, d, e, f⟩ m := (step (pc := 6) (i := .load 2 1 10352) rfl n _ m).trans rfl
theorem s7 : run text (n + 1) 7 ⟨a, b, c, d, e, f⟩ m = if c = 32 then run text n 8 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 7) (i := .neI 2 32 36) rfl n _ m).trans rfl
theorem s8 : run text (n + 1) 8 ⟨a, b, c, d, e, f⟩ m = run text n 9 ⟨a, b, read m (b + 48) 8, d, e, f⟩ m := (step (pc := 8) (i := .load 2 1 48) rfl n _ m).trans rfl
theorem s9 : run text (n + 1) 9 ⟨a, b, c, d, e, f⟩ m = run text n 10 ⟨a, b, c, read m (b + 10392) 8, e, f⟩ m := (step (pc := 9) (i := .load 3 1 10392) rfl n _ m).trans rfl
theorem s10 : run text (n + 1) 10 ⟨a, b, c, d, e, f⟩ m = if c = d then run text n 11 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 10) (i := .ne 2 3 33) rfl n _ m).trans rfl
theorem s11 : run text (n + 1) 11 ⟨a, b, c, d, e, f⟩ m = run text n 12 ⟨a, b, read m (b + 56) 8, d, e, f⟩ m := (step (pc := 11) (i := .load 2 1 56) rfl n _ m).trans rfl
theorem s12 : run text (n + 1) 12 ⟨a, b, c, d, e, f⟩ m = run text n 13 ⟨a, b, c, read m (b + 10400) 8, e, f⟩ m := (step (pc := 12) (i := .load 3 1 10400) rfl n _ m).trans rfl
theorem s13 : run text (n + 1) 13 ⟨a, b, c, d, e, f⟩ m = if c = d then run text n 14 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 13) (i := .ne 2 3 30) rfl n _ m).trans rfl
theorem s14 : run text (n + 1) 14 ⟨a, b, c, d, e, f⟩ m = run text n 15 ⟨a, b, read m (b + 64) 8, d, e, f⟩ m := (step (pc := 14) (i := .load 2 1 64) rfl n _ m).trans rfl
theorem s15 : run text (n + 1) 15 ⟨a, b, c, d, e, f⟩ m = run text n 16 ⟨a, b, c, read m (b + 10408) 8, e, f⟩ m := (step (pc := 15) (i := .load 3 1 10408) rfl n _ m).trans rfl
theorem s16 : run text (n + 1) 16 ⟨a, b, c, d, e, f⟩ m = if c = d then run text n 17 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 16) (i := .ne 2 3 27) rfl n _ m).trans rfl
theorem s17 : run text (n + 1) 17 ⟨a, b, c, d, e, f⟩ m = run text n 18 ⟨a, b, read m (b + 72) 8, d, e, f⟩ m := (step (pc := 17) (i := .load 2 1 72) rfl n _ m).trans rfl
theorem s18 : run text (n + 1) 18 ⟨a, b, c, d, e, f⟩ m = run text n 19 ⟨a, b, c, read m (b + 10416) 8, e, f⟩ m := (step (pc := 18) (i := .load 3 1 10416) rfl n _ m).trans rfl
theorem s19 : run text (n + 1) 19 ⟨a, b, c, d, e, f⟩ m = if c = d then run text n 20 ⟨a, b, c, d, e, f⟩ m else run text n 44 ⟨a, b, c, d, e, f⟩ m := (step (pc := 19) (i := .ne 2 3 24) rfl n _ m).trans rfl
theorem s20 : run text (n + 1) 20 ⟨a, b, c, d, e, f⟩ m = run text n 21 ⟨a, b, read m (b + 10360) 8, d, e, f⟩ m := (step (pc := 20) (i := .load 2 1 10360) rfl n _ m).trans rfl
theorem s21 : run text (n + 1) 21 ⟨a, b, c, d, e, f⟩ m = run text n 22 ⟨a, b, c, read m (b + 10368) 8, e, f⟩ m := (step (pc := 21) (i := .load 3 1 10368) rfl n _ m).trans rfl
theorem s22 : run text (n + 1) 22 ⟨a, b, c, d, e, f⟩ m = run text n 23 ⟨a, b, c, d, read m (b + 10376) 8, f⟩ m := (step (pc := 22) (i := .load 4 1 10376) rfl n _ m).trans rfl
theorem s23 : run text (n + 1) 23 ⟨a, b, c, d, e, f⟩ m = run text n 24 ⟨a, b, c, d, e, read m (b + 10384) 8⟩ m := (step (pc := 23) (i := .load 5 1 10384) rfl n _ m).trans rfl
theorem s24 : run text (n + 1) 24 ⟨a, b, c, d, e, f⟩ m = if d ≤ 0 then run text n 48 ⟨a, b, c, d, e, f⟩ m else run text n 25 ⟨a, b, c, d, e, f⟩ m := (step (pc := 24) (i := .leI 3 0 23) rfl n _ m).trans rfl
theorem s25 : run text (n + 1) 25 ⟨a, b, c, d, e, f⟩ m = if 1000000000 < d then run text n 50 ⟨a, b, c, d, e, f⟩ m else run text n 26 ⟨a, b, c, d, e, f⟩ m := (step (pc := 25) (i := .gtI 3 1000000000 24) rfl n _ m).trans rfl
theorem s26 : run text (n + 1) 26 ⟨a, b, c, d, e, f⟩ m = if 1000000000 < e then run text n 52 ⟨a, b, c, d, e, f⟩ m else run text n 27 ⟨a, b, c, d, e, f⟩ m := (step (pc := 26) (i := .gtI 4 1000000000 25) rfl n _ m).trans rfl
theorem s27 : run text (n + 1) 27 ⟨a, b, c, d, e, f⟩ m = if 1000000000 < f then run text n 54 ⟨a, b, c, d, e, f⟩ m else run text n 28 ⟨a, b, c, d, e, f⟩ m := (step (pc := 27) (i := .gtI 5 1000000000 26) rfl n _ m).trans rfl
theorem s28 : run text (n + 1) 28 ⟨a, b, c, d, e, f⟩ m = if f < e then run text n 36 ⟨a, b, c, d, e, f⟩ m else run text n 29 ⟨a, b, c, d, e, f⟩ m := (step (pc := 28) (i := .lt 5 4 7) rfl n _ m).trans rfl
theorem s29 : run text (n + 1) 29 ⟨a, b, c, d, e, f⟩ m = run text n 30 ⟨a, b, c, d, e, f - e⟩ m := (step (pc := 29) (i := .sub 5 4) rfl n _ m).trans rfl
theorem s30 : run text (n + 1) 30 ⟨a, b, c, d, e, f⟩ m = run text n 31 ⟨a, b, c, d * f, e, f⟩ m := (step (pc := 30) (i := .mul 3 5) rfl n _ m).trans rfl
theorem s31 : run text (n + 1) 31 ⟨a, b, c, d, e, f⟩ m = run text n 32 ⟨a, b, c, d / 1000000, e, f⟩ m := (step (pc := 31) (i := .divI 3 1000000) rfl n _ m).trans rfl
theorem s32 : run text (n + 1) 32 ⟨a, b, c, d, e, f⟩ m = run text n 33 ⟨a, b, c + d, d, e, f⟩ m := (step (pc := 32) (i := .add 2 3) rfl n _ m).trans rfl
theorem s33 : run text (n + 1) 33 ⟨a, b, c, d, e, f⟩ m = if c < d then run text n 46 ⟨a, b, c, d, e, f⟩ m else run text n 34 ⟨a, b, c, d, e, f⟩ m := (step (pc := 33) (i := .lt 2 3 12) rfl n _ m).trans rfl
theorem s34 : run text (n + 1) 34 ⟨a, b, c, d, e, f⟩ m = run text n 35 ⟨a, b, c, d, e, f⟩ (write m (b + 96) c) := (step (pc := 34) (i := .store 1 2 96) rfl n _ m).trans rfl
theorem s35 : run text (n + 1) 35 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 35) (i := .exit) rfl n _ m).trans rfl
theorem s36 : run text (n + 1) 36 ⟨a, b, c, d, e, f⟩ m = run text n 37 ⟨a, b, c, d, e - f, f⟩ m := (step (pc := 36) (i := .sub 4 5) rfl n _ m).trans rfl
theorem s37 : run text (n + 1) 37 ⟨a, b, c, d, e, f⟩ m = run text n 38 ⟨a, b, c, d * e, e, f⟩ m := (step (pc := 37) (i := .mul 3 4) rfl n _ m).trans rfl
theorem s38 : run text (n + 1) 38 ⟨a, b, c, d, e, f⟩ m = run text n 39 ⟨a, b, c, d + 999999, e, f⟩ m := (step (pc := 38) (i := .addI 3 999999) rfl n _ m).trans rfl
theorem s39 : run text (n + 1) 39 ⟨a, b, c, d, e, f⟩ m = run text n 40 ⟨a, b, c, d / 1000000, e, f⟩ m := (step (pc := 39) (i := .divI 3 1000000) rfl n _ m).trans rfl
theorem s40 : run text (n + 1) 40 ⟨a, b, c, d, e, f⟩ m = if c < d then run text n 46 ⟨a, b, c, d, e, f⟩ m else run text n 41 ⟨a, b, c, d, e, f⟩ m := (step (pc := 40) (i := .lt 2 3 5) rfl n _ m).trans rfl
theorem s41 : run text (n + 1) 41 ⟨a, b, c, d, e, f⟩ m = run text n 42 ⟨a, b, c - d, d, e, f⟩ m := (step (pc := 41) (i := .sub 2 3) rfl n _ m).trans rfl
theorem s42 : run text (n + 1) 42 ⟨a, b, c, d, e, f⟩ m = run text n 43 ⟨a, b, c, d, e, f⟩ (write m (b + 96) c) := (step (pc := 42) (i := .store 1 2 96) rfl n _ m).trans rfl
theorem s43 : run text (n + 1) 43 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 43) (i := .exit) rfl n _ m).trans rfl
theorem s44 : run text (n + 1) 44 ⟨a, b, c, d, e, f⟩ m = run text n 45 ⟨1, b, c, d, e, f⟩ m := (step (pc := 44) (i := .movI 0 1) rfl n _ m).trans rfl
theorem s45 : run text (n + 1) 45 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 45) (i := .exit) rfl n _ m).trans rfl
theorem s46 : run text (n + 1) 46 ⟨a, b, c, d, e, f⟩ m = run text n 47 ⟨2, b, c, d, e, f⟩ m := (step (pc := 46) (i := .movI 0 2) rfl n _ m).trans rfl
theorem s47 : run text (n + 1) 47 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 47) (i := .exit) rfl n _ m).trans rfl
theorem s48 : run text (n + 1) 48 ⟨a, b, c, d, e, f⟩ m = run text n 49 ⟨6000, b, c, d, e, f⟩ m := (step (pc := 48) (i := .movI 0 6000) rfl n _ m).trans rfl
theorem s49 : run text (n + 1) 49 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 49) (i := .exit) rfl n _ m).trans rfl
theorem s50 : run text (n + 1) 50 ⟨a, b, c, d, e, f⟩ m = run text n 51 ⟨6001, b, c, d, e, f⟩ m := (step (pc := 50) (i := .movI 0 6001) rfl n _ m).trans rfl
theorem s51 : run text (n + 1) 51 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 51) (i := .exit) rfl n _ m).trans rfl
theorem s52 : run text (n + 1) 52 ⟨a, b, c, d, e, f⟩ m = run text n 53 ⟨6002, b, c, d, e, f⟩ m := (step (pc := 52) (i := .movI 0 6002) rfl n _ m).trans rfl
theorem s53 : run text (n + 1) 53 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 53) (i := .exit) rfl n _ m).trans rfl
theorem s54 : run text (n + 1) 54 ⟨a, b, c, d, e, f⟩ m = run text n 55 ⟨6003, b, c, d, e, f⟩ m := (step (pc := 54) (i := .movI 0 6003) rfl n _ m).trans rfl
theorem s55 : run text (n + 1) 55 ⟨a, b, c, d, e, f⟩ m = some (a, m) := (step (pc := 55) (i := .exit) rfl n _ m).trans rfl
end Steps

/-! ## What these bytes do, on every memory -/

abbrev word (m : Mem) (o : UInt64) : UInt64 := read m (BASE + o) 8

/-- One account that is not a copy, signs, can be written and is no program. It has 8 bytes of data and the program owns it. And there are 32 bytes of input. -/
def Shape (m : Mem) : Prop :=
  word m 0 = 1 ∧ read m (BASE + 8) 4 = 66047 ∧ word m 88 = 8 ∧ word m 10352 = 32 ∧
  word m 48 = word m 10392 ∧ word m 56 = word m 10400 ∧ word m 64 = word m 10408 ∧ word m 72 = word m 10416

instance (m : Mem) : Decidable (Shape m) := by unfold Shape; infer_instance

/-- The answer for four numbers, in the machine's own 64-bit arithmetic: a new value, or an error number. -/
def answer (had size x y : UInt64) : Except UInt64 UInt64 :=
  if size ≤ 0 then .error 6000
  else if size > 1000000000 then .error 6001
  else if x > 1000000000 then .error 6002
  else if y > 1000000000 then .error 6003
  else if y < x then
    let loss := (size * (x - y) + 999999) / 1000000
    if had < loss then .error 2 else .ok (had - loss)
  else
    let sum := had + size * (y - x) / 1000000
    if sum < size * (y - x) / 1000000 then .error 2 else .ok sum

theorem program_is (m : Mem) : execute elf m =
    if Shape m then
      match answer (word m 10360) (word m 10368) (word m 10376) (word m 10384) with
      | .ok v => some (0, write m (BASE + 96) v)
      | .error e => some (e, m)
    else some (1, m) := by
  have e : execute elf m = run text 56 0 ⟨0, BASE, 0, 0, 0, 0⟩ m := by unfold execute; rw [decoded, Option.bind_eq_bind, Option.bind_some]
  rw [e]
  simp only [s0, s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19, s20, s21, s22, s23, s24, s25, s26, s27, s28, s29, s30, s31, s32, s33, s34, s35, s36, s37, s38, s39, s40, s41, s42, s43, s44, s45, s46, s47, s48, s49, s50, s51, s52, s53, s54, s55]
  unfold Shape word
  by_cases h0 : read m (BASE + 0) 8 = 1 <;> simp only [h0, ite_true, ite_false, true_and, false_and]
  by_cases h1 : read m (BASE + 8) 4 = 66047 <;> simp only [h1, ite_true, ite_false, true_and, false_and]
  by_cases h2 : read m (BASE + 88) 8 = 8 <;> simp only [h2, ite_true, ite_false, true_and, false_and]
  by_cases h3 : read m (BASE + 10352) 8 = 32 <;> simp only [h3, ite_true, ite_false, true_and, false_and]
  by_cases h4 : read m (BASE + 48) 8 = read m (BASE + 10392) 8 <;> simp only [h4, ite_true, ite_false, true_and, false_and]
  by_cases h5 : read m (BASE + 56) 8 = read m (BASE + 10400) 8 <;> simp only [h5, ite_true, ite_false, true_and, false_and]
  by_cases h6 : read m (BASE + 64) 8 = read m (BASE + 10408) 8 <;> simp only [h6, ite_true, ite_false, true_and, false_and]
  by_cases h7 : read m (BASE + 72) 8 = read m (BASE + 10416) 8 <;> simp only [h7, ite_true, ite_false]
  generalize read m (BASE + 10360) 8 = had
  generalize read m (BASE + 10368) 8 = size
  generalize read m (BASE + 10376) 8 = x
  generalize read m (BASE + 10384) 8 = y
  unfold answer
  simp only [GT.gt]
  by_cases a : size ≤ 0 <;> simp only [a, ite_true, ite_false]
  by_cases b : 1000000000 < size <;> simp only [b, ite_true, ite_false]
  by_cases c : 1000000000 < x <;> simp only [c, ite_true, ite_false]
  by_cases d : 1000000000 < y <;> simp only [d, ite_true, ite_false]
  by_cases f : y < x <;> simp only [f, ite_true, ite_false]
  · by_cases g : had < (size * (x - y) + 999999) / 1000000 <;> simp only [g, ite_true, ite_false]
  · by_cases g : had + size * (y - x) / 1000000 < size * (y - x) / 1000000 <;> simp only [g, ite_true, ite_false]

/-! ## In whole numbers -/

/-- The numbers that the program takes. -/
def Takes (size x y : UInt64) : Prop := 0 < size.toNat ∧ size.toNat ≤ 1000000000 ∧ x.toNat ≤ 1000000000 ∧ y.toNat ≤ 1000000000

/-- What the position should have afterwards: what it had, and its size times the change of the index in atoms, always rounded down. -/
def should (had size x y : UInt64) : Int := had.toNat + (size.toNat : Int) * (y.toNat - x.toNat) / 1000000

theorem small (size g : UInt64) (hs : size.toNat ≤ 1000000000) (hg : g.toNat ≤ 1000000000) :
    (size * g).toNat = size.toNat * g.toNat ∧ size.toNat * g.toNat ≤ 1000000000000000000 := by
  have le : size.toNat * g.toNat ≤ 1000000000 * 1000000000 := Nat.mul_le_mul hs hg
  refine ⟨?_, by omega⟩
  rw [UInt64.toNat_mul, Nat.mod_eq_of_lt (by omega)]

/-- An answer is exactly the right whole number, and there is an answer exactly when the numbers are taken and the right number fits into 64 bits. -/
theorem answer_exactly (had size x y v : UInt64) :
    answer had size x y = .ok v ↔ Takes size x y ∧ (v.toNat : Int) = should had size x y := by
  have H := had.toNat_lt; have V := v.toNat_lt
  have z : (0 : UInt64).toNat = 0 := rfl
  have big : (1000000000 : UInt64).toNat = 1000000000 := rfl
  have mil : (1000000 : UInt64).toNat = 1000000 := rfl
  have nin : (999999 : UInt64).toNat = 999999 := rfl
  unfold answer Takes should
  simp only [GT.gt, UInt64.le_iff_toNat_le, UInt64.lt_iff_toNat_lt, z, big]
  by_cases a : size.toNat ≤ 0
  · simp only [a, ite_true, reduceCtorEq, false_iff]; omega
  by_cases b : 1000000000 < size.toNat
  · simp only [a, b, ite_true, ite_false, reduceCtorEq, false_iff]; omega
  by_cases c : 1000000000 < x.toNat
  · simp only [a, b, c, ite_true, ite_false, reduceCtorEq, false_iff]; omega
  by_cases d : 1000000000 < y.toNat
  · simp only [a, b, c, d, ite_true, ite_false, reduceCtorEq, false_iff]; omega
  simp only [a, b, c, d, ite_false]
  by_cases f : y.toNat < x.toNat
  · have g : (x - y).toNat = x.toNat - y.toNat := UInt64.toNat_sub_of_le x y (UInt64.le_iff_toNat_le.mpr (by omega))
    obtain ⟨p, q⟩ := small size (x - y) (by omega) (by omega)
    have l : ((size * (x - y) + 999999) / 1000000).toNat = (size.toNat * (x.toNat - y.toNat) + 999999) / 1000000 := by
      rw [UInt64.toNat_div, UInt64.toNat_add, p, g, nin, mil, Nat.mod_eq_of_lt (by rw [g] at q; omega)]
    have e : (size.toNat : Int) * (y.toNat - x.toNat) = -((size.toNat * (x.toNat - y.toNat) : Nat) : Int) := by
      rw [Int.natCast_mul, ← Int.mul_neg]; congr 1; omega
    simp only [f, ite_true, l, e]
    rw [g] at q
    generalize size.toNat * (x.toNat - y.toNat) = n at *
    by_cases h : had.toNat < (n + 999999) / 1000000
    · simp only [h, ite_true, reduceCtorEq, false_iff]; omega
    · have s : (had - (size * (x - y) + 999999) / 1000000).toNat = had.toNat - (n + 999999) / 1000000 := by
        rw [UInt64.toNat_sub_of_le _ _ (UInt64.le_iff_toNat_le.mpr (by omega)), l]
      simp only [h, ite_false, Except.ok.injEq, ← UInt64.toNat_inj, s]; omega
  · have g : (y - x).toNat = y.toNat - x.toNat := UInt64.toNat_sub_of_le y x (UInt64.le_iff_toNat_le.mpr (by omega))
    obtain ⟨p, q⟩ := small size (y - x) (by omega) (by omega)
    have l : (size * (y - x) / 1000000).toNat = size.toNat * (y.toNat - x.toNat) / 1000000 := by rw [UInt64.toNat_div, p, g, mil]
    have e : (size.toNat : Int) * (y.toNat - x.toNat) = ((size.toNat * (y.toNat - x.toNat) : Nat) : Int) := by
      rw [Int.natCast_mul]; congr 1; omega
    have s : (had + size * (y - x) / 1000000).toNat = (had.toNat + size.toNat * (y.toNat - x.toNat) / 1000000) % 2^64 := by rw [UInt64.toNat_add, l]
    simp only [f, ite_false, l, e, s]
    rw [g] at q
    generalize size.toNat * (y.toNat - x.toNat) = n at *
    by_cases h : (had.toNat + n / 1000000) % 2^64 < n / 1000000
    · simp only [h, ite_true, reduceCtorEq, false_iff]; omega
    · simp only [h, ite_false, Except.ok.injEq, ← UInt64.toNat_inj, s]; omega

theorem errors_are_not_zero (had size x y e : UInt64) (h : answer had size x y = .error e) : e ≠ 0 := by
  unfold answer at h
  intro z; subst z
  repeat' (first | (split at h) | (simp only [reduceCtorEq] at h) | (injection h with h; exact absurd h (by decide)))

/-- **Success means paid exactly.** The file returns 0 if and only if the input has the right shape, the numbers are taken, and the right whole number fits. Then that number
is in the account, and no other byte of the memory has changed. -/
theorem paid_exactly (m m' : Mem) : execute elf m = some (0, m') ↔
    Shape m ∧ Takes (word m 10368) (word m 10376) (word m 10384) ∧
    ∃ v : UInt64, (v.toNat : Int) = should (word m 10360) (word m 10368) (word m 10376) (word m 10384) ∧ m' = write m (BASE + 96) v := by
  rw [program_is]
  by_cases s : Shape m
  · simp only [s, ite_true, true_and]
    constructor
    · intro h
      split at h
      · rename_i v a
        obtain ⟨t, u⟩ := (answer_exactly _ _ _ _ _).mp a
        simp only [Option.some.injEq, Prod.mk.injEq, true_and] at h
        exact ⟨t, v, u, h.symm⟩
      · rename_i e a
        simp only [Option.some.injEq, Prod.mk.injEq] at h
        exact absurd h.1 (errors_are_not_zero _ _ _ _ _ a)
    · rintro ⟨t, v, u, w⟩
      rw [(answer_exactly _ _ _ _ _).mpr ⟨t, u⟩, w]
  · simp only [s, ite_false, false_and, iff_false, Option.some.injEq, Prod.mk.injEq, not_and]
    intro h; exact absurd h (by decide)

/-- And if it does not return 0, nothing was written. It always returns. -/
theorem refused_changes_nothing (m : Mem) : ∃ r m', execute elf m = some (r, m') ∧ (r ≠ 0 → m' = m) := by
  rw [program_is]
  by_cases s : Shape m <;> simp only [s, ite_true, ite_false]
  · split
    · exact ⟨_, _, rfl, fun h => absurd rfl h⟩
    · exact ⟨_, _, rfl, fun _ => rfl⟩
  · exact ⟨_, _, rfl, fun _ => rfl⟩

/-! ## Reading back what was written -/

theorem byte_back (m : Mem) (a v k : UInt64) (h : k < 8) : write m a v (a + k) = (v >>> (8 * k)).toUInt8 := by
  have e : a + k - a = k := by rw [UInt64.add_comm, UInt64.add_sub_cancel]
  unfold write; rw [e, ite_eq_left h]

theorem read_back (m : Mem) (a v : UInt64) : read (write m a v) a 8 = v := by
  have b (k : UInt64) (h : k < 8) := byte_back m a v k h
  have b0 := b 0 (by decide); rw [UInt64.add_zero] at b0
  simp only [read, UInt64.add_assoc, show (1 : UInt64) + 1 = 2 from rfl, show (2 : UInt64) + 1 = 3 from rfl, show (3 : UInt64) + 1 = 4 from rfl, 
    show (4 : UInt64) + 1 = 5 from rfl, show (5 : UInt64) + 1 = 6 from rfl, show (6 : UInt64) + 1 = 7 from rfl]
  rw [b0, b 1 (by decide), b 2 (by decide), b 3 (by decide), b 4 (by decide), b 5 (by decide), b 6 (by decide), b 7 (by decide)]
  have c (k : UInt64) (n : Nat) (h : (8 * k).toNat % 64 = n) : (v >>> (8 * k)).toUInt8.toUInt64.toNat = v.toNat / 2^n % 256 := by
    rw [UInt8.toNat_toUInt64, UInt64.toNat_toUInt8, UInt64.toNat_shiftRight, h, Nat.shiftRight_eq_div_pow]
  have c0 := c 0 0 rfl; revert c0; generalize (v >>> (8 * 0)).toUInt8.toUInt64 = d0; intro c0
  have c1 := c 1 8 rfl; revert c1; generalize (v >>> (8 * 1)).toUInt8.toUInt64 = d1; intro c1
  have c2 := c 2 16 rfl; revert c2; generalize (v >>> (8 * 2)).toUInt8.toUInt64 = d2; intro c2
  have c3 := c 3 24 rfl; revert c3; generalize (v >>> (8 * 3)).toUInt8.toUInt64 = d3; intro c3
  have c4 := c 4 32 rfl; revert c4; generalize (v >>> (8 * 4)).toUInt8.toUInt64 = d4; intro c4
  have c5 := c 5 40 rfl; revert c5; generalize (v >>> (8 * 5)).toUInt8.toUInt64 = d5; intro c5
  have c6 := c 6 48 rfl; revert c6; generalize (v >>> (8 * 6)).toUInt8.toUInt64 = d6; intro c6
  have c7 := c 7 56 rfl; revert c7; generalize (v >>> (8 * 7)).toUInt8.toUInt64 = d7; intro c7
  apply UInt64.toNat_inj.mp
  have V := v.toNat_lt
  simp only [UInt64.toNat_add, UInt64.toNat_mul, show (256 : UInt64).toNat = 256 from rfl, show (0 : UInt64).toNat = 0 from rfl]
  omega

/-! ## The model of M35 -/

seal read write execute

/-- Calls one after the other: each one succeeds, and its caller passes on what the last one left: the size, what the position has, and the index. At the end it has `v`. -/
def Follows (size : UInt64) : UInt64 → UInt64 → List Mem → UInt64 → Prop
  | had, _, [], v => v = had
  | had, x, m :: rest, v => word m 10368 = size ∧ word m 10360 = had ∧ word m 10376 = x ∧
      ∃ m', execute elf m = some (0, m') ∧ Follows size (word m' 96) (word m 10384) rest v

/-- The index of each call. Nothing is funding here. -/
def moments (ms : List Mem) : List (Int × Int) := ms.map fun m => (((word m 10384).toNat : Int), 0)
/-- The index after the last call. -/
def ends (x : UInt64) : List Mem → UInt64
  | [] => x
  | m :: rest => ends (word m 10384) rest

/-- **The bytes settle like the model.** Any number of calls gives exactly what `Crust.Schedules.run` computes, with a million index parts for an atom. -/
theorem calls_are_the_model (size : UInt64) (v : UInt64) : ∀ (ms : List Mem) (had x : UInt64), Follows size had x ms v →
    (v.toNat : Int) = (Schedules.run 1000000 ⟨size.toNat, x.toNat, 0, had.toNat⟩ (moments ms)).got := by
  intro ms
  induction ms with
  | nil => intro had x h; rw [show v = had from h]; rfl
  | cons m rest ih =>
    rintro had x ⟨hs, hh, hx, m', run, more⟩
    obtain ⟨_, _, w, hw, e⟩ := (paid_exactly m m').mp run
    have back : word m' 96 = w := by rw [e]; exact read_back m _ w
    have r := ih _ _ more
    rw [r, back, hw, hs, hh, hx]
    have up0 : Schedules.up (0 : Int) (size.toNat : Int) = 0 := by simp [Schedules.up]
    have one : Schedules.settle 1000000 ⟨size.toNat, x.toNat, 0, had.toNat⟩ (((word m 10384).toNat : Int), 0) =
        ⟨size.toNat, (word m 10384).toNat, 0, should had size x (word m 10384)⟩ := by
      simp [Schedules.settle, should, up0]
    show _ = (Schedules.run 1000000 (Schedules.settle 1000000 _ (((word m 10384).toNat : Int), 0)) (moments rest)).got
    rw [one]

theorem move_split (s a b c : Int) : s * (c - a) = s * (b - a) + s * (c - b) := by rw [← Int.mul_add]; congr 1; omega

/-- However often it is called, and at whatever indexes, a position never has more than its exact share, and loses less than one atom for each call. -/
theorem never_more (size v : UInt64) : ∀ (ms : List Mem) (had x : UInt64), Follows size had x ms v →
    1000000 * (v.toNat : Int) ≤ 1000000 * had.toNat + size.toNat * ((ends x ms).toNat - x.toNat) ∧
    1000000 * (had.toNat : Int) + size.toNat * ((ends x ms).toNat - x.toNat) ≤ 1000000 * v.toNat + 999999 * ms.length := by
  intro ms
  induction ms with
  | nil => intro had x h; rw [show v = had from h]; simp [ends]
  | cons m rest ih =>
    rintro had x ⟨hs, hh, hx, m', run, more⟩
    obtain ⟨_, _, w, hw, e⟩ := (paid_exactly m m').mp run
    have back : word m' 96 = w := by rw [e]; exact read_back m _ w
    have r := ih _ _ more
    rw [back] at r
    rw [hs, hh, hx] at hw
    have sp := move_split size.toNat x.toNat (word m 10384).toNat (ends (word m 10384) rest).toNat
    simp only [ends, List.length_cons, sp]
    unfold should at hw
    omega

/-- Somebody in a market: long (`1`) or short (`-1`), what they had, their own calls, and what they have at the end. -/
structure Seat where
  side : Int
  size : UInt64
  had : UInt64
  first : UInt64
  calls : List Mem
  has : UInt64

def sum (f : Seat → Int) : List Seat → Int
  | [] => 0
  | s :: rest => f s + sum f rest

/-- **No schedule makes money, for these bytes.** Longs and shorts are equally large. The index of a long goes `way` up and that of a short as far down, in as many calls of
the exact file as each of them likes. Then all together have no more than before. -/
theorem nobody_gains_together (way : Int) (all : List Seat) (even : sum (fun s => s.side * s.size.toNat) all = 0)
    (played : ∀ s ∈ all, Follows s.size s.had s.first s.calls s.has ∧ ((ends s.first s.calls).toNat : Int) - s.first.toNat = s.side * way) :
    sum (fun s => s.has.toNat) all ≤ sum (fun s => s.had.toNat) all := by
  have key : ∀ all : List Seat, (∀ s ∈ all, Follows s.size s.had s.first s.calls s.has ∧ ((ends s.first s.calls).toNat : Int) - s.first.toNat = s.side * way) →
      1000000 * sum (fun s => s.has.toNat) all ≤ 1000000 * sum (fun s => s.had.toNat) all + sum (fun s => s.side * s.size.toNat) all * way := by
    intro all
    induction all with
    | nil => intro _; simp [sum]
    | cons s rest ih =>
      intro played
      have r := ih fun q m => played q (List.mem_cons_of_mem _ m)
      obtain ⟨f, w⟩ := played s List.mem_cons_self
      have h := (never_more s.size s.has s.calls s.had s.first f).1
      rw [w, ← Int.mul_assoc, Int.mul_comm (s.size.toNat : Int) s.side] at h
      simp only [sum, Int.mul_add, Int.add_mul]
      omega
  have h := key all played
  rw [even, Int.zero_mul] at h
  omega

/-- It is not empty. Half a million index parts up, for size 5, are two and a half atoms. Two arrive: seven become nine. -/
def sample : Mem := fun a =>
  let o := (a - BASE).toNat
  if o = 0 then 1 else if o = 8 then 255 else if o = 9 then 1 else if o = 10 then 1 else if o = 88 then 8 else if o = 10352 then 32
  else if o = 10360 then 7 else if o = 10368 then 5 else if o = 10384 then 0x20 else if o = 10385 then 0xa1 else if o = 10386 then 7 else 0

theorem sample_is_paid : (execute elf sample).map (fun r => (r.1, word r.2 96)) = some (0, 9) := by decide +kernel

end Crust.Bytes

#print axioms Crust.Bytes.decoded
#print axioms Crust.Bytes.program_is
#print axioms Crust.Bytes.paid_exactly
#print axioms Crust.Bytes.refused_changes_nothing
#print axioms Crust.Bytes.calls_are_the_model
#print axioms Crust.Bytes.never_more
#print axioms Crust.Bytes.nobody_gains_together
#print axioms Crust.Bytes.sample_is_paid
