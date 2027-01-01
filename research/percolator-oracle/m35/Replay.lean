import Schedules

/-! Runs `run` of `Schedules.lean` on lines of numbers: d, size, first price index, first funding index, and then the two indexes of each settlement.
Answers with what the account got, and with its two indexes afterwards. See `schedules.py`. -/

open Crust.Schedules

def pairs : List Int → Option (List (Int × Int))
  | [] => some []
  | a :: b :: rest => (pairs rest).map ((a, b) :: ·)
  | [_] => none

partial def go (input : IO.FS.Stream) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  let some (d :: size :: k :: f :: rest) := (line.trimAscii.toString.splitOn " ").mapM String.toInt? | throw (IO.userError s!"not numbers: {line}")
  let some moments := pairs rest | throw (IO.userError s!"half a settlement: {line}")
  let x := run d { size, k, f } moments
  IO.println s!"{x.got} {x.k} {x.f}"
  go input

def main : IO Unit := do go (← IO.getStdin)
