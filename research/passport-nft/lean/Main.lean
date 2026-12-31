import PassportNft
/-! Reads lines from standard input and runs the functions that the theorems are about. The input holds hex; nothing else is accepted. -/
open PassportNft

def arg (s : String) : Option Bytes := unhex s.toUTF8.toList
def out (bs : Bytes) : String := String.fromUTF8! (ByteArray.mk (hex bs).toArray)
def word (h : Headline) : String := ((repr h).pretty.splitOn ".").getLast!

def answer (line : String) : String := (do
  match line.splitOn " " with
  | ["commitment", bs] => let c ← Commitment.decode (← arg bs); guard (Commitment.encode c = (← arg bs)); return word c.headline
  | ["asset", bs] =>
    let a ← Asset.read (← arg bs); guard (a.write = (← arg bs))
    return s!"{out a.owner} {out a.authority} {out a.name} {out a.uri} {a.locked}"
  | ["sha256"] => return out (Sha256.hash [])
  | ["sha256", bs] => return out (Sha256.hash (← arg bs))
  | ["verify", genesis, program, issuer, name, base, g, o, account, json, art] =>
    let (a, c) ← verify Sha256.hash ⟨← arg genesis, ← arg program, ← arg issuer, ← arg name, ← arg base⟩ ⟨← arg g, ← arg o, ← arg account, ← arg json, ← arg art⟩
    return s!"{word c.headline} {out a.owner} {a.locked}"
  | _ => none : Option String).getD "refused"

partial def main : IO Unit := do
  let stdin ← IO.getStdin
  let line ← stdin.getLine
  unless line.isEmpty do
    IO.println (answer line.trimAscii.toString)
    main
