import CrustAfterglow.Votor
/-!
# Certificate admission

An executable model of what Agave 4.5.2 does with a certificate once the aggregate signature has
been checked: bitmap codec, rank lookup, exact stake threshold. The bytes that validators sign are
modelled too. The signature check itself is **not** modelled: its answer comes in as `sigOk`, and
what that answer is taken to mean is the explicit premise `bridge` of the theorems at the end.
-/
namespace CrustAfterglow

inductive Kind where
  | finalize | fast | notarize | notarFb | skip | genesis
deriving DecidableEq, Repr

/-- `CertificateType::threshold`. -/
def Kind.pct : Kind → Nat
  | .fast => 80 | .genesis => 82 | _ => 60
/-- Only these two may combine a vote with its fallback vote. -/
def Kind.mayFallback : Kind → Bool
  | .notarFb | .skip => true | _ => false

/-! ## The signed message -/

inductive Vote where
  | notar (slot : Nat) (block : List Nat) | finalize (slot : Nat) | skip (slot : Nat)
  | notarFb (slot : Nat) (block : List Nat) | skipFb (slot : Nat) | genesis (slot : Nat) (block : List Nat)
deriving DecidableEq

def le : Nat → Nat → List Nat
  | 0, _ => []
  | n + 1, x => x % 256 :: le n (x / 256)

theorem le_length (n x : Nat) : (le n x).length = n := by
  induction n generalizing x with
  | zero => rfl
  | succ n ih => simp [le, ih]

theorem le_inj (n : Nat) : ∀ x y, x < 256 ^ n → y < 256 ^ n → le n x = le n y → x = y := by
  induction n with
  | zero => intro x y hx hy _; simp at hx hy; omega
  | succ n ih =>
    intro x y hx hy h
    simp only [le, List.cons.injEq] at h
    rw [Nat.pow_succ] at hx hy
    have := ih _ _ (Nat.div_lt_of_lt_mul (by omega)) (Nat.div_lt_of_lt_mul (by omega)) h.2
    omega

def Vote.slot : Vote → Nat
  | .notar s _ | .finalize s | .skip s | .notarFb s _ | .skipFb s | .genesis s _ => s
def Vote.block : Vote → List Nat
  | .notar _ b | .notarFb _ b | .genesis _ b => b
  | _ => []
def Vote.tag : Vote → Nat
  | .notar .. => 1 | .finalize _ => 2 | .skip _ => 3 | .notarFb .. => 4 | .skipFb _ => 5 | .genesis .. => 6

/-- `get_vote_payload_to_sign`: kind, slot, block id where the vote has one, shred version. -/
def message (v : Vote) (shred : Nat) : List Nat := v.tag :: (le 8 v.slot ++ (v.block ++ le 2 shred))

