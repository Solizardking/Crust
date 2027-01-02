import Schedules
import Widths
/-!
The exact bytes of one program with full-width numbers, and what they do with every input.

`elf` is the whole file `settle_wide.so`. It is decoded here byte by byte and run by a small model of sBPF: that of M38, with ten registers, shifts and remainders.
Anything that this file does not use stops it.

1. `decoded`: these 1784 bytes are these 208 instructions.
2. `program_is`: what the file does on any memory at all, in the machine's own 64-bit arithmetic.
3. `gain_exactly`, `loss_exactly`: that arithmetic, in four pieces of 32 bits, is one whole number of up to 128 bits divided by 10^21 and rounded down.
4. `settled_exactly`: for every size and every two indexes of 64 bits, the account then holds the right signed number. There is no limit on them and no overflow.
   `signed_is_leans`: signed means what Lean's own `Int64` means.
5. `is_the_wide_way`: that number is the answer of `Crust.Widths.wide`, our Lean function for upstream's `wide_signed_mul_div_floor_from_k_pair` (M36, M37).
6. `calls_are_the_model`, `never_more`, `both_sides`: what follows for many calls, and for a long and a short.

What has to be believed: that this model of sBPF is right, that the runtime starts the text at its first instruction with the input where `Shape` says and the other registers at zero,
and that the memory it reads is there. `vm.py` compares that with a real virtual machine, on many calls and not on all.
-/
namespace Crust.Wide

def elf : List UInt8 := [
  127, 69, 76, 70, 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 247, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 64,
  0, 56, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 128, 6, 0, 0, 0, 0, 0, 0, 128, 6,
  0, 0, 0, 0, 0, 0, 8, 0, 0, 0, 0, 0, 0, 0, 121, 18, 0, 0, 0, 0, 0, 0, 85, 2, 202, 0, 1, 0, 0, 0, 97, 18, 8, 0, 0, 0, 0, 0, 85, 2, 200, 0, 255, 1, 1, 0, 121, 18, 88, 0,
  0, 0, 0, 0, 85, 2, 198, 0, 8, 0, 0, 0, 121, 18, 112, 40, 0, 0, 0, 0, 85, 2, 196, 0, 24, 0, 0, 0, 121, 18, 48, 0, 0, 0, 0, 0, 121, 19, 144, 40, 0, 0, 0, 0, 93, 50, 193,
  0, 0, 0, 0, 0, 121, 18, 56, 0, 0, 0, 0, 0, 121, 19, 152, 40, 0, 0, 0, 0, 93, 50, 190, 0, 0, 0, 0, 0, 121, 18, 64, 0, 0, 0, 0, 0, 121, 19, 160, 40, 0, 0, 0, 0, 93, 50,
  187, 0, 0, 0, 0, 0, 121, 18, 72, 0, 0, 0, 0, 0, 121, 19, 168, 40, 0, 0, 0, 0, 93, 50, 184, 0, 0, 0, 0, 0, 121, 18, 120, 40, 0, 0, 0, 0, 121, 19, 128, 40, 0, 0, 0, 0,
  121, 20, 136, 40, 0, 0, 0, 0, 85, 2, 3, 0, 0, 0, 0, 0, 183, 2, 0, 0, 0, 0, 0, 0, 123, 33, 96, 0, 0, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 173, 52, 81, 0, 0, 0, 0, 0, 31,
  52, 0, 0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 103, 3, 0, 0, 32, 0, 0, 0, 119, 3, 0, 0, 32, 0, 0, 0, 191, 69, 0, 0, 0, 0, 0, 0, 103, 5, 0, 0, 32, 0, 0, 0, 119, 5, 0,
  0, 32, 0, 0, 0, 47, 83, 0, 0, 0, 0, 0, 0, 191, 54, 0, 0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 119, 3, 0, 0, 32, 0, 0, 0, 191, 69, 0, 0, 0, 0, 0, 0, 103, 5, 0, 0, 32,
  0, 0, 0, 119, 5, 0, 0, 32, 0, 0, 0, 47, 83, 0, 0, 0, 0, 0, 0, 191, 103, 0, 0, 0, 0, 0, 0, 119, 7, 0, 0, 32, 0, 0, 0, 15, 115, 0, 0, 0, 0, 0, 0, 191, 56, 0, 0, 0, 0, 0,
  0, 191, 35, 0, 0, 0, 0, 0, 0, 103, 3, 0, 0, 32, 0, 0, 0, 119, 3, 0, 0, 32, 0, 0, 0, 191, 69, 0, 0, 0, 0, 0, 0, 119, 5, 0, 0, 32, 0, 0, 0, 47, 83, 0, 0, 0, 0, 0, 0,
  191, 135, 0, 0, 0, 0, 0, 0, 103, 7, 0, 0, 32, 0, 0, 0, 119, 7, 0, 0, 32, 0, 0, 0, 15, 115, 0, 0, 0, 0, 0, 0, 191, 57, 0, 0, 0, 0, 0, 0, 119, 2, 0, 0, 32, 0, 0, 0, 119,
  4, 0, 0, 32, 0, 0, 0, 47, 66, 0, 0, 0, 0, 0, 0, 119, 8, 0, 0, 32, 0, 0, 0, 15, 130, 0, 0, 0, 0, 0, 0, 191, 147, 0, 0, 0, 0, 0, 0, 119, 3, 0, 0, 32, 0, 0, 0, 15, 50, 0,
  0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 0, 202, 154, 59, 103, 3, 0, 0, 32, 0, 0, 0, 103, 9, 0, 0, 32, 0, 0, 0, 119, 9, 0, 0, 32, 0, 0, 0, 15, 147, 0,
  0, 0, 0, 0, 0, 191, 52, 0, 0, 0, 0, 0, 0, 191, 67, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 0, 202, 154, 59, 103, 3, 0, 0, 32, 0, 0, 0, 103, 6, 0, 0, 32, 0, 0, 0, 119, 6, 0, 0,
  32, 0, 0, 0, 15, 99, 0, 0, 0, 0, 0, 0, 191, 53, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 0, 202, 154, 59, 191, 35, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 64, 66, 15, 0, 103, 3, 0, 0,
  32, 0, 0, 0, 55, 4, 0, 0, 0, 202, 154, 59, 15, 67, 0, 0, 0, 0, 0, 0, 191, 54, 0, 0, 0, 0, 0, 0, 191, 99, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 64, 66, 15, 0, 103, 3, 0, 0,
  32, 0, 0, 0, 55, 5, 0, 0, 0, 202, 154, 59, 15, 83, 0, 0, 0, 0, 0, 0, 191, 52, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 64, 66, 15, 0, 103, 2, 0, 0, 32, 0, 0, 0, 55, 6, 0, 0, 64,
  66, 15, 0, 15, 98, 0, 0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 55, 3, 0, 0, 64, 66, 15, 0, 103, 3, 0, 0, 32, 0, 0, 0, 151, 2, 0, 0, 64, 66, 15, 0, 103, 2, 0, 0, 32,
  0, 0, 0, 55, 4, 0, 0, 64, 66, 15, 0, 15, 66, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 64, 66, 15, 0, 15, 35, 0, 0, 0, 0, 0, 0, 191, 53, 0, 0, 0, 0, 0, 0, 123, 81, 96, 0, 0, 0,
  0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 165, 2, 96, 0, 1, 0, 0, 0, 23, 2, 0, 0, 1, 0, 0, 0, 31, 67, 0, 0, 0, 0, 0, 0, 191, 52, 0, 0, 0, 0, 0, 0, 165, 4, 92, 0, 1, 0, 0, 0, 23,
  4, 0, 0, 1, 0, 0, 0, 191, 69, 0, 0, 0, 0, 0, 0, 191, 36, 0, 0, 0, 0, 0, 0, 103, 4, 0, 0, 32, 0, 0, 0, 119, 4, 0, 0, 32, 0, 0, 0, 191, 54, 0, 0, 0, 0, 0, 0, 103, 6, 0,
  0, 32, 0, 0, 0, 119, 6, 0, 0, 32, 0, 0, 0, 47, 100, 0, 0, 0, 0, 0, 0, 191, 87, 0, 0, 0, 0, 0, 0, 103, 7, 0, 0, 32, 0, 0, 0, 119, 7, 0, 0, 32, 0, 0, 0, 15, 116, 0, 0,
  0, 0, 0, 0, 191, 72, 0, 0, 0, 0, 0, 0, 191, 36, 0, 0, 0, 0, 0, 0, 119, 4, 0, 0, 32, 0, 0, 0, 191, 54, 0, 0, 0, 0, 0, 0, 103, 6, 0, 0, 32, 0, 0, 0, 119, 6, 0, 0, 32, 0,
  0, 0, 47, 100, 0, 0, 0, 0, 0, 0, 191, 135, 0, 0, 0, 0, 0, 0, 119, 7, 0, 0, 32, 0, 0, 0, 15, 116, 0, 0, 0, 0, 0, 0, 119, 5, 0, 0, 32, 0, 0, 0, 15, 84, 0, 0, 0, 0, 0, 0,
  191, 73, 0, 0, 0, 0, 0, 0, 191, 36, 0, 0, 0, 0, 0, 0, 103, 4, 0, 0, 32, 0, 0, 0, 119, 4, 0, 0, 32, 0, 0, 0, 191, 53, 0, 0, 0, 0, 0, 0, 119, 5, 0, 0, 32, 0, 0, 0, 47,
  84, 0, 0, 0, 0, 0, 0, 191, 150, 0, 0, 0, 0, 0, 0, 103, 6, 0, 0, 32, 0, 0, 0, 119, 6, 0, 0, 32, 0, 0, 0, 15, 100, 0, 0, 0, 0, 0, 0, 191, 71, 0, 0, 0, 0, 0, 0, 119, 2,
  0, 0, 32, 0, 0, 0, 119, 3, 0, 0, 32, 0, 0, 0, 47, 50, 0, 0, 0, 0, 0, 0, 119, 9, 0, 0, 32, 0, 0, 0, 15, 146, 0, 0, 0, 0, 0, 0, 191, 116, 0, 0, 0, 0, 0, 0, 119, 4, 0, 0,
  32, 0, 0, 0, 15, 66, 0, 0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 0, 202, 154, 59, 103, 3, 0, 0, 32, 0, 0, 0, 103, 7, 0, 0, 32, 0, 0, 0, 119, 7, 0, 0,
  32, 0, 0, 0, 15, 115, 0, 0, 0, 0, 0, 0, 191, 52, 0, 0, 0, 0, 0, 0, 191, 67, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0, 0, 202, 154, 59, 103, 3, 0, 0, 32, 0, 0, 0, 103, 8, 0, 0,
  32, 0, 0, 0, 119, 8, 0, 0, 32, 0, 0, 0, 15, 131, 0, 0, 0, 0, 0, 0, 191, 53, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 0, 202, 154, 59, 191, 35, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0,
  64, 66, 15, 0, 103, 3, 0, 0, 32, 0, 0, 0, 55, 4, 0, 0, 0, 202, 154, 59, 15, 67, 0, 0, 0, 0, 0, 0, 191, 54, 0, 0, 0, 0, 0, 0, 191, 99, 0, 0, 0, 0, 0, 0, 151, 3, 0, 0,
  64, 66, 15, 0, 103, 3, 0, 0, 32, 0, 0, 0, 55, 5, 0, 0, 0, 202, 154, 59, 15, 83, 0, 0, 0, 0, 0, 0, 191, 52, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 64, 66, 15, 0, 103, 2, 0, 0,
  32, 0, 0, 0, 55, 6, 0, 0, 64, 66, 15, 0, 15, 98, 0, 0, 0, 0, 0, 0, 191, 35, 0, 0, 0, 0, 0, 0, 55, 3, 0, 0, 64, 66, 15, 0, 103, 3, 0, 0, 32, 0, 0, 0, 151, 2, 0, 0, 64,
  66, 15, 0, 103, 2, 0, 0, 32, 0, 0, 0, 55, 4, 0, 0, 64, 66, 15, 0, 15, 66, 0, 0, 0, 0, 0, 0, 55, 2, 0, 0, 64, 66, 15, 0, 15, 35, 0, 0, 0, 0, 0, 0, 191, 53, 0, 0, 0, 0,
  0, 0, 183, 2, 0, 0, 255, 255, 255, 255, 31, 82, 0, 0, 0, 0, 0, 0, 123, 33, 96, 0, 0, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0, 183, 0, 0, 0, 1, 0, 0, 0, 149, 0, 0, 0, 0, 0,
  0, 0, 183, 0, 0, 0, 2, 0, 0, 0, 149, 0, 0, 0, 0, 0, 0, 0]

