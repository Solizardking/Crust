import ArenaFast
import Lean.Data.Json

/-! Checks the linked receipt a second time, in Lean, with the specification that the path theorems
of the program are about. It shares no code with `check.py`. See README.md for the command. -/

namespace LinkedReceipt
open Lean (Json)

/-! ## SHA-256 -/

def roundK : Array UInt32 := #[
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]

def rotr (x n : UInt32) : UInt32 := (x >>> n) ||| (x <<< (32 - n))

def sha256 (data : ByteArray) : String := Id.run do
  let mut m := data.push 0x80
  while m.size % 64 != 56 do m := m.push 0
  for i in [0:8] do m := m.push (UInt8.ofNat ((data.size * 8) >>> (56 - 8 * i)))
  let mut h : Array UInt32 := #[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]
  for block in [0:m.size / 64] do
    let mut w : Array UInt32 := Array.mkEmpty 64
    for i in [0:16] do
      let at' := block * 64 + 4 * i
      w := w.push ((m.get! at').toUInt32 <<< 24 ||| (m.get! (at' + 1)).toUInt32 <<< 16 ||| (m.get! (at' + 2)).toUInt32 <<< 8 ||| (m.get! (at' + 3)).toUInt32)
    for i in [16:64] do
      let s0 := rotr w[i-15]! 7 ^^^ rotr w[i-15]! 18 ^^^ (w[i-15]! >>> 3)
      let s1 := rotr w[i-2]! 17 ^^^ rotr w[i-2]! 19 ^^^ (w[i-2]! >>> 10)
      w := w.push (w[i-16]! + s0 + w[i-7]! + s1)
    let mut v := h
    for i in [0:64] do
      let e := v[4]!; let a := v[0]!
      let t1 := v[7]! + (rotr e 6 ^^^ rotr e 11 ^^^ rotr e 25) + ((e &&& v[5]!) ^^^ (~~~e &&& v[6]!)) + roundK[i]! + w[i]!
      let t2 := (rotr a 2 ^^^ rotr a 13 ^^^ rotr a 22) + ((a &&& v[1]!) ^^^ (a &&& v[2]!) ^^^ (v[1]! &&& v[2]!))
      v := #[t1 + t2, a, v[1]!, v[2]!, v[3]! + t1, e, v[5]!, v[6]!]
    h := (h.zip v).map fun (x, y) => x + y
  let digits := "0123456789abcdef".toList.toArray
  return String.ofList (h.toList.flatMap fun word => (List.range 8).map fun i => digits[((word >>> UInt32.ofNat (28 - 4 * i)) &&& 15).toNat]!)

/-! ## The form of the file -/

/-- One observation: error (`none` is an abort), the three words of the pool, and the units. -/
structure Seen where
  code : Option Nat
  flag : Nat
  x : Nat
  y : Nat
  units : Nat

structure Call where
  name : String
  before : Nat × Nat × Nat
  tag : Nat
  a : Nat
  b : Nat
  text : Nat
  numbers : List Nat
  seen : List Seen

structure PriceCall where
  name : String
  kind : String
  time : Nat
  since : Nat
  error : Nat

structure Receipt where
  calls : List Call
  files : List (String × String)
  validator : String
  prices : List PriceCall
  limit : Nat
  market : String
  program : String

def runtimes : List String := ["agave-4.5.2", "crust-cv17", "litesvm-solders-0.29.0"]
def paths : List String := ["benchmarks/amm-arena/fast/crust_fast_amm.so", "native/ArenaFast.lean", "native/ArenaFastPaths.lean"]

def text (j : Json) (key : String) : Except String String := j.getObjVal? key >>= Json.getStr?

def number (j : Json) : Except String Nat := do
  let s ← j.getStr?
  match s.toNat? with
  | some n => if toString n = s ∧ n < 2^64 then pure n else throw s!"not a canonical 64-bit number: {s}"
  | none => throw s!"not a number: {s}"

