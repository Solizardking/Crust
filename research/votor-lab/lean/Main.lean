import VotorLab
open CrustAfterglow.Votor

/-! Reads a trace, replays it through the node that `VotorLab` proves things about, and prints one line of JSON.

It refuses a line it doesn't know, a number out of range, a repeated header or a missing one. It checks
decisions. It can't check that the trace tells the truth about what a real node did. -/

def nats (l : List String) : Option (List Nat) := l.mapM fun w => if w.length ≤ 12 then w.toNat? else none

def ballot : String → Nat → Option (Ballot Nat)
  | "n", x => some (.notar x) | "s", x => some (.skip x) | "N", x => some (.notarFb x)
  | "S", x => some (.skipFb x) | "F", x => some (.final x) | _, _ => none

def event (f : File) (line : String) : Option (Event Nat Nat) := do
  let k :: rest := line.splitOn " " | none
  let v :: rest ← nats rest | none
  guard (v < f.voters)
  match k, rest with
  | "r", [i] => some (.recv v i)
  | "c", [i] => some (.cert v i)
  | "x", [] => some (.restart v)
  | k, [x] => do
    let b ← ballot k x
    if k = "n" ∨ k = "N" then guard (x < f.blocks.length)
    some (.vote v b)
  | _, _ => none

structure Head where
  file : File := { voters := 0, faulty := [], tables := [], blocks := [] }
  faultySeen : Bool := false

def head (h : Head) (line : String) : Option Head := do
  let f := h.file
  let k :: rest := line.splitOn " " | none
  let ns ← nats rest
  match k, ns with
  | "voters", [n] => do guard (f.voters = 0 ∧ 0 < n ∧ n ≤ 64); some { h with file := { f with voters := n } }
  | "faulty", l => do
    guard (¬h.faultySeen ∧ 0 < f.voters ∧ l.Nodup ∧ l.all (· < f.voters))
    some { file := { f with faulty := l }, faultySeen := true }
  | "table", l => do guard (h.faultySeen ∧ f.blocks.isEmpty ∧ l.length = f.voters); some { h with file := { f with tables := f.tables ++ [l] } }
  | "block", [s, p] => do
    guard (¬f.tables.isEmpty)
    match f.blocks with
    | [] => guard (s = 0 ∧ p = 0)
    | bs => do let q ← bs[p]?; guard (q.1 < s)
    some { h with file := { f with blocks := f.blocks ++ [(s, p)] } }
  | _, _ => none

def parse : List String → Except String (File × List String)
  | "crust/votor-trace/v1" :: rest =>
    let rec go (h : Head) : List String → Except String (File × List String)
      | "events" :: es => if h.file.blocks.isEmpty then .error "no blocks" else .ok (h.file, es)
      | l :: ls => match head h l with | some h => go h ls | none => .error s!"bad line: {l}"
      | [] => .error "no events"
    go {} rest
  | _ => .error "unknown format"

/-- Is `a` equal to `b` or one of its ancestors? -/
def above (f : File) (a : Nat) : Nat → Nat → Bool
  | 0, _ => false
  | n + 1, b => a = b || (b ≠ 0 && above f a n (f.net.parent b))

def list (l : List Nat) : String := "[" ++ ",".intercalate (l.map toString) ++ "]"

def main (args : List String) : IO UInt32 := do
  let [path] := args | IO.eprintln "votor-lab-check TRACE"; return 2
  let lines := (← IO.FS.readFile path).splitOn "\n"
  let lines := if lines.getLast? = some "" then lines.dropLast else lines
  match parse lines with
  | .error m => IO.println s!"\{\"verdict\":\"malformed\",\"why\":{repr m}}"; return 2
  | .ok (f, raw) =>
    let some es := raw.mapM (event f) | IO.println "{\"verdict\":\"malformed\",\"why\":\"bad event\"}"; return 2
    -- One event at a time, to say which one was refused. `replay_sound` is about the same steps.
    let mut S : State Nat Nat := {}
    let mut n := 0
    for e in es do
      match step f.net S e with
      | .ok S' => S := S'; n := n + 1
      | .error m => IO.println s!"\{\"verdict\":\"refused\",\"event\":{n},\"line\":{repr (raw.getD n "")},\"why\":{repr m}}"; return 1
    let L := S.log
    let blocks := (List.range f.blocks.length).drop 1
    let fast := blocks.filter fun b => decide (Votes.CertFast (f.net.votes L) b)
    let slow := blocks.filter fun b => decide (Votes.CertFinal (f.net.votes L) (f.net.slot b)) && decide (Votes.CertNotar (f.net.votes L) b)
    let final := blocks.filter fun b => fast.contains b || slow.contains b
    let top := f.blocks.foldl (fun m b => max m b.1) 0
    let skips := (List.range (top + 5)).filter fun s => f.net.certSkip L s
    let chain := final.all fun a => final.all fun b => above f a f.blocks.length b || above f b f.blocks.length a
    let two := final.any fun a => final.any fun b => a ≠ b && f.net.slot a = f.net.slot b
    IO.println s!"\{\"verdict\":\"accepted\",\"events\":{n},\"votes\":{L.length},\"under_20_percent_faulty\":{f.few},\"final_fast\":{list fast},\"final_slow\":{list slow},\"skip_certificates\":{list skips},\"one_chain\":{chain},\"two_final_in_a_slot\":{two}}"
    return 0