/-! ## Decoding -/

inductive Ins where
  | load (dst src : Nat) (off : UInt64)      -- 8 bytes
  | load4 (dst src : Nat) (off : UInt64)     -- 4 bytes
  | store (dst src : Nat) (off : UInt64)     -- 8 bytes
  | mov (dst src : Nat) | add (dst src : Nat) | sub (dst src : Nat) | mul (dst src : Nat)
  | movI (dst : Nat) (imm : UInt64) | subI (dst : Nat) (imm : UInt64) | divI (dst : Nat) (imm : UInt64) | modI (dst : Nat) (imm : UInt64)
  | shlI (dst : Nat) (imm : UInt64) | shrI (dst : Nat) (imm : UInt64)
  | neI (dst : Nat) (imm : UInt64) (skip : Nat) | ltI (dst : Nat) (imm : UInt64) (skip : Nat)
  | ne (dst src skip : Nat) | lt (dst src skip : Nat)
  | exit
  deriving DecidableEq, Repr

/-- One instruction: the code, two registers in one byte, two bytes of offset and four of number. A number below zero is only taken by `movI`, which fills the upper half with ones. -/
def decode : List UInt8 → Option Ins
  | [op, rg, o0, o1, i0, i1, i2, i3] =>
    let dst := rg.toNat % 16; let src := rg.toNat / 16
    let off := o0.toNat + 256 * o1.toNat
    let imm := i0.toNat + 256 * i1.toNat + 65536 * i2.toNat + 16777216 * i3.toNat
    if op = 0xb7 ∧ src = 0 ∧ off = 0 ∧ dst < 10 then some (.movI dst (UInt64.ofNat (if imm < 2147483648 then imm else 18446744069414584320 + imm)))
    else if off < 32768 ∧ imm < 2147483648 ∧ dst < 10 ∧ src < 10 then
      match op.toNat, src, off, imm with
      | 0x79, _, _, 0 => some (.load dst src (UInt64.ofNat off))
      | 0x61, _, _, 0 => some (.load4 dst src (UInt64.ofNat off))
      | 0x7b, _, _, 0 => some (.store dst src (UInt64.ofNat off))
      | 0xbf, _, 0, 0 => some (.mov dst src)
      | 0x0f, _, 0, 0 => some (.add dst src)
      | 0x1f, _, 0, 0 => some (.sub dst src)
      | 0x2f, _, 0, 0 => some (.mul dst src)
      | 0x17, 0, 0, _ => some (.subI dst (UInt64.ofNat imm))
      | 0x37, 0, 0, _ => if imm = 0 then none else some (.divI dst (UInt64.ofNat imm))
      | 0x97, 0, 0, _ => if imm = 0 then none else some (.modI dst (UInt64.ofNat imm))
      | 0x67, 0, 0, _ => if imm < 64 then some (.shlI dst (UInt64.ofNat imm)) else none
      | 0x77, 0, 0, _ => if imm < 64 then some (.shrI dst (UInt64.ofNat imm)) else none
      | 0x55, 0, _, _ => some (.neI dst (UInt64.ofNat imm) off)
      | 0xa5, 0, _, _ => some (.ltI dst (UInt64.ofNat imm) off)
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
  .load 2 1 0, .neI 2 1 202, .load4 2 1 8, .neI 2 66047 200, .load 2 1 88, .neI 2 8 198, .load 2 1 10352, .neI 2 24 196, .load 2 1 48, .load 3 1 10384, .ne 2 3 193,
  .load 2 1 56, .load 3 1 10392, .ne 2 3 190, .load 2 1 64, .load 3 1 10400, .ne 2 3 187, .load 2 1 72, .load 3 1 10408, .ne 2 3 184, .load 2 1 10360, .load 3 1 10368,
  .load 4 1 10376, .neI 2 0 3, .movI 2 0, .store 1 2 96, .exit, .lt 4 3 81, .sub 4 3, .mov 3 2, .shlI 3 32, .shrI 3 32, .mov 5 4, .shlI 5 32, .shrI 5 32, .mul 3 5,
  .mov 6 3, .mov 3 2, .shrI 3 32, .mov 5 4, .shlI 5 32, .shrI 5 32, .mul 3 5, .mov 7 6, .shrI 7 32, .add 3 7, .mov 8 3, .mov 3 2, .shlI 3 32, .shrI 3 32, .mov 5 4,
  .shrI 5 32, .mul 3 5, .mov 7 8, .shlI 7 32, .shrI 7 32, .add 3 7, .mov 9 3, .shrI 2 32, .shrI 4 32, .mul 2 4, .shrI 8 32, .add 2 8, .mov 3 9, .shrI 3 32, .add 2 3,
  .mov 3 2, .modI 3 1000000000, .shlI 3 32, .shlI 9 32, .shrI 9 32, .add 3 9, .mov 4 3, .mov 3 4, .modI 3 1000000000, .shlI 3 32, .shlI 6 32, .shrI 6 32, .add 3 6,
  .mov 5 3, .divI 2 1000000000, .mov 3 2, .modI 3 1000000, .shlI 3 32, .divI 4 1000000000, .add 3 4, .mov 6 3, .mov 3 6, .modI 3 1000000, .shlI 3 32, .divI 5 1000000000,
  .add 3 5, .mov 4 3, .divI 2 1000000, .shlI 2 32, .divI 6 1000000, .add 2 6, .mov 3 2, .divI 3 1000000, .shlI 3 32, .modI 2 1000000, .shlI 2 32, .divI 4 1000000,
  .add 2 4, .divI 2 1000000, .add 3 2, .mov 5 3, .store 1 5 96, .exit, .ltI 2 1 96, .subI 2 1, .sub 3 4, .mov 4 3, .ltI 4 1 92, .subI 4 1, .mov 5 4, .mov 4 2,
  .shlI 4 32, .shrI 4 32, .mov 6 3, .shlI 6 32, .shrI 6 32, .mul 4 6, .mov 7 5, .shlI 7 32, .shrI 7 32, .add 4 7, .mov 8 4, .mov 4 2, .shrI 4 32, .mov 6 3, .shlI 6 32,
  .shrI 6 32, .mul 4 6, .mov 7 8, .shrI 7 32, .add 4 7, .shrI 5 32, .add 4 5, .mov 9 4, .mov 4 2, .shlI 4 32, .shrI 4 32, .mov 5 3, .shrI 5 32, .mul 4 5, .mov 6 9,
  .shlI 6 32, .shrI 6 32, .add 4 6, .mov 7 4, .shrI 2 32, .shrI 3 32, .mul 2 3, .shrI 9 32, .add 2 9, .mov 4 7, .shrI 4 32, .add 2 4, .mov 3 2, .modI 3 1000000000,
  .shlI 3 32, .shlI 7 32, .shrI 7 32, .add 3 7, .mov 4 3, .mov 3 4, .modI 3 1000000000, .shlI 3 32, .shlI 8 32, .shrI 8 32, .add 3 8, .mov 5 3, .divI 2 1000000000,
  .mov 3 2, .modI 3 1000000, .shlI 3 32, .divI 4 1000000000, .add 3 4, .mov 6 3, .mov 3 6, .modI 3 1000000, .shlI 3 32, .divI 5 1000000000, .add 3 5, .mov 4 3,
  .divI 2 1000000, .shlI 2 32, .divI 6 1000000, .add 2 6, .mov 3 2, .divI 3 1000000, .shlI 3 32, .modI 2 1000000, .shlI 2 32, .divI 4 1000000, .add 2 4, .divI 2 1000000,
  .add 3 2, .mov 5 3, .movI 2 18446744073709551615, .sub 2 5, .store 1 2 96, .exit, .movI 0 1, .exit, .movI 0 2, .exit]

theorem decoded : decodeAll 208 (elf.drop 120) = some text := by decide +kernel

/-! ## Running -/

abbrev Mem := UInt64 → UInt8

def read (m : Mem) (at_ : UInt64) : Nat → UInt64
  | 0 => 0
  | n + 1 => (m at_).toUInt64 + 256 * read m (at_ + 1) n

def write (m : Mem) (at_ v : UInt64) : Mem := fun a =>
  if a - at_ < 8 then (v >>> (8 * (a - at_))).toUInt8 else m a

structure Regs where
  (r0 r1 r2 r3 r4 r5 r6 r7 r8 r9 : UInt64)

def Regs.get (r : Regs) : Nat → Option UInt64
  | 0 => some r.r0 | 1 => some r.r1 | 2 => some r.r2 | 3 => some r.r3 | 4 => some r.r4
  | 5 => some r.r5 | 6 => some r.r6 | 7 => some r.r7 | 8 => some r.r8 | 9 => some r.r9 | _ => none
/-- Register 1 keeps the place of the input in this file. Writing to it stops the program. -/
def Regs.set (r : Regs) (v : UInt64) : Nat → Option Regs
  | 0 => some { r with r0 := v } | 2 => some { r with r2 := v } | 3 => some { r with r3 := v } | 4 => some { r with r4 := v }
  | 5 => some { r with r5 := v } | 6 => some { r with r6 := v } | 7 => some { r with r7 := v } | 8 => some { r with r8 := v } | 9 => some { r with r9 := v } | _ => none

/-- One instruction at `pc`, and then `go` with the next place, the registers and the memory. -/
def one (go : Nat → Regs → Mem → Option (UInt64 × Mem)) (pc : Nat) (r : Regs) (m : Mem) : Ins → Option (UInt64 × Mem)
  | .load d s o => (r.get s).bind fun a => (r.set (read m (a + o) 8) d).bind fun r => go (pc + 1) r m
  | .load4 d s o => (r.get s).bind fun a => (r.set (read m (a + o) 4) d).bind fun r => go (pc + 1) r m
  | .store d s o => (r.get d).bind fun a => (r.get s).bind fun v => go (pc + 1) r (write m (a + o) v)
  | .mov d s => (r.get s).bind fun b => (r.set b d).bind fun r => go (pc + 1) r m
  | .add d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a + b) d).bind fun r => go (pc + 1) r m
  | .sub d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a - b) d).bind fun r => go (pc + 1) r m
  | .mul d s => (r.get d).bind fun a => (r.get s).bind fun b => (r.set (a * b) d).bind fun r => go (pc + 1) r m
  | .movI d v => (r.set v d).bind fun r => go (pc + 1) r m
  | .subI d v => (r.get d).bind fun a => (r.set (a - v) d).bind fun r => go (pc + 1) r m
  | .divI d v => (r.get d).bind fun a => (r.set (a / v) d).bind fun r => go (pc + 1) r m
  | .modI d v => (r.get d).bind fun a => (r.set (a % v) d).bind fun r => go (pc + 1) r m
  | .shlI d v => (r.get d).bind fun a => (r.set (a <<< v) d).bind fun r => go (pc + 1) r m
  | .shrI d v => (r.get d).bind fun a => (r.set (a >>> v) d).bind fun r => go (pc + 1) r m
  | .neI d v k => (r.get d).bind fun a => if a = v then go (pc + 1) r m else go (pc + 1 + k) r m
  | .ltI d v k => (r.get d).bind fun a => if a < v then go (pc + 1 + k) r m else go (pc + 1) r m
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
  run (← decodeAll 208 (file.drop 120)) 208 0 ⟨0, BASE, 0, 0, 0, 0, 0, 0, 0, 0⟩ m

