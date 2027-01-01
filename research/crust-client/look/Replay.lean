import Holders
/-! Reads lines "SUPPLY ADDRESS AMOUNT ADDRESS AMOUNT …" and prints what `Holders.say` says. Nothing else decides. -/
open Holders

def pairs : List Nat → List Account
  | a :: m :: rest => ⟨a, m⟩ :: pairs rest
  | _ => []

def word : Verdict → String
  | .everybody => "everybody" | .atMost n => s!"at most {n}" | .impossible => "impossible" | .unknown => "unknown"

def main : IO Unit := do
  let input ← (← IO.getStdin).readToEnd
  for line in input.splitOn "\n" do
    match (line.splitOn " ").filterMap String.toNat? with
    | supply :: rest => IO.println (word (say supply (pairs rest)))
    | [] => pure ()
