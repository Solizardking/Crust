import CrustAncestry
open CrustAncestry

/-! Runs the proved checker on text. `advance` lines: `checkpoint slot|checkpoint id|tip slot|tip id|links`.
Links are separated by `;`, and each is `slot,id,pieces,path` with the path as one hex string. Prints `ok` or `no`.
`sha256` lines are hex, for comparison with other implementations. -/

def nibble (c : Char) : Option Nat :=
  if '0' ≤ c ∧ c ≤ '9' then some (c.toNat - 48) else if 'a' ≤ c ∧ c ≤ 'f' then some (c.toNat - 87) else none
def unhex : List Char → Option (List Nat)
  | [] => some []
  | a :: b :: t => do return (16 * (← nibble a) + (← nibble b)) :: (← unhex t)
  | _ => none
def hex (l : List Nat) : String := String.ofList (l.flatMap fun b => [Nat.digitChar (b / 16), Nat.digitChar (b % 16)])
partial def cut (l : List Nat) : List (List Nat) := if l.isEmpty then [] else l.take 20 :: cut (l.drop 20)

def link (text : String) : Option Link := do
  match text.splitOn "," with
  | [slot, id, pieces, path] =>
    return ⟨⟨← slot.toNat?, ← unhex id.toList, ← pieces.toNat?⟩, cut (← unhex path.toList)⟩
  | _ => none

def advanceLine (line : String) : Option String := do
  match line.splitOn "|" with
  | [cs, ci, ts, ti, links] =>
    let links ← if links.isEmpty then some [] else (links.splitOn ";").mapM link
    let said := advance Sha256.sha256 (← cs.toNat?, ← unhex ci.toList) (← ts.toNat?, ← unhex ti.toList) links
    return if said then "ok" else "no"
  | _ => none

partial def main (args : List String) : IO UInt32 := do
  let run ← match args with
    | ["advance"] => pure advanceLine
    | ["sha256"] => pure fun l => (unhex l.toList).map (hex ∘ Sha256.sha256)
    | _ => IO.eprintln "advance | sha256"; return 2
  let input ← IO.getStdin
  let output ← IO.getStdout
  let rec go : IO UInt32 := do
    let line ← input.getLine
    if line.isEmpty then return 0
    match run line.trimAsciiEnd.toString with
    | some said => output.putStrLn said; go
    | none => IO.eprintln "malformed line"; return 1
  go