section Steps
/-! One line for each of the 208 instructions: what it does to any registers and any memory. All by definition. -/
variable (n : Nat) (a b c d e f g h i j : UInt64) (m : Mem)
theorem s0 : run text (n + 1) 0 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 1 ⟨a, b, read m (b + 0) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 0) (i := .load 2 1 0) rfl n _ m).trans rfl
theorem s1 : run text (n + 1) 1 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = 1 then run text n 2 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 1) (i := .neI 2 1 202) rfl n _ m).trans rfl
theorem s2 : run text (n + 1) 2 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 3 ⟨a, b, read m (b + 8) 4, d, e, f, g, h, i, j⟩ m := (step (pc := 2) (i := .load4 2 1 8) rfl n _ m).trans rfl
theorem s3 : run text (n + 1) 3 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = 66047 then run text n 4 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 3) (i := .neI 2 66047 200) rfl n _ m).trans rfl
theorem s4 : run text (n + 1) 4 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 5 ⟨a, b, read m (b + 88) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 4) (i := .load 2 1 88) rfl n _ m).trans rfl
theorem s5 : run text (n + 1) 5 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = 8 then run text n 6 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 5) (i := .neI 2 8 198) rfl n _ m).trans rfl
theorem s6 : run text (n + 1) 6 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 7 ⟨a, b, read m (b + 10352) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 6) (i := .load 2 1 10352) rfl n _ m).trans rfl
theorem s7 : run text (n + 1) 7 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = 24 then run text n 8 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 7) (i := .neI 2 24 196) rfl n _ m).trans rfl
theorem s8 : run text (n + 1) 8 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 9 ⟨a, b, read m (b + 48) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 8) (i := .load 2 1 48) rfl n _ m).trans rfl
theorem s9 : run text (n + 1) 9 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 10 ⟨a, b, c, read m (b + 10384) 8, e, f, g, h, i, j⟩ m := (step (pc := 9) (i := .load 3 1 10384) rfl n _ m).trans rfl
theorem s10 : run text (n + 1) 10 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = d then run text n 11 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 10) (i := .ne 2 3 193) rfl n _ m).trans rfl
theorem s11 : run text (n + 1) 11 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 12 ⟨a, b, read m (b + 56) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 11) (i := .load 2 1 56) rfl n _ m).trans rfl
theorem s12 : run text (n + 1) 12 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 13 ⟨a, b, c, read m (b + 10392) 8, e, f, g, h, i, j⟩ m := (step (pc := 12) (i := .load 3 1 10392) rfl n _ m).trans rfl
theorem s13 : run text (n + 1) 13 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = d then run text n 14 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 13) (i := .ne 2 3 190) rfl n _ m).trans rfl
theorem s14 : run text (n + 1) 14 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 15 ⟨a, b, read m (b + 64) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 14) (i := .load 2 1 64) rfl n _ m).trans rfl
theorem s15 : run text (n + 1) 15 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 16 ⟨a, b, c, read m (b + 10400) 8, e, f, g, h, i, j⟩ m := (step (pc := 15) (i := .load 3 1 10400) rfl n _ m).trans rfl
theorem s16 : run text (n + 1) 16 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = d then run text n 17 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 16) (i := .ne 2 3 187) rfl n _ m).trans rfl
theorem s17 : run text (n + 1) 17 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 18 ⟨a, b, read m (b + 72) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 17) (i := .load 2 1 72) rfl n _ m).trans rfl
theorem s18 : run text (n + 1) 18 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 19 ⟨a, b, c, read m (b + 10408) 8, e, f, g, h, i, j⟩ m := (step (pc := 18) (i := .load 3 1 10408) rfl n _ m).trans rfl
theorem s19 : run text (n + 1) 19 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = d then run text n 20 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 19) (i := .ne 2 3 184) rfl n _ m).trans rfl
theorem s20 : run text (n + 1) 20 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 21 ⟨a, b, read m (b + 10360) 8, d, e, f, g, h, i, j⟩ m := (step (pc := 20) (i := .load 2 1 10360) rfl n _ m).trans rfl
theorem s21 : run text (n + 1) 21 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 22 ⟨a, b, c, read m (b + 10368) 8, e, f, g, h, i, j⟩ m := (step (pc := 21) (i := .load 3 1 10368) rfl n _ m).trans rfl
theorem s22 : run text (n + 1) 22 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 23 ⟨a, b, c, d, read m (b + 10376) 8, f, g, h, i, j⟩ m := (step (pc := 22) (i := .load 4 1 10376) rfl n _ m).trans rfl
theorem s23 : run text (n + 1) 23 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c = 0 then run text n 24 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 27 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 23) (i := .neI 2 0 3) rfl n _ m).trans rfl
theorem s24 : run text (n + 1) 24 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 25 ⟨a, b, 0, d, e, f, g, h, i, j⟩ m := (step (pc := 24) (i := .movI 2 0) rfl n _ m).trans rfl
theorem s25 : run text (n + 1) 25 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 26 ⟨a, b, c, d, e, f, g, h, i, j⟩ (write m (b + 96) c) := (step (pc := 25) (i := .store 1 2 96) rfl n _ m).trans rfl
theorem s26 : run text (n + 1) 26 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, m) := (step (pc := 26) (i := .exit) rfl n _ m).trans rfl
theorem s27 : run text (n + 1) 27 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if e < d then run text n 109 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 28 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 27) (i := .lt 4 3 81) rfl n _ m).trans rfl
theorem s28 : run text (n + 1) 28 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 29 ⟨a, b, c, d, e - d, f, g, h, i, j⟩ m := (step (pc := 28) (i := .sub 4 3) rfl n _ m).trans rfl
theorem s29 : run text (n + 1) 29 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 30 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 29) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s30 : run text (n + 1) 30 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 31 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 30) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s31 : run text (n + 1) 31 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 32 ⟨a, b, c, d >>> 32, e, f, g, h, i, j⟩ m := (step (pc := 31) (i := .shrI 3 32) rfl n _ m).trans rfl
theorem s32 : run text (n + 1) 32 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 33 ⟨a, b, c, d, e, e, g, h, i, j⟩ m := (step (pc := 32) (i := .mov 5 4) rfl n _ m).trans rfl
theorem s33 : run text (n + 1) 33 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 34 ⟨a, b, c, d, e, f <<< 32, g, h, i, j⟩ m := (step (pc := 33) (i := .shlI 5 32) rfl n _ m).trans rfl
theorem s34 : run text (n + 1) 34 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 35 ⟨a, b, c, d, e, f >>> 32, g, h, i, j⟩ m := (step (pc := 34) (i := .shrI 5 32) rfl n _ m).trans rfl
theorem s35 : run text (n + 1) 35 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 36 ⟨a, b, c, d * f, e, f, g, h, i, j⟩ m := (step (pc := 35) (i := .mul 3 5) rfl n _ m).trans rfl
theorem s36 : run text (n + 1) 36 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 37 ⟨a, b, c, d, e, f, d, h, i, j⟩ m := (step (pc := 36) (i := .mov 6 3) rfl n _ m).trans rfl
theorem s37 : run text (n + 1) 37 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 38 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 37) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s38 : run text (n + 1) 38 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 39 ⟨a, b, c, d >>> 32, e, f, g, h, i, j⟩ m := (step (pc := 38) (i := .shrI 3 32) rfl n _ m).trans rfl
theorem s39 : run text (n + 1) 39 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 40 ⟨a, b, c, d, e, e, g, h, i, j⟩ m := (step (pc := 39) (i := .mov 5 4) rfl n _ m).trans rfl
theorem s40 : run text (n + 1) 40 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 41 ⟨a, b, c, d, e, f <<< 32, g, h, i, j⟩ m := (step (pc := 40) (i := .shlI 5 32) rfl n _ m).trans rfl
theorem s41 : run text (n + 1) 41 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 42 ⟨a, b, c, d, e, f >>> 32, g, h, i, j⟩ m := (step (pc := 41) (i := .shrI 5 32) rfl n _ m).trans rfl
theorem s42 : run text (n + 1) 42 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 43 ⟨a, b, c, d * f, e, f, g, h, i, j⟩ m := (step (pc := 42) (i := .mul 3 5) rfl n _ m).trans rfl
theorem s43 : run text (n + 1) 43 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 44 ⟨a, b, c, d, e, f, g, g, i, j⟩ m := (step (pc := 43) (i := .mov 7 6) rfl n _ m).trans rfl
theorem s44 : run text (n + 1) 44 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 45 ⟨a, b, c, d, e, f, g, h >>> 32, i, j⟩ m := (step (pc := 44) (i := .shrI 7 32) rfl n _ m).trans rfl
theorem s45 : run text (n + 1) 45 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 46 ⟨a, b, c, d + h, e, f, g, h, i, j⟩ m := (step (pc := 45) (i := .add 3 7) rfl n _ m).trans rfl
theorem s46 : run text (n + 1) 46 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 47 ⟨a, b, c, d, e, f, g, h, d, j⟩ m := (step (pc := 46) (i := .mov 8 3) rfl n _ m).trans rfl
theorem s47 : run text (n + 1) 47 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 48 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 47) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s48 : run text (n + 1) 48 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 49 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 48) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s49 : run text (n + 1) 49 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 50 ⟨a, b, c, d >>> 32, e, f, g, h, i, j⟩ m := (step (pc := 49) (i := .shrI 3 32) rfl n _ m).trans rfl
theorem s50 : run text (n + 1) 50 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 51 ⟨a, b, c, d, e, e, g, h, i, j⟩ m := (step (pc := 50) (i := .mov 5 4) rfl n _ m).trans rfl
theorem s51 : run text (n + 1) 51 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 52 ⟨a, b, c, d, e, f >>> 32, g, h, i, j⟩ m := (step (pc := 51) (i := .shrI 5 32) rfl n _ m).trans rfl
theorem s52 : run text (n + 1) 52 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 53 ⟨a, b, c, d * f, e, f, g, h, i, j⟩ m := (step (pc := 52) (i := .mul 3 5) rfl n _ m).trans rfl
theorem s53 : run text (n + 1) 53 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 54 ⟨a, b, c, d, e, f, g, i, i, j⟩ m := (step (pc := 53) (i := .mov 7 8) rfl n _ m).trans rfl
theorem s54 : run text (n + 1) 54 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 55 ⟨a, b, c, d, e, f, g, h <<< 32, i, j⟩ m := (step (pc := 54) (i := .shlI 7 32) rfl n _ m).trans rfl
theorem s55 : run text (n + 1) 55 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 56 ⟨a, b, c, d, e, f, g, h >>> 32, i, j⟩ m := (step (pc := 55) (i := .shrI 7 32) rfl n _ m).trans rfl
theorem s56 : run text (n + 1) 56 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 57 ⟨a, b, c, d + h, e, f, g, h, i, j⟩ m := (step (pc := 56) (i := .add 3 7) rfl n _ m).trans rfl
theorem s57 : run text (n + 1) 57 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 58 ⟨a, b, c, d, e, f, g, h, i, d⟩ m := (step (pc := 57) (i := .mov 9 3) rfl n _ m).trans rfl
theorem s58 : run text (n + 1) 58 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 59 ⟨a, b, c >>> 32, d, e, f, g, h, i, j⟩ m := (step (pc := 58) (i := .shrI 2 32) rfl n _ m).trans rfl
theorem s59 : run text (n + 1) 59 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 60 ⟨a, b, c, d, e >>> 32, f, g, h, i, j⟩ m := (step (pc := 59) (i := .shrI 4 32) rfl n _ m).trans rfl
theorem s60 : run text (n + 1) 60 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 61 ⟨a, b, c * e, d, e, f, g, h, i, j⟩ m := (step (pc := 60) (i := .mul 2 4) rfl n _ m).trans rfl
theorem s61 : run text (n + 1) 61 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 62 ⟨a, b, c, d, e, f, g, h, i >>> 32, j⟩ m := (step (pc := 61) (i := .shrI 8 32) rfl n _ m).trans rfl
theorem s62 : run text (n + 1) 62 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 63 ⟨a, b, c + i, d, e, f, g, h, i, j⟩ m := (step (pc := 62) (i := .add 2 8) rfl n _ m).trans rfl
theorem s63 : run text (n + 1) 63 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 64 ⟨a, b, c, j, e, f, g, h, i, j⟩ m := (step (pc := 63) (i := .mov 3 9) rfl n _ m).trans rfl
theorem s64 : run text (n + 1) 64 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 65 ⟨a, b, c, d >>> 32, e, f, g, h, i, j⟩ m := (step (pc := 64) (i := .shrI 3 32) rfl n _ m).trans rfl
theorem s65 : run text (n + 1) 65 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 66 ⟨a, b, c + d, d, e, f, g, h, i, j⟩ m := (step (pc := 65) (i := .add 2 3) rfl n _ m).trans rfl
theorem s66 : run text (n + 1) 66 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 67 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 66) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s67 : run text (n + 1) 67 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 68 ⟨a, b, c, d % 1000000000, e, f, g, h, i, j⟩ m := (step (pc := 67) (i := .modI 3 1000000000) rfl n _ m).trans rfl
theorem s68 : run text (n + 1) 68 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 69 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 68) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s69 : run text (n + 1) 69 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 70 ⟨a, b, c, d, e, f, g, h, i, j <<< 32⟩ m := (step (pc := 69) (i := .shlI 9 32) rfl n _ m).trans rfl
theorem s70 : run text (n + 1) 70 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 71 ⟨a, b, c, d, e, f, g, h, i, j >>> 32⟩ m := (step (pc := 70) (i := .shrI 9 32) rfl n _ m).trans rfl
theorem s71 : run text (n + 1) 71 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 72 ⟨a, b, c, d + j, e, f, g, h, i, j⟩ m := (step (pc := 71) (i := .add 3 9) rfl n _ m).trans rfl
theorem s72 : run text (n + 1) 72 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 73 ⟨a, b, c, d, d, f, g, h, i, j⟩ m := (step (pc := 72) (i := .mov 4 3) rfl n _ m).trans rfl
theorem s73 : run text (n + 1) 73 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 74 ⟨a, b, c, e, e, f, g, h, i, j⟩ m := (step (pc := 73) (i := .mov 3 4) rfl n _ m).trans rfl
theorem s74 : run text (n + 1) 74 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 75 ⟨a, b, c, d % 1000000000, e, f, g, h, i, j⟩ m := (step (pc := 74) (i := .modI 3 1000000000) rfl n _ m).trans rfl
theorem s75 : run text (n + 1) 75 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 76 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 75) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s76 : run text (n + 1) 76 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 77 ⟨a, b, c, d, e, f, g <<< 32, h, i, j⟩ m := (step (pc := 76) (i := .shlI 6 32) rfl n _ m).trans rfl
theorem s77 : run text (n + 1) 77 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 78 ⟨a, b, c, d, e, f, g >>> 32, h, i, j⟩ m := (step (pc := 77) (i := .shrI 6 32) rfl n _ m).trans rfl
theorem s78 : run text (n + 1) 78 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 79 ⟨a, b, c, d + g, e, f, g, h, i, j⟩ m := (step (pc := 78) (i := .add 3 6) rfl n _ m).trans rfl
theorem s79 : run text (n + 1) 79 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 80 ⟨a, b, c, d, e, d, g, h, i, j⟩ m := (step (pc := 79) (i := .mov 5 3) rfl n _ m).trans rfl
theorem s80 : run text (n + 1) 80 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 81 ⟨a, b, c / 1000000000, d, e, f, g, h, i, j⟩ m := (step (pc := 80) (i := .divI 2 1000000000) rfl n _ m).trans rfl
theorem s81 : run text (n + 1) 81 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 82 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 81) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s82 : run text (n + 1) 82 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 83 ⟨a, b, c, d % 1000000, e, f, g, h, i, j⟩ m := (step (pc := 82) (i := .modI 3 1000000) rfl n _ m).trans rfl
theorem s83 : run text (n + 1) 83 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 84 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 83) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s84 : run text (n + 1) 84 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 85 ⟨a, b, c, d, e / 1000000000, f, g, h, i, j⟩ m := (step (pc := 84) (i := .divI 4 1000000000) rfl n _ m).trans rfl
theorem s85 : run text (n + 1) 85 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 86 ⟨a, b, c, d + e, e, f, g, h, i, j⟩ m := (step (pc := 85) (i := .add 3 4) rfl n _ m).trans rfl
theorem s86 : run text (n + 1) 86 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 87 ⟨a, b, c, d, e, f, d, h, i, j⟩ m := (step (pc := 86) (i := .mov 6 3) rfl n _ m).trans rfl
theorem s87 : run text (n + 1) 87 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 88 ⟨a, b, c, g, e, f, g, h, i, j⟩ m := (step (pc := 87) (i := .mov 3 6) rfl n _ m).trans rfl
theorem s88 : run text (n + 1) 88 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 89 ⟨a, b, c, d % 1000000, e, f, g, h, i, j⟩ m := (step (pc := 88) (i := .modI 3 1000000) rfl n _ m).trans rfl
theorem s89 : run text (n + 1) 89 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 90 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 89) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s90 : run text (n + 1) 90 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 91 ⟨a, b, c, d, e, f / 1000000000, g, h, i, j⟩ m := (step (pc := 90) (i := .divI 5 1000000000) rfl n _ m).trans rfl
theorem s91 : run text (n + 1) 91 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 92 ⟨a, b, c, d + f, e, f, g, h, i, j⟩ m := (step (pc := 91) (i := .add 3 5) rfl n _ m).trans rfl
theorem s92 : run text (n + 1) 92 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 93 ⟨a, b, c, d, d, f, g, h, i, j⟩ m := (step (pc := 92) (i := .mov 4 3) rfl n _ m).trans rfl
theorem s93 : run text (n + 1) 93 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 94 ⟨a, b, c / 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 93) (i := .divI 2 1000000) rfl n _ m).trans rfl
theorem s94 : run text (n + 1) 94 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 95 ⟨a, b, c <<< 32, d, e, f, g, h, i, j⟩ m := (step (pc := 94) (i := .shlI 2 32) rfl n _ m).trans rfl
theorem s95 : run text (n + 1) 95 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 96 ⟨a, b, c, d, e, f, g / 1000000, h, i, j⟩ m := (step (pc := 95) (i := .divI 6 1000000) rfl n _ m).trans rfl
theorem s96 : run text (n + 1) 96 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 97 ⟨a, b, c + g, d, e, f, g, h, i, j⟩ m := (step (pc := 96) (i := .add 2 6) rfl n _ m).trans rfl
theorem s97 : run text (n + 1) 97 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 98 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 97) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s98 : run text (n + 1) 98 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 99 ⟨a, b, c, d / 1000000, e, f, g, h, i, j⟩ m := (step (pc := 98) (i := .divI 3 1000000) rfl n _ m).trans rfl
theorem s99 : run text (n + 1) 99 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 100 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 99) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s100 : run text (n + 1) 100 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 101 ⟨a, b, c % 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 100) (i := .modI 2 1000000) rfl n _ m).trans rfl
theorem s101 : run text (n + 1) 101 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 102 ⟨a, b, c <<< 32, d, e, f, g, h, i, j⟩ m := (step (pc := 101) (i := .shlI 2 32) rfl n _ m).trans rfl
theorem s102 : run text (n + 1) 102 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 103 ⟨a, b, c, d, e / 1000000, f, g, h, i, j⟩ m := (step (pc := 102) (i := .divI 4 1000000) rfl n _ m).trans rfl
theorem s103 : run text (n + 1) 103 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 104 ⟨a, b, c + e, d, e, f, g, h, i, j⟩ m := (step (pc := 103) (i := .add 2 4) rfl n _ m).trans rfl
theorem s104 : run text (n + 1) 104 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 105 ⟨a, b, c / 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 104) (i := .divI 2 1000000) rfl n _ m).trans rfl
theorem s105 : run text (n + 1) 105 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 106 ⟨a, b, c, d + c, e, f, g, h, i, j⟩ m := (step (pc := 105) (i := .add 3 2) rfl n _ m).trans rfl
theorem s106 : run text (n + 1) 106 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 107 ⟨a, b, c, d, e, d, g, h, i, j⟩ m := (step (pc := 106) (i := .mov 5 3) rfl n _ m).trans rfl
theorem s107 : run text (n + 1) 107 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 108 ⟨a, b, c, d, e, f, g, h, i, j⟩ (write m (b + 96) f) := (step (pc := 107) (i := .store 1 5 96) rfl n _ m).trans rfl
theorem s108 : run text (n + 1) 108 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, m) := (step (pc := 108) (i := .exit) rfl n _ m).trans rfl
theorem s109 : run text (n + 1) 109 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if c < 1 then run text n 206 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 110 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 109) (i := .ltI 2 1 96) rfl n _ m).trans rfl
theorem s110 : run text (n + 1) 110 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 111 ⟨a, b, c - 1, d, e, f, g, h, i, j⟩ m := (step (pc := 110) (i := .subI 2 1) rfl n _ m).trans rfl
theorem s111 : run text (n + 1) 111 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 112 ⟨a, b, c, d - e, e, f, g, h, i, j⟩ m := (step (pc := 111) (i := .sub 3 4) rfl n _ m).trans rfl
theorem s112 : run text (n + 1) 112 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 113 ⟨a, b, c, d, d, f, g, h, i, j⟩ m := (step (pc := 112) (i := .mov 4 3) rfl n _ m).trans rfl
theorem s113 : run text (n + 1) 113 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = if e < 1 then run text n 206 ⟨a, b, c, d, e, f, g, h, i, j⟩ m else run text n 114 ⟨a, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 113) (i := .ltI 4 1 92) rfl n _ m).trans rfl
theorem s114 : run text (n + 1) 114 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 115 ⟨a, b, c, d, e - 1, f, g, h, i, j⟩ m := (step (pc := 114) (i := .subI 4 1) rfl n _ m).trans rfl
theorem s115 : run text (n + 1) 115 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 116 ⟨a, b, c, d, e, e, g, h, i, j⟩ m := (step (pc := 115) (i := .mov 5 4) rfl n _ m).trans rfl
theorem s116 : run text (n + 1) 116 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 117 ⟨a, b, c, d, c, f, g, h, i, j⟩ m := (step (pc := 116) (i := .mov 4 2) rfl n _ m).trans rfl
theorem s117 : run text (n + 1) 117 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 118 ⟨a, b, c, d, e <<< 32, f, g, h, i, j⟩ m := (step (pc := 117) (i := .shlI 4 32) rfl n _ m).trans rfl
theorem s118 : run text (n + 1) 118 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 119 ⟨a, b, c, d, e >>> 32, f, g, h, i, j⟩ m := (step (pc := 118) (i := .shrI 4 32) rfl n _ m).trans rfl
theorem s119 : run text (n + 1) 119 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 120 ⟨a, b, c, d, e, f, d, h, i, j⟩ m := (step (pc := 119) (i := .mov 6 3) rfl n _ m).trans rfl
theorem s120 : run text (n + 1) 120 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 121 ⟨a, b, c, d, e, f, g <<< 32, h, i, j⟩ m := (step (pc := 120) (i := .shlI 6 32) rfl n _ m).trans rfl
theorem s121 : run text (n + 1) 121 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 122 ⟨a, b, c, d, e, f, g >>> 32, h, i, j⟩ m := (step (pc := 121) (i := .shrI 6 32) rfl n _ m).trans rfl
theorem s122 : run text (n + 1) 122 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 123 ⟨a, b, c, d, e * g, f, g, h, i, j⟩ m := (step (pc := 122) (i := .mul 4 6) rfl n _ m).trans rfl
theorem s123 : run text (n + 1) 123 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 124 ⟨a, b, c, d, e, f, g, f, i, j⟩ m := (step (pc := 123) (i := .mov 7 5) rfl n _ m).trans rfl
theorem s124 : run text (n + 1) 124 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 125 ⟨a, b, c, d, e, f, g, h <<< 32, i, j⟩ m := (step (pc := 124) (i := .shlI 7 32) rfl n _ m).trans rfl
theorem s125 : run text (n + 1) 125 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 126 ⟨a, b, c, d, e, f, g, h >>> 32, i, j⟩ m := (step (pc := 125) (i := .shrI 7 32) rfl n _ m).trans rfl
theorem s126 : run text (n + 1) 126 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 127 ⟨a, b, c, d, e + h, f, g, h, i, j⟩ m := (step (pc := 126) (i := .add 4 7) rfl n _ m).trans rfl
theorem s127 : run text (n + 1) 127 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 128 ⟨a, b, c, d, e, f, g, h, e, j⟩ m := (step (pc := 127) (i := .mov 8 4) rfl n _ m).trans rfl
theorem s128 : run text (n + 1) 128 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 129 ⟨a, b, c, d, c, f, g, h, i, j⟩ m := (step (pc := 128) (i := .mov 4 2) rfl n _ m).trans rfl
theorem s129 : run text (n + 1) 129 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 130 ⟨a, b, c, d, e >>> 32, f, g, h, i, j⟩ m := (step (pc := 129) (i := .shrI 4 32) rfl n _ m).trans rfl
theorem s130 : run text (n + 1) 130 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 131 ⟨a, b, c, d, e, f, d, h, i, j⟩ m := (step (pc := 130) (i := .mov 6 3) rfl n _ m).trans rfl
theorem s131 : run text (n + 1) 131 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 132 ⟨a, b, c, d, e, f, g <<< 32, h, i, j⟩ m := (step (pc := 131) (i := .shlI 6 32) rfl n _ m).trans rfl
theorem s132 : run text (n + 1) 132 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 133 ⟨a, b, c, d, e, f, g >>> 32, h, i, j⟩ m := (step (pc := 132) (i := .shrI 6 32) rfl n _ m).trans rfl
theorem s133 : run text (n + 1) 133 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 134 ⟨a, b, c, d, e * g, f, g, h, i, j⟩ m := (step (pc := 133) (i := .mul 4 6) rfl n _ m).trans rfl
theorem s134 : run text (n + 1) 134 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 135 ⟨a, b, c, d, e, f, g, i, i, j⟩ m := (step (pc := 134) (i := .mov 7 8) rfl n _ m).trans rfl
theorem s135 : run text (n + 1) 135 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 136 ⟨a, b, c, d, e, f, g, h >>> 32, i, j⟩ m := (step (pc := 135) (i := .shrI 7 32) rfl n _ m).trans rfl
theorem s136 : run text (n + 1) 136 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 137 ⟨a, b, c, d, e + h, f, g, h, i, j⟩ m := (step (pc := 136) (i := .add 4 7) rfl n _ m).trans rfl
theorem s137 : run text (n + 1) 137 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 138 ⟨a, b, c, d, e, f >>> 32, g, h, i, j⟩ m := (step (pc := 137) (i := .shrI 5 32) rfl n _ m).trans rfl
theorem s138 : run text (n + 1) 138 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 139 ⟨a, b, c, d, e + f, f, g, h, i, j⟩ m := (step (pc := 138) (i := .add 4 5) rfl n _ m).trans rfl
theorem s139 : run text (n + 1) 139 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 140 ⟨a, b, c, d, e, f, g, h, i, e⟩ m := (step (pc := 139) (i := .mov 9 4) rfl n _ m).trans rfl
theorem s140 : run text (n + 1) 140 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 141 ⟨a, b, c, d, c, f, g, h, i, j⟩ m := (step (pc := 140) (i := .mov 4 2) rfl n _ m).trans rfl
theorem s141 : run text (n + 1) 141 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 142 ⟨a, b, c, d, e <<< 32, f, g, h, i, j⟩ m := (step (pc := 141) (i := .shlI 4 32) rfl n _ m).trans rfl
theorem s142 : run text (n + 1) 142 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 143 ⟨a, b, c, d, e >>> 32, f, g, h, i, j⟩ m := (step (pc := 142) (i := .shrI 4 32) rfl n _ m).trans rfl
theorem s143 : run text (n + 1) 143 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 144 ⟨a, b, c, d, e, d, g, h, i, j⟩ m := (step (pc := 143) (i := .mov 5 3) rfl n _ m).trans rfl
theorem s144 : run text (n + 1) 144 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 145 ⟨a, b, c, d, e, f >>> 32, g, h, i, j⟩ m := (step (pc := 144) (i := .shrI 5 32) rfl n _ m).trans rfl
theorem s145 : run text (n + 1) 145 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 146 ⟨a, b, c, d, e * f, f, g, h, i, j⟩ m := (step (pc := 145) (i := .mul 4 5) rfl n _ m).trans rfl
theorem s146 : run text (n + 1) 146 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 147 ⟨a, b, c, d, e, f, j, h, i, j⟩ m := (step (pc := 146) (i := .mov 6 9) rfl n _ m).trans rfl
theorem s147 : run text (n + 1) 147 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 148 ⟨a, b, c, d, e, f, g <<< 32, h, i, j⟩ m := (step (pc := 147) (i := .shlI 6 32) rfl n _ m).trans rfl
theorem s148 : run text (n + 1) 148 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 149 ⟨a, b, c, d, e, f, g >>> 32, h, i, j⟩ m := (step (pc := 148) (i := .shrI 6 32) rfl n _ m).trans rfl
theorem s149 : run text (n + 1) 149 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 150 ⟨a, b, c, d, e + g, f, g, h, i, j⟩ m := (step (pc := 149) (i := .add 4 6) rfl n _ m).trans rfl
theorem s150 : run text (n + 1) 150 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 151 ⟨a, b, c, d, e, f, g, e, i, j⟩ m := (step (pc := 150) (i := .mov 7 4) rfl n _ m).trans rfl
theorem s151 : run text (n + 1) 151 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 152 ⟨a, b, c >>> 32, d, e, f, g, h, i, j⟩ m := (step (pc := 151) (i := .shrI 2 32) rfl n _ m).trans rfl
theorem s152 : run text (n + 1) 152 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 153 ⟨a, b, c, d >>> 32, e, f, g, h, i, j⟩ m := (step (pc := 152) (i := .shrI 3 32) rfl n _ m).trans rfl
theorem s153 : run text (n + 1) 153 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 154 ⟨a, b, c * d, d, e, f, g, h, i, j⟩ m := (step (pc := 153) (i := .mul 2 3) rfl n _ m).trans rfl
theorem s154 : run text (n + 1) 154 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 155 ⟨a, b, c, d, e, f, g, h, i, j >>> 32⟩ m := (step (pc := 154) (i := .shrI 9 32) rfl n _ m).trans rfl
theorem s155 : run text (n + 1) 155 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 156 ⟨a, b, c + j, d, e, f, g, h, i, j⟩ m := (step (pc := 155) (i := .add 2 9) rfl n _ m).trans rfl
theorem s156 : run text (n + 1) 156 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 157 ⟨a, b, c, d, h, f, g, h, i, j⟩ m := (step (pc := 156) (i := .mov 4 7) rfl n _ m).trans rfl
theorem s157 : run text (n + 1) 157 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 158 ⟨a, b, c, d, e >>> 32, f, g, h, i, j⟩ m := (step (pc := 157) (i := .shrI 4 32) rfl n _ m).trans rfl
theorem s158 : run text (n + 1) 158 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 159 ⟨a, b, c + e, d, e, f, g, h, i, j⟩ m := (step (pc := 158) (i := .add 2 4) rfl n _ m).trans rfl
theorem s159 : run text (n + 1) 159 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 160 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 159) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s160 : run text (n + 1) 160 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 161 ⟨a, b, c, d % 1000000000, e, f, g, h, i, j⟩ m := (step (pc := 160) (i := .modI 3 1000000000) rfl n _ m).trans rfl
theorem s161 : run text (n + 1) 161 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 162 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 161) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s162 : run text (n + 1) 162 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 163 ⟨a, b, c, d, e, f, g, h <<< 32, i, j⟩ m := (step (pc := 162) (i := .shlI 7 32) rfl n _ m).trans rfl
theorem s163 : run text (n + 1) 163 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 164 ⟨a, b, c, d, e, f, g, h >>> 32, i, j⟩ m := (step (pc := 163) (i := .shrI 7 32) rfl n _ m).trans rfl
theorem s164 : run text (n + 1) 164 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 165 ⟨a, b, c, d + h, e, f, g, h, i, j⟩ m := (step (pc := 164) (i := .add 3 7) rfl n _ m).trans rfl
theorem s165 : run text (n + 1) 165 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 166 ⟨a, b, c, d, d, f, g, h, i, j⟩ m := (step (pc := 165) (i := .mov 4 3) rfl n _ m).trans rfl
theorem s166 : run text (n + 1) 166 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 167 ⟨a, b, c, e, e, f, g, h, i, j⟩ m := (step (pc := 166) (i := .mov 3 4) rfl n _ m).trans rfl
theorem s167 : run text (n + 1) 167 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 168 ⟨a, b, c, d % 1000000000, e, f, g, h, i, j⟩ m := (step (pc := 167) (i := .modI 3 1000000000) rfl n _ m).trans rfl
theorem s168 : run text (n + 1) 168 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 169 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 168) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s169 : run text (n + 1) 169 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 170 ⟨a, b, c, d, e, f, g, h, i <<< 32, j⟩ m := (step (pc := 169) (i := .shlI 8 32) rfl n _ m).trans rfl
theorem s170 : run text (n + 1) 170 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 171 ⟨a, b, c, d, e, f, g, h, i >>> 32, j⟩ m := (step (pc := 170) (i := .shrI 8 32) rfl n _ m).trans rfl
theorem s171 : run text (n + 1) 171 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 172 ⟨a, b, c, d + i, e, f, g, h, i, j⟩ m := (step (pc := 171) (i := .add 3 8) rfl n _ m).trans rfl
theorem s172 : run text (n + 1) 172 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 173 ⟨a, b, c, d, e, d, g, h, i, j⟩ m := (step (pc := 172) (i := .mov 5 3) rfl n _ m).trans rfl
theorem s173 : run text (n + 1) 173 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 174 ⟨a, b, c / 1000000000, d, e, f, g, h, i, j⟩ m := (step (pc := 173) (i := .divI 2 1000000000) rfl n _ m).trans rfl
theorem s174 : run text (n + 1) 174 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 175 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 174) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s175 : run text (n + 1) 175 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 176 ⟨a, b, c, d % 1000000, e, f, g, h, i, j⟩ m := (step (pc := 175) (i := .modI 3 1000000) rfl n _ m).trans rfl
theorem s176 : run text (n + 1) 176 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 177 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 176) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s177 : run text (n + 1) 177 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 178 ⟨a, b, c, d, e / 1000000000, f, g, h, i, j⟩ m := (step (pc := 177) (i := .divI 4 1000000000) rfl n _ m).trans rfl
theorem s178 : run text (n + 1) 178 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 179 ⟨a, b, c, d + e, e, f, g, h, i, j⟩ m := (step (pc := 178) (i := .add 3 4) rfl n _ m).trans rfl
theorem s179 : run text (n + 1) 179 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 180 ⟨a, b, c, d, e, f, d, h, i, j⟩ m := (step (pc := 179) (i := .mov 6 3) rfl n _ m).trans rfl
theorem s180 : run text (n + 1) 180 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 181 ⟨a, b, c, g, e, f, g, h, i, j⟩ m := (step (pc := 180) (i := .mov 3 6) rfl n _ m).trans rfl
theorem s181 : run text (n + 1) 181 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 182 ⟨a, b, c, d % 1000000, e, f, g, h, i, j⟩ m := (step (pc := 181) (i := .modI 3 1000000) rfl n _ m).trans rfl
theorem s182 : run text (n + 1) 182 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 183 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 182) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s183 : run text (n + 1) 183 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 184 ⟨a, b, c, d, e, f / 1000000000, g, h, i, j⟩ m := (step (pc := 183) (i := .divI 5 1000000000) rfl n _ m).trans rfl
theorem s184 : run text (n + 1) 184 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 185 ⟨a, b, c, d + f, e, f, g, h, i, j⟩ m := (step (pc := 184) (i := .add 3 5) rfl n _ m).trans rfl
theorem s185 : run text (n + 1) 185 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 186 ⟨a, b, c, d, d, f, g, h, i, j⟩ m := (step (pc := 185) (i := .mov 4 3) rfl n _ m).trans rfl
theorem s186 : run text (n + 1) 186 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 187 ⟨a, b, c / 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 186) (i := .divI 2 1000000) rfl n _ m).trans rfl
theorem s187 : run text (n + 1) 187 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 188 ⟨a, b, c <<< 32, d, e, f, g, h, i, j⟩ m := (step (pc := 187) (i := .shlI 2 32) rfl n _ m).trans rfl
theorem s188 : run text (n + 1) 188 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 189 ⟨a, b, c, d, e, f, g / 1000000, h, i, j⟩ m := (step (pc := 188) (i := .divI 6 1000000) rfl n _ m).trans rfl
theorem s189 : run text (n + 1) 189 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 190 ⟨a, b, c + g, d, e, f, g, h, i, j⟩ m := (step (pc := 189) (i := .add 2 6) rfl n _ m).trans rfl
theorem s190 : run text (n + 1) 190 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 191 ⟨a, b, c, c, e, f, g, h, i, j⟩ m := (step (pc := 190) (i := .mov 3 2) rfl n _ m).trans rfl
theorem s191 : run text (n + 1) 191 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 192 ⟨a, b, c, d / 1000000, e, f, g, h, i, j⟩ m := (step (pc := 191) (i := .divI 3 1000000) rfl n _ m).trans rfl
theorem s192 : run text (n + 1) 192 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 193 ⟨a, b, c, d <<< 32, e, f, g, h, i, j⟩ m := (step (pc := 192) (i := .shlI 3 32) rfl n _ m).trans rfl
theorem s193 : run text (n + 1) 193 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 194 ⟨a, b, c % 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 193) (i := .modI 2 1000000) rfl n _ m).trans rfl
theorem s194 : run text (n + 1) 194 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 195 ⟨a, b, c <<< 32, d, e, f, g, h, i, j⟩ m := (step (pc := 194) (i := .shlI 2 32) rfl n _ m).trans rfl
theorem s195 : run text (n + 1) 195 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 196 ⟨a, b, c, d, e / 1000000, f, g, h, i, j⟩ m := (step (pc := 195) (i := .divI 4 1000000) rfl n _ m).trans rfl
theorem s196 : run text (n + 1) 196 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 197 ⟨a, b, c + e, d, e, f, g, h, i, j⟩ m := (step (pc := 196) (i := .add 2 4) rfl n _ m).trans rfl
theorem s197 : run text (n + 1) 197 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 198 ⟨a, b, c / 1000000, d, e, f, g, h, i, j⟩ m := (step (pc := 197) (i := .divI 2 1000000) rfl n _ m).trans rfl
theorem s198 : run text (n + 1) 198 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 199 ⟨a, b, c, d + c, e, f, g, h, i, j⟩ m := (step (pc := 198) (i := .add 3 2) rfl n _ m).trans rfl
theorem s199 : run text (n + 1) 199 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 200 ⟨a, b, c, d, e, d, g, h, i, j⟩ m := (step (pc := 199) (i := .mov 5 3) rfl n _ m).trans rfl
theorem s200 : run text (n + 1) 200 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 201 ⟨a, b, 18446744073709551615, d, e, f, g, h, i, j⟩ m := (step (pc := 200) (i := .movI 2 18446744073709551615) rfl n _ m).trans rfl
theorem s201 : run text (n + 1) 201 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 202 ⟨a, b, c - f, d, e, f, g, h, i, j⟩ m := (step (pc := 201) (i := .sub 2 5) rfl n _ m).trans rfl
theorem s202 : run text (n + 1) 202 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 203 ⟨a, b, c, d, e, f, g, h, i, j⟩ (write m (b + 96) c) := (step (pc := 202) (i := .store 1 2 96) rfl n _ m).trans rfl
theorem s203 : run text (n + 1) 203 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, m) := (step (pc := 203) (i := .exit) rfl n _ m).trans rfl
theorem s204 : run text (n + 1) 204 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 205 ⟨1, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 204) (i := .movI 0 1) rfl n _ m).trans rfl
theorem s205 : run text (n + 1) 205 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, m) := (step (pc := 205) (i := .exit) rfl n _ m).trans rfl
theorem s206 : run text (n + 1) 206 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = run text n 207 ⟨2, b, c, d, e, f, g, h, i, j⟩ m := (step (pc := 206) (i := .movI 0 2) rfl n _ m).trans rfl
theorem s207 : run text (n + 1) 207 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, m) := (step (pc := 207) (i := .exit) rfl n _ m).trans rfl
end Steps

