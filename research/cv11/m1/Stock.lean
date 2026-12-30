import Std

-- Fictional stock amounts, bounded to the u64 domain of the Crust program.
def maxU64 : Nat := 18446744073709551615

def relocate (source dest count : Nat) : Option (Nat × Nat) :=
  if count > 0 && count ≤ source && dest + count ≤ maxU64 && source ≤ maxU64 then
    some (source - count, dest + count)
  else none

theorem relocation_conserves (source dest count a b : Nat)
    (h : relocate source dest count = some (a, b)) : a + b = source + dest := by
  unfold relocate at h
  split at h
  next cond =>
    simp only [Option.some.injEq, Prod.mk.injEq] at h
    obtain ⟨ha, hb⟩ := h
    simp at cond
    omega
  next _ => contradiction

-- Each ordinary row starts at the preceding compiled execution's state.
def main : IO Unit := do
  let stdin ← IO.getStdin
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let [some i, some source, some dest, some count] :=
      (line.trimAscii.toString.splitOn " ").map String.toNat?
      | throw (IO.userError "invalid row")
    match relocate source dest count with
    | some (a, b) => IO.println s!"{i} {a} {b}"
    | none => throw (IO.userError "ordinary fixture unexpectedly rejected")