def numbers (j : Json) (key : String) : Except String (List Nat) := do
  (← (← j.getObjVal? key).getArr?).toList.mapM number

def field (j : Json) (key : String) : Except String Nat := j.getObjVal? key >>= number

def seenOf (j : Json) : Except String Seen := do
  match (← j.getArr?).toList with
  | [e, f, x, y, u] =>
    let code ← if e.getStr? matches .ok "abort" then pure none else some <$> number e
    pure ⟨code, ← number f, ← number x, ← number y, ← number u⟩
  | _ => throw "an observation has five entries"

def callOf (j : Json) : Except String Call := do
  let [f, x, y] ← numbers j "before" | throw "a pool has three words"
  let [tag, a, b] ← numbers j "data" | throw "a call has three words"
  let t :: ns ← numbers j "log" | throw "an empty log"
  let s ← j.getObjVal? "seen"
  pure ⟨← text j "name", (f, x, y), tag, a, b, t, ns, ← runtimes.mapM fun r => s.getObjVal? r >>= seenOf⟩

def priceOf (j : Json) : Except String PriceCall := do
  let kind ← text j "kind"
  unless ["crank", "reduce", "trade"].contains kind do throw "an unknown kind of call"
  pure ⟨← text j "name", kind, ← field j "time", ← field j "in_force_from", ← field j "error"⟩

def receiptOf (j : Json) : Except String Receipt := do
  let amm ← j.getObjVal? "amm"
  let price ← j.getObjVal? "price"
  let files ← amm.getObjVal? "files"
  pure { calls := ← (← (← amm.getObjVal? "calls").getArr?).toList.mapM callOf
         files := ← paths.mapM fun p => return (p, ← text files p)
         validator := ← text amm "validator_commit"
         prices := ← (← (← price.getObjVal? "calls").getArr?).toList.mapM priceOf
         limit := ← field price "limit_seconds", market := ← text price "market_commit", program := ← text price "program_sha256" }

/-! Writing the receipt again from what was understood, and comparing the bytes, refuses unknown fields,
fields named twice, other spellings and other orders, without a rule for each. -/

def quote (s : String) : String := "\"" ++ s ++ "\""
def list (xs : List String) : String := "[" ++ ",".intercalate xs ++ "]"
def object (xs : List (String × String)) : String := "{" ++ ",".intercalate (xs.map fun (k, v) => quote k ++ ":" ++ v) ++ "}"
def nats (xs : List Nat) : String := list (xs.map fun n => quote (toString n))

def Seen.write (s : Seen) : String :=
  list (quote (match s.code with | none => "abort" | some n => toString n) :: [s.flag, s.x, s.y, s.units].map fun n => quote (toString n))

def Call.write (c : Call) : String :=
  object [("before", nats [c.before.1, c.before.2.1, c.before.2.2]), ("data", nats [c.tag, c.a, c.b]), ("log", nats (c.text :: c.numbers)),
    ("name", quote c.name), ("seen", object (runtimes.zip (c.seen.map Seen.write)))]

def PriceCall.write (c : PriceCall) : String :=
  object [("error", nat c.error), ("in_force_from", nat c.since), ("kind", quote c.kind), ("name", quote c.name), ("time", nat c.time)]
where nat (n : Nat) := quote (toString n)

def Receipt.write (r : Receipt) : String :=
  object [("amm", object [("calls", list (r.calls.map Call.write)), ("files", object (r.files.map fun (k, v) => (k, quote v))), ("validator_commit", quote r.validator)]),
    ("price", object [("calls", list (r.prices.map PriceCall.write)), ("limit_seconds", quote (toString r.limit)), ("market_commit", quote r.market), ("program_sha256", quote r.program)]),
    ("schema", quote "crust/linked-receipt/v1")] ++ "\n"

def plain (s : String) : Bool := !s.isEmpty && s.length ≤ 80 && s.toList.all fun c => c.isAlphanum || " ,.:/-".contains c
def hex (size : Nat) (s : String) : Bool := s.length == size && s.toList.all fun c => c.isDigit || ('a' ≤ c && c ≤ 'f')