/-! ## What these bytes do, on every memory -/

abbrev word (m : Mem) (o : UInt64) : UInt64 := read m (BASE + o) 8

/-- One account that is not a copy, signs, can be written and is no program. It has 8 bytes of data and the program owns it. And there are 24 bytes of input. -/
def Shape (m : Mem) : Prop :=
  word m 0 = 1 ∧ read m (BASE + 8) 4 = 66047 ∧ word m 88 = 8 ∧ word m 10352 = 24 ∧
  word m 48 = word m 10384 ∧ word m 56 = word m 10392 ∧ word m 64 = word m 10400 ∧ word m 72 = word m 10408

instance (m : Mem) : Decidable (Shape m) := by unfold Shape; infer_instance

/-- The lower 32 bits, as the program takes them. -/
abbrev low (x : UInt64) : UInt64 := x <<< 32 >>> 32

/-- `h`, `w` and `u` are the pieces of a number of 128 bits: `h * 2^64 + low w * 2^32 + low u`. This divides it by 10^9, then 10^6, then 10^6. -/
def shared (h w u : UInt64) : UInt64 :=
  let m := (h % 1000000000) <<< 32 + low w
  let l := (m % 1000000000) <<< 32 + low u
  let i := h / 1000000000
  let n := (i % 1000000) <<< 32 + m / 1000000000
  let k := (n % 1000000) <<< 32 + l / 1000000000
  let o := (i / 1000000) <<< 32 + n / 1000000
  (o / 1000000) <<< 32 + ((o % 1000000) <<< 32 + k / 1000000) / 1000000

