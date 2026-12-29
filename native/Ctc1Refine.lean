import Ctc1ByteModel

/- CTC1 transfer refinement: the decoded 880-byte image against the
   CrustToken specification (roadmap C04, obligations R2-R8; R1 is checked
   on the actual bytes by native/check_ctc1_certificate.sh). Scope and TCB:
   docs/ctc1-refinement-plan.md. -/
namespace Crust.Ctc1Refine
open Crust.Ctc1ByteModel

set_option maxHeartbeats 40000000

theorem W_eq : W = 18446744073709551616 := by decide

/-! ## R2: structural facts the memory abstraction relies on -/

def loadOff : Insn → Option (Nat × Nat)   -- (offset, width)
  | .load64 _ off => some (off, 8)
  | .load8 _ off => some (off, 1)
  | _ => none

def storeOff : Insn → Option Nat
  | .store64 off _ => some off
  | _ => none

def dstReg : Insn → Option Nat
  | .load64 d _ | .load8 d _ | .movImm d _ | .addImm d _ | .addReg d _ | .subReg d _ => some d
  | _ => none

/-- Size of the input prefix the program may touch: two aligned accounts,
    the instruction length and 24 data bytes, then the 32-byte program id. -/
def inputBound : Nat := IX + 8 + 24 + 32

def insnAt (pc : Nat) : Insn := (instructionAt pc).getD .exit

def isLoad (i : Insn) : Bool := (loadOff i).isSome
def isStore (i : Insn) : Bool := (storeOff i).isSome

def inBounds (i : Insn) : Bool :=
  (match loadOff i with | some (o, w) => decide (o + w ≤ inputBound) | none => true) &&
  (match storeOff i with | some o => decide (o + 8 ≤ inputBound) | none => true)

def jumpTarget (pc : Nat) : Insn → Option Nat
  | .jneImm _ _ k | .jeqImm _ _ k | .jneReg _ _ k | .jltReg _ _ k => some (pc + 1 + k)
  | _ => none

/-- R2a: all 95 slots decode, and every load and store lies inside the
    modeled input prefix. -/
theorem accesses_in_bounds :
    (List.range 95).all (fun pc => (instructionAt pc).isSome && inBounds (insnAt pc)) = true := by
  decide

/-- R2b: the last load (pc 86) precedes the first store (pc 90), so every
    load observes initial memory. -/
theorem loads_before_stores :
    (List.range 95).all (fun pc => !isLoad (insnAt pc) || decide (pc ≤ 86)) = true ∧
    (List.range 95).all (fun pc => !isStore (insnAt pc) || decide (90 ≤ pc)) = true := by
  decide

/-- R2c: the input pointer r1 is never overwritten. -/
theorem r1_preserved : (List.range 95).all (fun pc => dstReg (insnAt pc) != some 1) = true := by
  decide

/-- R2d: control flow is forward-only and every jump lands on the final exit. -/
theorem jumps_to_exit :
    (List.range 95).all (fun pc => match jumpTarget pc (insnAt pc) with
      | some t => t == 94 | none => true) = true := by
  decide

/-! ## u64 arithmetic -/

theorem nonce_wrap (n : Nat) (hn : n < W) : addWord n 1 = 0 ↔ n = W - 1 := by
  unfold addWord; rw [W_eq] at *; omega

theorem credit_wrap (d a : Nat) (hd : d < W) (ha : a < W) :
    addWord d a < a ↔ W - 1 < d + a := by
  unfold addWord; rw [W_eq] at *; omega

/-! ## R3: the image accepts exactly when the specification does -/

/-- Inputs are well-formed u64 words (any value a 64-bit load can return). -/
def WordMem (m64 : Mem) : Prop := ∀ o, m64 o < W

theorem guards_iff (m8 m64 : Mem) (hw : WordMem m64) :
    rawGuards m8 m64 ↔ accepts m8 m64 := by
  have e1 := nonce_wrap (m64 176) (hw _)
  have e2 := credit_wrap (m64 10600) (m64 20880) (hw _) (hw _)
  have b176 := hw 176
  simp only [rawGuards, accepts, accountGuards, accountOk, word32Eq, replayGuards, arithmetic,
    Crust.Token.allowed, amount, ixNonce, ixEpoch, srcBal, srcNonce, srcEpoch, dstBal, dstEpoch,
    A, B, IX, MAGIC, Nat.reduceAdd, e1, e2]
  rw [W_eq] at *
  omega