/-- **Domain separation.** Votes that differ in kind, slot, block or network never share a message. -/
theorem message_inj (v v' : Vote) (n n' : Nat) (hs : v.slot < 2 ^ 64) (hs' : v'.slot < 2 ^ 64)
    (hn : n < 2 ^ 16) (hn' : n' < 2 ^ 16) (h : message v n = message v' n') : v = v' ∧ n = n' := by
  simp only [message, List.cons.injEq] at h
  obtain ⟨ht, h⟩ := h
  obtain ⟨h1, h⟩ := List.append_inj h (by simp [le_length])
  obtain ⟨h2, h3⟩ := List.append_inj' h (by simp [le_length])
  have e1 := le_inj 8 _ _ (by simpa using hs) (by simpa using hs') h1
  have e2 := le_inj 2 _ _ (by simpa using hn) (by simpa using hn') h3
  refine ⟨?_, e2⟩
  cases v <;> cases v' <;> simp_all [Vote.tag, Vote.slot, Vote.block]

/-- The messages of a certificate: one, or a vote and its fallback. -/
def Kind.votes (slot : Nat) (block : List Nat) : Kind → List Vote
  | .finalize => [.finalize slot]
  | .fast | .notarize => [.notar slot block]
  | .notarFb => [.notar slot block, .notarFb slot block]
  | .skip => [.skip slot, .skipFb slot]
  | .genesis => [.genesis slot block]

/-! ## The bitmap -/

inductive Refusal where
  | short | encoding | corrupt | base | rank | empty | signature | stake
deriving DecidableEq, Repr

/-- Base 2 has 8 marks in a byte, base 3 has 5. -/
def perByte (base : Nat) : Nat := if base = 2 then 8 else 5

/-- Per rank: 0 not signed, 1 the vote, 2 the fallback vote. -/
structure Marks where
  base : Nat
  len : Nat
  payload : List Nat

def Marks.at (m : Marks) (r : Nat) : Nat :=
  if r < m.len then m.payload.getD (r / perByte m.base) 0 / m.base ^ (r % perByte m.base) % m.base else 0
def Marks.signed (m : Marks) (r : Nat) : Bool := m.at r != 0

def decode (max : Nat) : List Nat → Except Refusal Marks
  | version :: lo :: hi :: payload =>
    if version > 1 then .error .encoding else
    let base := version + 2; let len := lo + 256 * hi
    if len > max ∨ payload.length ≠ (len + perByte base - 1) / perByte base then .error .corrupt
    else .ok ⟨base, len, payload⟩
  | _ => .error .short

/-! ## Admission -/

def stakeAt (table : List Nat) (r : Nat) : Nat := table.getD r 0
def weight (table : List Nat) (m : Marks) : Nat := wt (stakeAt table) m.signed (List.range table.length)

/-- `verify_certificate`, in its order of checks. `table` is the stake by rank. -/
def admit (table : List Nat) (max : Nat) (kind : Kind) (bitmap : List Nat) (sigOk : Bool) :
    Except Refusal Nat :=
  match decode max bitmap with
  | .error e => .error e
  | .ok m =>
    if m.base = 3 ∧ kind.mayFallback = false then .error .base
    else if (List.range m.len).any (fun r => m.signed r && decide (table.length ≤ r)) then .error .rank
    else if (List.range m.len).all (fun r => !m.signed r) then .error .empty
    else if sigOk = false then .error .signature
    else if 100 * weight table m < kind.pct * total (stakeAt table) (List.range table.length) then .error .stake
    else .ok (weight table m)

/-- What admission means: every check held, and the weight is that of the distinct marked ranks. -/
theorem admit_sound {table max kind bitmap sigOk w} (h : admit table max kind bitmap sigOk = .ok w) :
    ∃ m, decode max bitmap = .ok m ∧ sigOk = true ∧ w = weight table m ∧
      (m.base = 3 → kind.mayFallback = true) ∧ (∀ r, m.signed r = true → r < table.length) ∧
      kind.pct * total (stakeAt table) (List.range table.length) ≤ 100 * w := by
  unfold admit at h
  split at h
  · simp at h
  rename_i m hm
  repeat' (split at h; · simp at h)
  rename_i h1 h2 h3 h4 h5
  simp only [Except.ok.injEq] at h
  refine ⟨m, hm, by simpa using h4, h.symm, ?_, ?_, by omega⟩
  · intro hb; cases hk : kind.mayFallback <;> simp_all
  · intro r hr
    have hl : r < m.len := by
      refine Decidable.byContradiction fun hn => ?_
      simp [Marks.signed, Marks.at, hn] at hr
    simp only [List.any_eq_true, not_exists, not_and, List.mem_range, Bool.and_eq_true, decide_eq_true_eq] at h2
    exact Nat.lt_of_not_le (h2 r hl hr)

/-- A mark is one digit, so nobody is counted for a vote and its fallback. -/
theorem mark_lt {max bitmap m} (h : decode max bitmap = .ok m) (r : Nat) : m.at r < 3 := by
  unfold decode at h
  split at h
  · split at h
    · simp at h
    · simp only at h
      split at h
      · simp at h
      · simp only [Except.ok.injEq] at h
        subst h
        simp only [Marks.at]
        split
        · exact Nat.lt_of_lt_of_le (Nat.mod_lt _ (by omega)) (by omega)
        · omega
  · simp at h

/-! ## From admitted certificates to Votor

`bridge` is what the BLS check is trusted for: if it accepts, everyone marked did sign. It is a premise,
not an axiom, and nothing in this package proves it. The voters of the model are the ranks, and the
stake table is the one that the caller authenticated. -/
section Bridge
open Votor
variable {B : Type} [DecidableEq B] {M : Votes Nat B} {table : List Nat} {max : Nat} {bitmap : List Nat}
  {ok : Bool} {w : Nat}

/-- The model speaks about the ranks and stakes of this table in slot `s`. -/
def Uses (M : Votes Nat B) (table : List Nat) (s : Nat) : Prop :=
  M.voters = List.range table.length ∧ M.stake s = stakeAt table

omit [DecidableEq B] in
private theorem admitted {kind : Kind} {s : Nat} {p : Nat → Bool} (hu : Uses M table s)
    (h : admit table max kind bitmap ok = .ok w)
    (bridge : ok = true → ∀ m, decode max bitmap = .ok m → ∀ r, m.signed r = true → p r = true) :
    kind.pct * M.tot s ≤ 100 * M.w s p := by
  obtain ⟨m, hm, hok, hw, _, _, hpct⟩ := admit_sound h
  have := wt_mono (stakeAt table) m.signed p (List.range table.length) (fun r _ hr => bridge hok m hm r hr)
  simp only [Votes.tot, Votes.w, hu.1, hu.2]
  unfold weight at hw
  omega

omit [DecidableEq B] in
theorem admitted_fast {b : B} (hu : Uses M table (M.slot b)) (h : admit table max .fast bitmap ok = .ok w)
    (bridge : ok = true → ∀ m, decode max bitmap = .ok m → ∀ r, m.signed r = true → M.notar r b = true) :
    M.Finalized b := by
  have := admitted hu h bridge
  refine Or.inl ?_
  simp only [Kind.pct, Votes.CertFast] at *; omega

omit [DecidableEq B] in
theorem admitted_slow {b : B} {bitmap' : List Nat} {ok' : Bool} {w' : Nat} (hu : Uses M table (M.slot b))
    (h : admit table max .finalize bitmap ok = .ok w) (h' : admit table max .notarize bitmap' ok' = .ok w')
    (bridge : ok = true → ∀ m, decode max bitmap = .ok m → ∀ r, m.signed r = true → M.final r (M.slot b) = true)
    (bridge' : ok' = true → ∀ m, decode max bitmap' = .ok m → ∀ r, m.signed r = true → M.notar r b = true) :
    M.Finalized b := by
  have a := admitted hu h bridge
  have a' := admitted hu h' bridge'
  refine Or.inr ?_
  simp only [Kind.pct, Votes.CertFinal, Votes.CertNotar] at *; omega

/-- **Two receipts, one chain.** Two admitted fast certificates name blocks on one chain, given the
validator rules, less than 20% faulty stake, authentic tables and the signature bridge. -/
theorem fast_receipts_agree {when : Nat → B → Nat} (R : Rules M when) (F : FaultyBelow20 M) {b b' : B}
    {table' : List Nat} {max' : Nat} {bitmap' : List Nat} {ok' : Bool} {w' : Nat}
    (hu : Uses M table (M.slot b)) (hu' : Uses M table' (M.slot b'))
    (h : admit table max .fast bitmap ok = .ok w) (h' : admit table' max' .fast bitmap' ok' = .ok w')
    (br : ok = true → ∀ m, decode max bitmap = .ok m → ∀ r, m.signed r = true → M.notar r b = true)
    (br' : ok' = true → ∀ m, decode max' bitmap' = .ok m → ∀ r, m.signed r = true → M.notar r b' = true)
    (hg : M.slot M.genesis < M.slot b) (hle : M.slot b ≤ M.slot b') : Desc M b b' :=
  votor_safety R F (admitted_fast hu h br) (admitted_fast hu' h' br') hg hle
end Bridge

/-! ## Small checks, all on made-up tables -/
example : admit [60, 40] 2 .notarize [0, 2, 0, 1] true = .ok 60 := by rfl
example : admit [59, 41] 2 .notarize [0, 2, 0, 1] true = .error .stake := by rfl
example : admit [60, 40] 2 .fast [0, 2, 0, 1] true = .error .stake := by rfl
example : admit [60, 40] 2 .notarize [0, 2, 0, 1] false = .error .signature := by rfl
example : admit [60, 40] 2 .finalize [1, 2, 0, 1] true = .error .base := by rfl
example : admit [60, 40] 2 .skip [1, 2, 0, 7] true = .ok 100 := by rfl
example : admit [60, 40] 3 .skip [0, 3, 0, 4] true = .error .rank := by rfl
example : admit [60, 40] 2 .skip [0, 3, 0, 4] true = .error .corrupt := by rfl
example : admit [60, 40] 2 .skip [2, 2, 0, 1] true = .error .encoding := by rfl

end CrustAfterglow