/-- `(x * y + c) / 10^21` in the machine's own arithmetic. -/
def wide (x y c : UInt64) : UInt64 :=
  let u := low x * low y + low c
  let v := (x >>> 32) * low y + u >>> 32 + c >>> 32
  let w := low x * (y >>> 32) + low v
  let h := (x >>> 32) * (y >>> 32) + v >>> 32 + w >>> 32
  shared h w u

/-- The same without `c`. The compiler leaves out the two additions. -/
def wide0 (x y : UInt64) : UInt64 :=
  let u := low x * low y
  let v := (x >>> 32) * low y + u >>> 32
  let w := low x * (y >>> 32) + low v
  let h := (x >>> 32) * (y >>> 32) + v >>> 32 + w >>> 32
  shared h w u

/-- What goes into the account. -/
def answer (size x y : UInt64) : UInt64 :=
  if size = 0 then 0 else if y < x then 18446744073709551615 - wide (size - 1) (x - y) (x - y - 1) else wide0 size (y - x)

theorem gain_path (n : Nat) (a b c d e f g h i j : UInt64) (m : Mem) :
    run text (n + 81) 28 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, write m (b + 96) (wide0 c (e - d))) := by
  rw [s28, s29, s30, s31, s32, s33, s34, s35, s36, s37, s38, s39, s40, s41, s42, s43, s44, s45, s46, s47, s48, s49, s50, s51, s52, s53, s54, s55, s56, s57, s58, s59, s60, s61, s62, s63, s64, s65, s66, s67, s68, s69, s70, s71, s72, s73, s74, s75, s76, s77, s78, s79, s80, s81, s82, s83, s84, s85, s86, s87, s88, s89, s90, s91, s92, s93, s94, s95, s96, s97, s98, s99, s100, s101, s102, s103, s104, s105, s106, s107, s108]; rfl