/-! ## What has to hold -/

/-- What the specification says about a call with one writable account that the program owns. -/
def Call.expected (c : Call) : ArenaFast.Outcome :=
  ArenaFast.amm 1 1 24 0 0 0 0 0 0 0 0 c.tag c.a c.b c.before.1 c.before.2.1 c.before.2.2

def Call.outcome (c : Call) (s : Seen) : ArenaFast.Outcome := ⟨s.code, s.flag, s.x, s.y, c.text, c.numbers⟩

def Call.holds (c : Call) : Bool :=
  !c.seen.isEmpty && c.seen.all (fun s => decide (c.outcome s = c.expected)) && c.seen.all fun s => s.units == (c.seen.map Seen.units).headD 0

/-- A trade or a crank works on a price of the last `limit` seconds, and on no other. -/
def PriceCall.fresh (c : PriceCall) (limit : Nat) : Bool := c.since ≤ c.time && c.time ≤ c.since + limit

def PriceCall.holds (c : PriceCall) (limit : Nat) : Bool :=
  c.error == if c.fresh limit then 0 else if c.kind == "reduce" then 21 else 27

/-- If the check of a call passes, every runtime did what the specification says. -/
theorem holds_sound (c : Call) (h : c.holds = true) (s : Seen) (m : s ∈ c.seen) : c.outcome s = c.expected := by
  simp only [Call.holds, Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq] at h
  exact h.1.2 s m

/-- If the check of a market call passes and the call was accepted, its price was not older than the limit. -/
theorem accepted_is_fresh (c : PriceCall) (limit : Nat) (h : c.holds limit = true) (ok : c.error = 0) :
    c.since ≤ c.time ∧ c.time ≤ c.since + limit := by
  unfold PriceCall.holds at h
  cases f : c.fresh limit
  · exfalso
    rw [f, ok] at h
    cases r : c.kind == "reduce" <;> simp [r] at h
  · simpa [PriceCall.fresh] using f

/-- `held` are the hashes of the files of this checkout. -/
def check (raw : ByteArray) (held : List (String × String)) : Except String (Nat × Nat) := do
  let some source := String.fromUTF8? raw | throw "not text"
  let r ← Json.parse source >>= receiptOf
  if r.write != source then throw "not the canonical form"
  let names := r.calls.map Call.name
  let labels := r.prices.map PriceCall.name
  unless (names ++ labels).all plain do throw "a name with other characters"
  unless names.eraseDups.length == names.length && labels.eraseDups.length == labels.length do throw "a name twice"
  unless !names.isEmpty && !labels.isEmpty do throw "no calls"
  unless hex 64 r.program && hex 40 r.market && hex 40 r.validator do throw "not a hash"
  for (path, hash) in r.files do
    if held.lookup path != some hash then throw s!"{path}: the file here has another hash"
  for c in r.calls do unless c.holds do throw s!"{c.name}: not what the specification says"
  for c in r.prices do unless c.holds r.limit do throw s!"{c.name}: against the price rule"
  return (names.length, labels.length)

end LinkedReceipt

open LinkedReceipt in
def main (args : List String) : IO UInt32 := do
  let root :: receipts@(_ :: _) := args | IO.eprintln "usage: LinkedReceipt.lean ROOT RECEIPT..."; return 2
  let held ← paths.mapM fun (path : String) => return (path, sha256 (← IO.FS.readBinFile (System.FilePath.mk root / path)))
  let mut code := 0
  for receipt in receipts do
    let raw ← IO.FS.readBinFile receipt
    match check raw held with
    | .error e => IO.println s!"{receipt}: refused: {e}"; code := 2
    | .ok (calls, prices) =>
      IO.println s!"{receipt}: {calls} calls of the AMM in {runtimes.length} runtimes and {prices} calls of the market hold, receipt {sha256 ("crust/linked-receipt/v1".toUTF8.push 0 ++ raw)}"
  return code
