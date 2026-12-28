import Poc.Amm

-- Each row is an independent snapshot. Slippage is a harness rule.
def main : IO Unit := do
  let stdin ← IO.getStdin
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let [some i, some x, some y, some side, some amount, some minimum] :=
      (line.trimAscii.toString.splitOn " ").map String.toNat?
      | throw (IO.userError "invalid corpus row")
    if side > 1 then throw (IO.userError "invalid direction")
    let pool : Poc.Amm.Pool := ⟨x, y, 0, 30⟩
    let (next, quote) := Poc.Amm.swap pool (side == 0) amount
    let code := if quote < minimum then 6000 else 0
    let finalPool := if code == 0 then next else pool
    IO.println s!"{i} {quote} {code} {finalPool.r0} {finalPool.r1}"
