import Widths

/-! Runs `settleFixed` of `Widths.lean` on lines of six numbers: size, a_basis, price mark, funding mark, and the two indexes of now. See `differential.py`. -/

def main : IO Unit := do
  let input ← IO.getStdin
  let mut line ← input.getLine
  while line ≠ "" do
    match ((line.trimAscii.toString.splitOn " ").filterMap String.toInt?) with
    | [basis, aBasis, k, f, kNow, fNow] =>
      IO.println <| match Crust.Widths.settleFixed basis aBasis k f kNow fNow with
        | some (price, funding, next) => s!"{price} {funding} {next}"
        | none => "refused"
    | _ => throw <| IO.userError "six numbers, please"
    line ← input.getLine
