import Crust402

/-! Runs the definitions of `Crust402.lean` on lines of numbers, so that another program can be compared with them. See `crust402.py`. -/

open Crust.Crust402

def quoteOf : List Nat → Option Quote
  | [id, service, asset, amount, resource, expires] => some ⟨id, service, asset, amount, resource, expires⟩
  | _ => none

def eventOf : List Nat → Option Event
  | 0 :: q => (quoteOf q).map .deliver
  | 1 :: payTo :: asset :: paid :: transfer :: now :: agreed :: q =>
    (quoteOf q).map fun q => .pay ⟨q, payTo, asset, paid, transfer, now, agreed == 1⟩
  | _ => none

partial def go (input : IO.FS.Stream) (p : Permission) (s : State) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  let some numbers := (line.trimAscii.toString.splitOn " ").mapM String.toNat? | throw (IO.userError s!"not numbers: {line}")
  match numbers with
  | 2 :: service :: asset :: most :: expires :: [source, destination, allowance] =>
    go input ⟨service, asset, most, expires⟩ (start source destination allowance)
  | numbers =>
    let some e := eventOf numbers | throw (IO.userError s!"not an event: {line}")
    let (next, reason) := step p s e
    let m := next.money
    IO.println s!"{reason} {m.source} {m.destination} {m.remaining} {m.nonce} {next.receipts.length} {next.delivered.length}"
    go input p next

def main : IO Unit := do go (← IO.getStdin) ⟨0, 0, 0, 0⟩ (start 0 0 0)
