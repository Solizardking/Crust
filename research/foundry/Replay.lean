import PayOnce

/-! Runs the definitions of `PayOnce.lean` on lines of numbers, so that a bank can be compared with them. See `golden.py`. -/

open Foundry.PayOnce

def callOf : List Nat → Option Call
  | [0, who, signed] => some (.open_ who (signed == 1))
  | [1, who, amount, signed] => some (.deposit who amount (signed == 1))
  | [2, who, to, invoice, amount, signed] => some (.pay who to invoice amount (signed == 1))
  | _ => none

partial def go (input : IO.FS.Stream) (people : Nat) (s : State) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  let some numbers := (line.trimAscii.toString.splitOn " ").mapM String.toNat? | throw (IO.userError s!"not numbers: {line}")
  match numbers with
  | [9, people, each] => go input people { wallet := fun _ => each }
  | numbers =>
    let some c := callOf numbers | throw (IO.userError s!"not a call: {line}")
    let (next, reason) := step s c
    -- The wallets as a table, or every look would go through all earlier calls.
    let table := ((List.range people).map next.wallet).toArray
    IO.println s!"{reason} {next.paid} {next.free} {next.done.length} {" ".intercalate (table.toList.map toString)}"
    go input people { next with wallet := fun p => table.getD p 0 }

def main : IO Unit := do go (← IO.getStdin) 0 { wallet := fun _ => 0 }
