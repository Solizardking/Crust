import CrustAfterglow
open CrustAfterglow

/-! Runs the proved functions on text, so that other programs can be compared with them.

`tower`: a line of slots per run; prints the tower after every vote, oldest vote first.
`certificates`: `table|max|kind|slot|block|shred|bitmap|sigOk` per line (hex bytes, comma separated stakes);
prints the verdict and the messages that must have been signed. -/

def nibble (c : Char) : Option Nat :=
  if '0' ≤ c ∧ c ≤ '9' then some (c.toNat - 48) else if 'a' ≤ c ∧ c ≤ 'f' then some (c.toNat - 87) else none
def unhex : List Char → Option (List Nat)
  | [] => some []
  | a :: b :: t => do return (16 * (← nibble a) + (← nibble b)) :: (← unhex t)
  | _ => none
def hex (l : List Nat) : String :=
  String.ofList (l.flatMap fun b => [Nat.digitChar (b / 16), Nat.digitChar (b % 16)])
def kind : String → Option Kind
  | "Finalize" => some .finalize | "FinalizeFast" => some .fast | "Notarize" => some .notarize
  | "NotarizeFallback" => some .notarFb | "Skip" => some .skip | "Genesis" => some .genesis | _ => none
def name : Refusal → String
  | .short => "short" | .encoding => "encoding" | .corrupt => "corrupt" | .base => "base" | .rank => "rank"
  | .empty => "empty" | .signature => "signature" | .stake => "stake"

def certificate (line : String) : Option String := do
  match (line.splitOn "|") with
  | [table, max, k, slot, block, shred, bitmap, ok] =>
    let table ← (table.splitOn ",").mapM String.toNat?
    let k ← kind k; let slot ← slot.toNat?; let shred ← shred.toNat?
    let block ← unhex block.toList; let bitmap ← unhex bitmap.toList
    let ok ← if ok = "1" then some true else if ok = "0" then some false else none
    let said := match admit table (← max.toNat?) k bitmap ok with
      | .ok w => s!"ok {w}" | .error e => name e
    return said ++ "|" ++ ",".intercalate ((k.votes slot block).map fun v => hex (message v shred))
  | _ => none

def showTower (s : Tower.State) : String :=
  let votes := s.votes.reverse.map fun v => s!"[{v.slot},{v.conf}]"
  s!"[{match s.root with | some r => toString r | none => "null"},[{",".intercalate votes}]]"

def tower (line : String) : Option String := do
  let slots ← (line.splitOn " ").mapM String.toNat?
  let (_, out) := slots.foldl (init := (({} : Tower.State), ([] : List String))) fun (s, out) n =>
    match Tower.step s n with
    | .ok s' => (s', showTower s' :: out)
    | .error e => (s, s!"\"{match e with | .stale => "stale" | .range => "range"}\"" :: out)
  return "[" ++ ",".intercalate out.reverse ++ "]"

partial def main (args : List String) : IO UInt32 := do
  let run ← match args with
    | ["tower"] => pure tower
    | ["certificates"] => pure certificate
    | _ => IO.eprintln "tower | certificates"; return 2
  let input ← IO.getStdin
  let output ← IO.getStdout
  let rec go : IO UInt32 := do
    let line ← input.getLine
    if line.isEmpty then return 0
    match run line.trimAsciiEnd.toString with
    | some said => output.putStrLn said; go
    | none => IO.eprintln "malformed line"; return 1
  go