theorem loss_path (n : Nat) (a b c d e f g h i j : UInt64) (m : Mem) :
    run text (n + 90) 114 ⟨a, b, c, d, e, f, g, h, i, j⟩ m = some (a, write m (b + 96) (18446744073709551615 - wide c d (e - 1))) := by
  rw [s114, s115, s116, s117, s118, s119, s120, s121, s122, s123, s124, s125, s126, s127, s128, s129, s130, s131, s132, s133, s134, s135, s136, s137, s138, s139, s140, s141, s142, s143, s144, s145, s146, s147, s148, s149, s150, s151, s152, s153, s154, s155, s156, s157, s158, s159, s160, s161, s162, s163, s164, s165, s166, s167, s168, s169, s170, s171, s172, s173, s174, s175, s176, s177, s178, s179, s180, s181, s182, s183, s184, s185, s186, s187, s188, s189, s190, s191, s192, s193, s194, s195, s196, s197, s198, s199, s200, s201, s202, s203]; rfl

theorem program_is (m : Mem) : execute elf m =
    if Shape m then some (0, write m (BASE + 96) (answer (word m 10360) (word m 10368) (word m 10376))) else some (1, m) := by
  have e : execute elf m = run text 208 0 ⟨0, BASE, 0, 0, 0, 0, 0, 0, 0, 0⟩ m := by unfold execute; rw [decoded, Option.bind_eq_bind, Option.bind_some]
  rw [e]
  simp only [s0, s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19, s20, s21, s22, s23, s24, s25, s26, s27, s109, s110, s111, s112, s113, s204, s205, s206, s207, gain_path, loss_path]
  unfold Shape word
  by_cases h0 : read m (BASE + 0) 8 = 1 <;> simp only [h0, ite_true, ite_false, true_and, false_and]
  by_cases h1 : read m (BASE + 8) 4 = 66047 <;> simp only [h1, ite_true, ite_false, true_and, false_and]
  by_cases h2 : read m (BASE + 88) 8 = 8 <;> simp only [h2, ite_true, ite_false, true_and, false_and]
  by_cases h3 : read m (BASE + 10352) 8 = 24 <;> simp only [h3, ite_true, ite_false, true_and, false_and]
  by_cases h4 : read m (BASE + 48) 8 = read m (BASE + 10384) 8 <;> simp only [h4, ite_true, ite_false, true_and, false_and]
  by_cases h5 : read m (BASE + 56) 8 = read m (BASE + 10392) 8 <;> simp only [h5, ite_true, ite_false, true_and, false_and]
  by_cases h6 : read m (BASE + 64) 8 = read m (BASE + 10400) 8 <;> simp only [h6, ite_true, ite_false, true_and, false_and]
  by_cases h7 : read m (BASE + 72) 8 = read m (BASE + 10408) 8 <;> simp only [h7, ite_true, ite_false]
  generalize read m (BASE + 10360) 8 = size
  generalize read m (BASE + 10368) 8 = x
  generalize read m (BASE + 10376) 8 = y
  unfold answer
  by_cases a : size = 0 <;> simp only [a, ite_true, ite_false]
  by_cases f : y < x <;> simp only [f, ite_true, ite_false]
  have s : ¬ size < 1 := by
    rw [UInt64.lt_iff_toNat_lt]; rw [← UInt64.toNat_inj] at a
    have o : (1 : UInt64).toNat = 1 := rfl
    have z : (0 : UInt64).toNat = 0 := rfl
    omega
  have g : ¬ x - y < 1 := by
    rw [UInt64.lt_iff_toNat_lt] at f ⊢
    have o : (1 : UInt64).toNat = 1 := rfl
    rw [UInt64.toNat_sub_of_le x y (UInt64.le_iff_toNat_le.mpr (by omega))]
    omega
  simp only [s, g, ite_false]

/-! ## In whole numbers -/

theorem low_nat (x : UInt64) : (low x).toNat = x.toNat % 4294967296 := by
  have h := x.toNat_lt
  have t : (32 : UInt64).toNat % 64 = 32 := rfl
  rw [UInt64.toNat_shiftRight, UInt64.toNat_shiftLeft, t, Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow]; omega
theorem high_nat (x : UInt64) : (x >>> 32).toNat = x.toNat / 4294967296 := by
  rw [UInt64.toNat_shiftRight, show (32 : UInt64).toNat % 64 = 32 from rfl, Nat.shiftRight_eq_div_pow]
theorem mil : (1000000 : UInt64).toNat = 1000000 := rfl
theorem bil : (1000000000 : UInt64).toNat = 1000000000 := rfl