theorem writes_eq (m8 m64 : Mem) (hw : WordMem m64) (h : accepts m8 m64) :
    rawWrites m64 = specWrites m64 := by
  have b168 := hw 168
  have b176 := hw 176
  simp only [accepts, arithmetic, Crust.Token.allowed, amount, srcBal, dstBal, srcNonce,
    A, B, IX, Nat.reduceAdd] at h
  simp only [rawWrites, specWrites, amount, srcBal, dstBal, srcNonce, A, B, IX, Nat.reduceAdd,
    addWord, subWord, List.cons.injEq, Prod.mk.injEq, and_true, true_and]
  rw [W_eq] at *
  omega

open Classical in
/-- Headline theorem: the exact decoded CTC1 image returns 0 with exactly the
    specification's three writes when `accepts` holds, and 1 with no writes
    otherwise. -/
theorem execute_spec (m8 m64 : Mem) (hw : WordMem m64) :
    execute m8 m64 =
      if accepts m8 m64 then some (0, specWrites m64) else some (1, []) := by
  rw [execute_raw]
  by_cases h : accepts m8 m64
  · rw [if_pos ((guards_iff m8 m64 hw).mpr h), if_pos h, writes_eq m8 m64 hw h]
  · rw [if_neg (fun g => h ((guards_iff m8 m64 hw).mp g)), if_neg h]

/-! ## R4-R8: consequences on the exact image -/

open Classical in
/-- R6: a rejection returns 1 and writes nothing. -/
theorem reject_unchanged (m8 m64 : Mem) (hw : WordMem m64) (h : ¬ accepts m8 m64) :
    execute m8 m64 = some (1, []) := by
  rw [execute_spec m8 m64 hw, if_neg h]

open Classical in
/-- R7: an acceptance writes only the source balance, destination balance and
    source nonce, once each. -/
theorem frame (m8 m64 : Mem) (hw : WordMem m64) (h : accepts m8 m64) :
    ∃ ws, execute m8 m64 = some (0, ws) ∧ ws.map Prod.fst = [A+88+72, B+88+72, A+88+80] := by
  exact ⟨specWrites m64, by rw [execute_spec m8 m64 hw, if_pos h], rfl⟩

/-- R4 + R8: on acceptance the two written balances conserve the total and
    are each a valid u64, so the Nat-level CrustToken theorem applies with
    no wraparound. -/
theorem conserves_u64 (m8 m64 : Mem) (h : accepts m8 m64) :
    (srcBal m64 - amount m64) + (dstBal m64 + amount m64) = srcBal m64 + dstBal m64 ∧
    dstBal m64 + amount m64 ≤ W - 1 ∧ srcBal m64 - amount m64 ≤ srcBal m64 :=
  ⟨Crust.Token.conserves _ _ _ _ _ h.2.2, Crust.Token.credit_bounded _ _ _ _ _ h.2.2, by omega⟩

/-- R5: the source nonce advances by exactly one and cannot wrap. -/
theorem nonce_step (m8 m64 : Mem) (h : accepts m8 m64) :
    (A+88+80, srcNonce m64 + 1) ∈ specWrites m64 ∧ srcNonce m64 + 1 ≤ W - 1 :=
  ⟨by simp [specWrites], Crust.Token.nonce_bounded _ _ _ _ _ h.2.2⟩

/-- Replay: an instruction carrying a stale nonce is rejected without writes. -/
theorem stale_nonce_rejected (m8 m64 : Mem) (hw : WordMem m64)
    (h : srcNonce m64 ≠ ixNonce m64) : execute m8 m64 = some (1, []) :=
  reject_unchanged m8 m64 hw (fun a => h a.2.1.2.2.2)

/-- Overdraft: an amount above the source balance is rejected without writes. -/
theorem overdraft_rejected (m8 m64 : Mem) (hw : WordMem m64)
    (h : srcBal m64 < amount m64) : execute m8 m64 = some (1, []) :=
  reject_unchanged m8 m64 hw (fun a => Crust.Token.insufficient_denied _ _ _ _ _ h a.2.2)

/-- Run an image only if its bytes are exactly the modeled encoding. -/
def runImage (bytes : List Nat) (m8 m64 : Mem) : Option (Nat × Writes) :=
  if bytes = canonicalElf then execute m8 m64 else none

#print axioms accesses_in_bounds
#print axioms loads_before_stores
#print axioms r1_preserved
#print axioms jumps_to_exit
#print axioms guards_iff
#print axioms execute_spec
#print axioms reject_unchanged
#print axioms frame
#print axioms conserves_u64
#print axioms nonce_step
#print axioms stale_nonce_rejected
#print axioms overdraft_rejected

end Crust.Ctc1Refine
