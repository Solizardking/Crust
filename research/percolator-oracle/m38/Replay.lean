import Bytes
/-! Runs the proved function `execute elf` on inputs from a file, one per line: pairs of an offset and a 64-bit word. Prints register 0 and the word of the account. For `vm.py`. -/
open Crust.Bytes

def memory (words : List (Nat × Nat)) : Mem := fun a =>
  let o := (a - BASE).toNat
  match words.find? fun w => w.1 ≤ o && o < w.1 + 8 with
  | some w => UInt8.ofNat (w.2 >>> (8 * (o - w.1)))
  | none => 0

def pairs : List Nat → List (Nat × Nat)
  | a :: b :: rest => (a, b) :: pairs rest
  | _ => []

def main (args : List String) : IO Unit := do
  for line in (← IO.FS.lines args.head!) do
    match execute elf (memory (pairs ((line.splitOn " ").filterMap String.toNat?))) with
    | some (r, m) => IO.println s!"{r} {word m 96}"
    | none => IO.println "stopped"