/-- The lower part of a number is added to 32 bits that were moved up. -/
theorem join (a b : UInt64) (x y : Nat) (ha : a.toNat = x) (hb : b.toNat = y) (hx : x < 4294967296) (hs : x * 4294967296 + y < 18446744073709551616) :
    (a <<< 32 + b).toNat = x * 4294967296 + y := by
  rw [UInt64.toNat_add, UInt64.toNat_shiftLeft, show (32 : UInt64).toNat % 64 = 32 from rfl, Nat.shiftLeft_eq, ha, hb]; omega
theorem by_mil (a : UInt64) (x : Nat) (h : a.toNat = x) : (a / 1000000).toNat = x / 1000000 ∧ (a % 1000000).toNat = x % 1000000 := by
  rw [UInt64.toNat_div, UInt64.toNat_mod, mil, h]; exact ⟨rfl, rfl⟩
theorem by_bil (a : UInt64) (x : Nat) (h : a.toNat = x) : (a / 1000000000).toNat = x / 1000000000 ∧ (a % 1000000000).toNat = x % 1000000000 := by
  rw [UInt64.toNat_div, UInt64.toNat_mod, bil, h]; exact ⟨rfl, rfl⟩

/-- One step of long division: the rest of the upper part goes down to the next piece of 32 bits. -/
theorem long (a b d : Nat) (h : 0 < d) : (a * 4294967296 + b) / d = a / d * 4294967296 + (a % d * 4294967296 + b) / d ∧
    (a * 4294967296 + b) % d = (a % d * 4294967296 + b) % d := by
  have e : a * 4294967296 + b = a % d * 4294967296 + b + d * (a / d * 4294967296) := by
    have := Nat.div_add_mod a d
    calc a * 4294967296 + b = (d * (a / d) + a % d) * 4294967296 + b := by rw [this]
      _ = _ := by rw [Nat.add_mul, Nat.mul_assoc]; omega
  rw [e, Nat.add_mul_div_left _ _ h, Nat.add_mul_mod_self_left]; omega

/-- `shared` on whole numbers, where nothing can be too large. -/
theorem three_times (h w u m l i n k o : Nat) (em : m = h % 1000000000 * 4294967296 + w) (el : l = m % 1000000000 * 4294967296 + u) (ei : i = h / 1000000000)
    (en : n = i % 1000000 * 4294967296 + m / 1000000000) (ek : k = n % 1000000 * 4294967296 + l / 1000000000) (eo : o = i / 1000000 * 4294967296 + n / 1000000) :
    o / 1000000 * 4294967296 + (o % 1000000 * 4294967296 + k / 1000000) / 1000000 = ((h * 4294967296 + w) * 4294967296 + u) / 1000000000000000000000 := by
  have a1 := long (h * 4294967296 + w) u 1000000000 (by decide)
  have a2 := long h w 1000000000 (by decide)
  have b1 := long (i * 4294967296 + m / 1000000000) (l / 1000000000) 1000000 (by decide)
  have b2 := long i (m / 1000000000) 1000000 (by decide)
  rw [show (1000000000000000000000 : Nat) = 1000000000 * 1000000 * 1000000 from rfl, ← Nat.div_div_eq_div_mul, ← Nat.div_div_eq_div_mul]
  rw [a1.1, a2.1, a2.2, ← em, ← el, ← ei, b1.1, b2.1, b2.2, ← en, ← ek, ← eo, (long o (k / 1000000) 1000000 (by decide)).1]

theorem below (x d : Nat) (h : 0 < d) : x % d < d := Nat.mod_lt _ h

/-- The long division gives exactly the number of 128 bits divided by 10^21. -/
theorem shared_exactly (h w u : UInt64) (a b c : Nat) (H : h.toNat = a) (W : (low w).toNat = b) (U : (low u).toNat = c) (hb : b < 4294967296) (hc : c < 4294967296) :
    (shared h w u).toNat = ((a * 4294967296 + b) * 4294967296 + c) / 1000000000000000000000 := by
  have A : a < 18446744073709551616 := H ▸ h.toNat_lt
  have m := join _ _ _ _ (by_bil _ _ H).2 W (by omega) (by omega)
  have l := join _ _ _ _ (by_bil _ _ m).2 U (by omega) (by omega)
  have i := (by_bil _ _ H).1
  have n := join _ _ _ _ (by_mil _ _ i).2 (by_bil _ _ m).1 (by omega) (by omega)
  have k := join _ _ _ _ (by_mil _ _ n).2 (by_bil _ _ l).1 (by omega) (by omega)
  have o := join _ _ _ _ (by_mil _ _ i).1 (by_mil _ _ n).1 (by omega) (by omega)
  have r := join _ _ _ _ (by_mil _ _ o).2 (by_mil _ _ k).1 (by omega) (by omega)
  have q := join _ _ _ _ (by_mil _ _ o).1 (by_mil _ _ r).1 (by omega) (by omega)
  exact q.trans (three_times a b c _ _ _ _ _ _ rfl rfl rfl rfl rfl rfl)

theorem piece (x y : Nat) (hx : x < 4294967296) (hy : y < 4294967296) : x * y ≤ 18446744065119617025 := Nat.mul_le_mul (Nat.le_of_lt_succ hx) (Nat.le_of_lt_succ hy)

/-- A product in four pieces. -/
theorem four (p q r s : Nat) : (4294967296 * p + q) * (4294967296 * r + s) = p * r * 18446744073709551616 + (p * s + q * r) * 4294967296 + q * s := by
  have a : 4294967296 * p * (4294967296 * r) = p * r * 18446744073709551616 := by rw [Nat.mul_mul_mul_comm, Nat.mul_comm]
  rw [Nat.add_mul, Nat.mul_add, Nat.mul_add, a, Nat.mul_assoc 4294967296 p s, Nat.mul_left_comm q 4294967296 r]; omega

theorem times (x y : UInt64) (a b : Nat) (hx : x.toNat = a) (hy : y.toNat = b) (ha : a < 4294967296) (hb : b < 4294967296) : (x * y).toNat = a * b := by
  have := piece a b ha hb
  rw [UInt64.toNat_mul, hx, hy]; omega
theorem plus (x y : UInt64) (a b : Nat) (hx : x.toNat = a) (hy : y.toNat = b) (h : a + b < 18446744073709551616) : (x + y).toNat = a + b := by
  rw [UInt64.toNat_add, hx, hy]; omega
theorem lower (x : UInt64) (a : Nat) (h : x.toNat = a) : (low x).toNat = a % 4294967296 := h ▸ low_nat x
theorem upper (x : UInt64) (a : Nat) (h : x.toNat = a) : (x >>> 32).toNat = a / 4294967296 := h ▸ high_nat x

/-- `(x * y + c) / 10^21`, for every three numbers of 64 bits with a sum below 2^128. -/
theorem wide_exactly (x y c : UInt64) (fits : x.toNat * y.toNat + c.toNat < 340282366920938463463374607431768211456) :
    (wide x y c).toNat = (x.toNat * y.toNat + c.toNat) / 1000000000000000000000 := by
  have X := x.toNat_lt; have Y := y.toNat_lt; have C := c.toNat_lt
  generalize xx : x.toNat = a at *; generalize yy : y.toNat = b at *; generalize cc : c.toNat = d at *
  have ah : a / 4294967296 < 4294967296 := by omega
  have bh : b / 4294967296 < 4294967296 := by omega
  have al := below a 4294967296 (by decide); have bl := below b 4294967296 (by decide)
  have P := times _ _ _ _ (upper _ _ xx) (upper _ _ yy) ah bh
  have Q := times _ _ _ _ (upper _ _ xx) (lower _ _ yy) ah bl
  have R := times _ _ _ _ (lower _ _ xx) (upper _ _ yy) al bh
  have T := times _ _ _ _ (lower _ _ xx) (lower _ _ yy) al bl
  have P' := piece _ _ ah bh; have Q' := piece _ _ ah bl; have R' := piece _ _ al bh; have T' := piece _ _ al bl
  have e := four (a / 4294967296) (a % 4294967296) (b / 4294967296) (b % 4294967296)
  rw [Nat.div_add_mod, Nat.div_add_mod] at e
  rw [e] at fits ⊢
  clear e
  generalize a % 4294967296 * (b % 4294967296) = t at *
  generalize a / 4294967296 * (b % 4294967296) = q at *
  generalize a % 4294967296 * (b / 4294967296) = r at *
  generalize a / 4294967296 * (b / 4294967296) = p at *
  have u := plus _ _ _ _ T (lower _ _ cc) (by omega)
  have v0 := plus _ _ _ _ Q (upper _ _ u) (by omega)
  have v := plus _ _ _ _ v0 (upper _ _ cc) (by omega)
  have w := plus _ _ _ _ R (lower _ _ v) (by omega)
  have h0 := plus _ _ _ _ P (upper _ _ v) (by omega)
  have h := plus _ _ _ _ h0 (upper _ _ w) (by omega)
  have all := shared_exactly _ _ _ _ _ _ h (lower _ _ w) (lower _ _ u) (below _ _ (by decide)) (below _ _ (by decide))
  have same : ∀ A B : Nat, A = B → A / 1000000000000000000000 = B / 1000000000000000000000 := fun _ _ h => h ▸ rfl
  exact all.trans (same _ _ (by omega))

theorem nothing_added (x y : UInt64) : wide0 x y = wide x y 0 := by
  have a (z : UInt64) : z + low 0 = z := UInt64.add_zero z
  have b (z : UInt64) : z + (0 : UInt64) >>> 32 = z := UInt64.add_zero z
  unfold wide0 wide; simp only [a, b]

/-! ## The signed number -/

/-- A number of 64 bits, read with a sign. -/
def signed (v : UInt64) : Int := if v.toNat < 9223372036854775808 then v.toNat else v.toNat - 18446744073709551616

/-- That is how Lean itself reads a signed number of 64 bits. -/
theorem signed_is_leans (v : UInt64) : signed v = v.toInt64.toInt := by
  have V := v.toNat_lt
  unfold signed
  show _ = (v.toBitVec).toInt
  rw [BitVec.toInt_eq_toNat_cond]
  show _ = if 2 * v.toNat < 2^64 then (v.toNat : Int) else (v.toNat : Int) - ((2^64 : Nat) : Int)
  split <;> split <;> omega

/-- What the account should hold: the size times the change of the index, divided by 10^21 and rounded down. A loss is below zero, so it is rounded to the larger loss. -/
def should (size x y : UInt64) : Int := (size.toNat : Int) * (y.toNat - x.toNat) / 1000000000000000000000

theorem room (a b : Nat) (ha : a < 18446744073709551616) (hb : b < 18446744073709551616) : a * b ≤ 340282366920938463426481119284349108225 :=
  Nat.mul_le_mul (Nat.le_of_lt_succ ha) (Nat.le_of_lt_succ hb)

theorem gain_exactly (size x y : UInt64) (h : x.toNat ≤ y.toNat) : signed (wide0 size (y - x)) = should size x y := by
  have S := size.toNat_lt; have Y := y.toNat_lt
  have g : (y - x).toNat = y.toNat - x.toNat := UInt64.toNat_sub_of_le y x (UInt64.le_iff_toNat_le.mpr h)
  have r := room size.toNat (y.toNat - x.toNat) (by omega) (by omega)
  have z : (0 : UInt64).toNat = 0 := rfl
  have w := wide_exactly size (y - x) 0 (by rw [g, z]; omega)
  have e : (size.toNat : Int) * (y.toNat - x.toNat) = ((size.toNat * (y.toNat - x.toNat) : Nat) : Int) := by rw [Int.natCast_mul]; congr 1; omega
  rw [g, z, Nat.add_zero] at w
  unfold signed should
  rw [nothing_added, w, e]
  generalize size.toNat * (y.toNat - x.toNat) = n at *
  rw [ite_eq_left (by omega)]; rfl

