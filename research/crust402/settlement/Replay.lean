import Settlement

/-! Runs the definitions of `Settlement.lean` on lines of numbers, so that another program can be compared with them. See `settlement.py`. -/

open Crust402.Settlement

def eventOf : List Nat → Option Event
  | [0, id, network, payer, service, asset, amount, resource, transfer, lastHeight] => some (.reserve ⟨id, network, payer, service, asset, amount, resource, transfer, lastHeight⟩)
  | [1, network, transfer, payer, service, asset, amount, final, failed] => some (.look ⟨network, transfer, payer, service, asset, amount, final == 1, failed == 1⟩)
  | [2, network, id, height] => some (.absent network id height)
  | [3, id] => some (.deliver id)
  | _ => none

def count (s : State) (stage : Stage) : Nat := (s.rows.filter (fun x => x.2 = stage)).length

partial def go (input : IO.FS.Stream) (r : Rules) (s : State) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  let some numbers := (line.trimAscii.toString.splitOn " ").mapM String.toNat? | throw (IO.userError s!"not numbers: {line}")
  match numbers with
  | [9, network, service, asset, most, left] => go input ⟨network, service, asset, most⟩ { left }
  | numbers =>
    let some e := eventOf numbers | throw (IO.userError s!"not an event: {line}")
    let (next, reason) := step r s e
    IO.println s!"{reason} {next.left} {held next.rows} {count next .waiting} {count next .settled} {count next .delivered} {count next .released}"
    go input r next

def main : IO Unit := do go (← IO.getStdin) ⟨0, 0, 0, 0⟩ { left := 0 }