theorem loss_exactly (size x y : UInt64) (s : size.toNat ≠ 0) (h : y.toNat < x.toNat) :
    signed (18446744073709551615 - wide (size - 1) (x - y) (x - y - 1)) = should size x y := by
  have S := size.toNat_lt; have X := x.toNat_lt
  have o : (1 : UInt64).toNat = 1 := rfl
  have top : (18446744073709551615 : UInt64).toNat = 18446744073709551615 := rfl
  have g : (x - y).toNat = x.toNat - y.toNat := UInt64.toNat_sub_of_le x y (UInt64.le_iff_toNat_le.mpr (by omega))
  have l : (size - 1).toNat = size.toNat - 1 := by rw [UInt64.toNat_sub_of_le _ _ (UInt64.le_iff_toNat_le.mpr (by omega)), o]
  have c : (x - y - 1).toNat = x.toNat - y.toNat - 1 := by rw [UInt64.toNat_sub_of_le _ _ (UInt64.le_iff_toNat_le.mpr (by omega)), o, g]
  have r := room size.toNat (x.toNat - y.toNat) (by omega) (by omega)
  have m : (size.toNat - 1) * (x.toNat - y.toNat) + (x.toNat - y.toNat - 1) = size.toNat * (x.toNat - y.toNat) - 1 := by
    obtain ⟨k, hk⟩ : ∃ k, size.toNat = k + 1 := ⟨size.toNat - 1, by omega⟩
    rw [hk, Nat.add_sub_cancel, Nat.succ_mul]; omega
  have pos : 1 ≤ size.toNat * (x.toNat - y.toNat) := Nat.mul_pos (by omega) (by omega)
  have w := wide_exactly (size - 1) (x - y) (x - y - 1) (by rw [l, g, c, m]; omega)
  rw [l, g, c, m] at w
  have e : (size.toNat : Int) * (y.toNat - x.toNat) = -((size.toNat * (x.toNat - y.toNat) : Nat) : Int) := by
    rw [Int.natCast_mul, ← Int.mul_neg]; congr 1; omega
  unfold should
  rw [e]
  generalize size.toNat * (x.toNat - y.toNat) = n at *
  generalize wide (size - 1) (x - y) (x - y - 1) = q at *
  have t : (18446744073709551615 - q).toNat = 18446744073709551615 - q.toNat := by
    rw [UInt64.toNat_sub_of_le _ _ (UInt64.le_iff_toNat_le.mpr (by omega)), top]
  unfold signed
  rw [ite_eq_right (by omega), t, w]; omega

/-- The number in the account is the right one, for every size and every two indexes of 64 bits. -/
theorem answer_exactly (size x y : UInt64) : signed (answer size x y) = should size x y := by
  unfold answer
  by_cases s : size = 0
  · subst s; rw [ite_eq_left rfl]; unfold should; rw [show (0 : UInt64).toNat = 0 from rfl]; simp [signed]
  · rw [ite_eq_right s]
    by_cases h : y < x
    · rw [ite_eq_left h]; exact loss_exactly size x y (fun z => s (UInt64.toNat_inj.mp z)) (UInt64.lt_iff_toNat_lt.mp h)
    · rw [ite_eq_right h]; exact gain_exactly size x y (by rw [UInt64.lt_iff_toNat_lt] at h; omega)

theorem one_way (u v : UInt64) (h : signed u = signed v) : u = v := by
  have U := u.toNat_lt; have V := v.toNat_lt
  unfold signed at h; apply UInt64.toNat_inj.mp; split at h <;> split at h <;> omega

/-- **Settled exactly.** The file returns 0 if and only if the input has the right shape. Then the one right signed number is in the account, and no other byte of the memory has changed.
No size and no index is refused, and nothing overflows. -/
theorem settled_exactly (m m' : Mem) : execute elf m = some (0, m') ↔
    Shape m ∧ ∃ v : UInt64, signed v = should (word m 10360) (word m 10368) (word m 10376) ∧ m' = write m (BASE + 96) v := by
  rw [program_is]
  by_cases s : Shape m
  · simp only [s, ite_true, true_and, Option.some.injEq, Prod.mk.injEq]
    constructor
    · intro h; exact ⟨_, answer_exactly _ _ _, h.symm⟩
    · rintro ⟨v, hv, hm⟩; rw [hm, one_way _ _ ((answer_exactly _ _ _).trans hv.symm)]
  · simp only [s, ite_false, false_and, iff_false, Option.some.injEq, Prod.mk.injEq, not_and]
    intro h; exact absurd h (by decide)

/-- And if it does not return 0, it returns 1 and nothing was written. It always returns. -/
theorem refused_changes_nothing (m : Mem) (s : ¬Shape m) : execute elf m = some (1, m) := by rw [program_is, ite_eq_right s]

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

/-! ## Upstream's function, and the model of M35 -/

seal read write execute

/-- 10^21 is upstream's divisor while nothing was cut from a side. -/
theorem divisor : Widths.ONE * Widths.POS = 1000000000000000000000 := by decide

theorem far (size x y : UInt64) : (should size x y).natAbs ≤ 340282366920938464 := by
  have S := size.toNat_lt; have X := x.toNat_lt; have Y := y.toNat_lt
  unfold should
  by_cases h : x.toNat ≤ y.toNat
  · have r := room size.toNat (y.toNat - x.toNat) (by omega) (by omega)
    rw [show (size.toNat : Int) * (y.toNat - x.toNat) = ((size.toNat * (y.toNat - x.toNat) : Nat) : Int) by rw [Int.natCast_mul]; congr 1; omega]
    omega
  · have r := room size.toNat (x.toNat - y.toNat) (by omega) (by omega)
    rw [show (size.toNat : Int) * (y.toNat - x.toNat) = -((size.toNat * (x.toNat - y.toNat) : Nat) : Int) by rw [Int.natCast_mul, ← Int.mul_neg]; congr 1; omega]
    omega

/-- **The bytes are the wide way.** What lands in the account is what `Crust.Widths.wide` answers, with upstream's divisor: our Lean function for upstream's
`wide_signed_mul_div_floor_from_k_pair`. M37 shows that it is the formula that upstream states for it. Here the two indexes are not below zero, and they and the size have 64 bits.
Upstream's have 128. -/
theorem is_the_wide_way (size x y : UInt64) :
    Widths.wide size.toNat x.toNat y.toNat (Widths.ONE * Widths.POS) = some (signed (answer size x y)) := by
  rw [answer_exactly, divisor]
  have f := far size x y
  have v := Widths.size_value size.toNat (y.toNat - x.toNat) 1000000000000000000000 (by decide)
  unfold should at f ⊢
  unfold Widths.wide
  by_cases z : (y.toNat : Int) - x.toNat = 0 ∨ (size.toNat : Int) = 0
  · rw [ite_eq_left z]
    rcases z with z | z <;> simp [z]
  · rw [ite_eq_right z, v, ite_eq_left]
    by_cases neg : (y.toNat : Int) - x.toNat < 0
    · rw [ite_eq_left neg] at v; omega
    · rw [ite_eq_right neg] at v; omega

/-- Calls one after the other for one position, and everything they pay or take together. The caller passes on the last index, and adds up what the account says after each call. -/
def Settles (size : UInt64) : UInt64 → List Mem → Int → Prop
  | _, [], all => all = 0
  | x, m :: rest, all => word m 10360 = size ∧ word m 10368 = x ∧
      ∃ m' more, execute elf m = some (0, m') ∧ Settles size (word m 10376) rest more ∧ all = signed (word m' 96) + more

/-- The index of each call. Nothing is funding here. -/
def moments (ms : List Mem) : List (Int × Int) := ms.map fun m => (((word m 10376).toNat : Int), 0)
/-- The index after the last call. -/
def ends (x : UInt64) : List Mem → UInt64
  | [] => x
  | m :: rest => ends (word m 10376) rest

theorem one_call {size x : UInt64} {m m' : Mem} (hs : word m 10360 = size) (hx : word m 10368 = x) (h : execute elf m = some (0, m')) :
    signed (word m' 96) = should size x (word m 10376) := by
  obtain ⟨_, v, hv, e⟩ := (settled_exactly m m').mp h
  have back : word m' 96 = v := by rw [e]; exact read_back m _ v
  rw [back, hv, hs, hx]

/-- **Many calls are the model.** Together they pay exactly what `Crust.Schedules.run` of M35 computes with upstream's divisor. -/
theorem calls_are_the_model (size : UInt64) : ∀ (ms : List Mem) (x : UInt64) (all had : Int), Settles size x ms all →
    had + all = (Schedules.run 1000000000000000000000 ⟨size.toNat, x.toNat, 0, had⟩ (moments ms)).got := by
  intro ms
  induction ms with
  | nil => intro x all had h; rw [show all = 0 from h, Int.add_zero]; rfl
  | cons m rest ih =>
    rintro x all had ⟨hs, hx, m', more, run, follow, sum⟩
    have c := one_call hs hx run
    have r := ih _ more (had + should size x (word m 10376)) follow
    have up0 : Schedules.up (0 : Int) (size.toNat : Int) = 0 := by simp [Schedules.up]
    have one : Schedules.settle 1000000000000000000000 ⟨size.toNat, x.toNat, 0, had⟩ (((word m 10376).toNat : Int), 0) =
        ⟨size.toNat, (word m 10376).toNat, 0, had + should size x (word m 10376)⟩ := by
      simp [Schedules.settle, should, up0]
    show _ = (Schedules.run 1000000000000000000000 (Schedules.settle 1000000000000000000000 _ (((word m 10376).toNat : Int), 0)) (moments rest)).got
    rw [one, ← r, sum, c, Int.add_assoc]

theorem move_split (s a b c : Int) : s * (c - a) = s * (b - a) + s * (c - b) := by rw [← Int.mul_add]; congr 1; omega

/-- However often it is called, and at whatever indexes, a position never gets more than its exact share, and loses less than one atom for each call. -/
theorem never_more (size : UInt64) : ∀ (ms : List Mem) (x : UInt64) (all : Int), Settles size x ms all →
    1000000000000000000000 * all ≤ size.toNat * ((ends x ms).toNat - x.toNat) ∧
    (size.toNat : Int) * ((ends x ms).toNat - x.toNat) ≤ 1000000000000000000000 * all + 999999999999999999999 * ms.length := by
  intro ms
  induction ms with
  | nil => intro x all h; rw [show all = 0 from h]; simp [ends]
  | cons m rest ih =>
    rintro x all ⟨hs, hx, m', more, run, follow, sum⟩
    have c := one_call hs hx run
    have r := ih _ more follow
    have sp := move_split size.toNat x.toNat (word m 10376).toNat (ends (word m 10376) rest).toNat
    simp only [ends, List.length_cons, sp]
    unfold should at c
    omega

/-- A long and a short of one size settle the same move. Together they never gain, and lose at most one atom. -/
theorem both_sides (size x y : UInt64) : signed (answer size x y) + signed (answer size y x) ≤ 0 ∧ -1 ≤ signed (answer size x y) + signed (answer size y x) := by
  rw [answer_exactly, answer_exactly]; unfold should
  rw [show (size.toNat : Int) * (x.toNat - y.toNat) = -((size.toNat : Int) * (y.toNat - x.toNat)) by rw [← Int.mul_neg]; congr 1; omega]
  omega

/-- It is not empty. Size 2^40, from 10^10 + 1 back to 0: a loss of 10.99 atoms, so eleven are taken. -/
def sample : Mem := fun a =>
  let o := (a - BASE).toNat
  if o = 0 then 1 else if o = 8 then 255 else if o = 9 then 1 else if o = 10 then 1 else if o = 88 then 8 else if o = 10352 then 24
  else if o = 10365 then 1 else if o = 10368 then 1 else if o = 10369 then 228 else if o = 10370 then 11 else if o = 10371 then 84 else if o = 10372 then 2 else 0

theorem sample_is_settled : (execute elf sample).map (fun r => (r.1, signed (word r.2 96))) = some (0, -11) := by decide +kernel

end Crust.Wide

#print axioms Crust.Wide.decoded
#print axioms Crust.Wide.program_is
#print axioms Crust.Wide.answer_exactly
#print axioms Crust.Wide.signed_is_leans
#print axioms Crust.Wide.settled_exactly
#print axioms Crust.Wide.refused_changes_nothing
#print axioms Crust.Wide.is_the_wide_way
#print axioms Crust.Wide.calls_are_the_model
#print axioms Crust.Wide.never_more
#print axioms Crust.Wide.both_sides
#print axioms Crust.Wide.sample_is_settled

