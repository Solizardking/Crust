import PassportNft.Asset
/-!
# When a card on the network is the real one

`H` stands for SHA-256 throughout. No theorem assumes that it never collides; where that matters, the two
files that must not collide are named in the statement.
-/
namespace PassportNft

/-- The one line that a card may print about its evidence. -/
inductive Headline | unreviewed | refuted | repeated | exactBytes | model | run | record
deriving DecidableEq, Repr

namespace Commitment

/-- State `s` of check `i`. States: 0 checked, 1 repeated, 2 recorded, 3 observed, 4 refuted, 5 unknown, 6 not run, 7 doesn't apply. -/
def has (c : Commitment) (i : Nat) (states : List UInt8) : Bool :=
  match c.status[i]? with
  | some s => states.contains s
  | none => false

def headline (c : Commitment) : Headline :=
  if c.origin ≠ [0] then .unreviewed
  else if c.kind = [3] then .refuted
  else if c.has 5 [1] then .repeated
  else if c.has 3 [0, 1, 2] then .exactBytes
  else if c.has 2 [0, 1, 2] then .model
  else if c.has 4 [0, 1, 2] then .run
  else .record

/-- "Repeated by someone else" is printed only when the passport's own check says so, and never on a card that nobody reviewed. -/
theorem repeated_needs_replay {c : Commitment} (h : c.headline = .repeated) : c.origin = [0] ∧ c.status[5]? = some 1 := by
  have key : c.origin = [0] ∧ c.has 5 [1] = true := by
    constructor
    · refine Decidable.byContradiction fun ho => ?_; simp [headline, ho] at h
    · refine Decidable.byContradiction fun hr => ?_
      unfold headline at h
      rw [Bool.not_eq_true] at hr
      simp only [hr, Bool.false_eq_true, ite_false] at h
      repeat (split at h <;> try exact absurd h (by decide))
  refine ⟨key.1, ?_⟩
  have hr := key.2
  unfold has at hr
  split at hr
  · rename_i s hs; simp at hr; rw [hs, hr]
  · simp at hr

theorem unreviewed_stays_unreviewed {c : Commitment} (h : c.origin ≠ [0]) : c.headline = .unreviewed := by simp [headline, h]

end Commitment

/-! ## The metadata file -/

def hexDigit (n : UInt8) : UInt8 := if n < 10 then 48 + n else 87 + n
def hex (bs : Bytes) : Bytes := bs.flatMap fun b => [hexDigit (b / 16), hexDigit (b % 16)]
def unhexDigit (c : UInt8) : Option UInt8 :=
  if 48 ≤ c ∧ c ≤ 57 then some (c - 48) else if 97 ≤ c ∧ c ≤ 102 then some (c - 87) else none
def unhex : Bytes → Option Bytes
  | [] => some []
  | a :: b :: rest => do return ((← unhexDigit a) * 16 + (← unhexDigit b)) :: (← unhex rest)
  | [_] => none

/-- The file ends with `"commitment":"<hex>"}` and a newline. This reads the hex between the last two quotes. -/
def committed (json : Bytes) : Option Commitment :=
  match json.reverse with
  | 10 :: 125 :: 34 :: rest => (unhex (rest.takeWhile (· ≠ 34)).reverse).bind Commitment.decode
  | _ => none

/-- What Crust publishes about one card. -/
structure Expected where
  genesis : Bytes
  program : Bytes
  issuer : Bytes
  name : Bytes
  base : Bytes          -- the address of the folder that holds the files
deriving DecidableEq

/-- What was read back. `owner` is the program that owns the account, not the collector. -/
structure Seen where
  genesis : Bytes
  owner : Bytes
  account : Bytes
  json : Bytes
  art : Bytes

def uriOf (H : Bytes → Bytes) (e : Expected) (json : Bytes) : Bytes := e.base ++ hex (H json) ++ [46, 106, 115, 111, 110]

/-- The whole decision. Whatever is missing, malformed or unknown gives `none`. -/
def verify (H : Bytes → Bytes) (e : Expected) (s : Seen) : Option (Asset × Commitment) :=
  match Asset.read s.account, committed s.json with
  | some a, some c =>
    if s.genesis = e.genesis ∧ s.owner = e.program ∧ a.authority = e.issuer ∧ a.name = e.name ∧ a.uri = uriOf H e s.json ∧ c.art = H s.art
    then some (a, c) else none
  | _, _ => none

theorem verify_iff {H : Bytes → Bytes} {e : Expected} {s : Seen} {a : Asset} {c : Commitment} :
    verify H e s = some (a, c) ↔ Asset.read s.account = some a ∧ committed s.json = some c ∧ s.genesis = e.genesis ∧ s.owner = e.program ∧
      a.authority = e.issuer ∧ a.name = e.name ∧ a.uri = uriOf H e s.json ∧ c.art = H s.art := by
  unfold verify
  split
  · rename_i ha hc
    simp only [ha, hc, Option.some.injEq]
    split
    · rename_i h; constructor
      · intro hh; simp only [Option.some.injEq, Prod.mk.injEq] at hh; obtain ⟨rfl, rfl⟩ := hh; exact ⟨rfl, rfl, h⟩
      · rintro ⟨rfl, rfl, -⟩; rfl
    · rename_i h; constructor
      · intro hh; simp at hh
      · rintro ⟨rfl, rfl, h'⟩; exact absurd h' h
  · rename_i hn
    constructor
    · intro h; simp at h
    · rintro ⟨ha, hc, -⟩; exact absurd hc (hn a c ha)

theorem committed_valid {json : Bytes} {c : Commitment} (h : committed json = some c) : c.valid = true := by
  unfold committed at h
  split at h
  · simp only [Option.bind_eq_some_iff] at h
    obtain ⟨_, _, h⟩ := h
    exact (Commitment.encode_decode h).2
  · simp at h

theorem wrong_network {H e s} (h : s.genesis ≠ e.genesis) : verify H e s = none := by
  cases hv : verify H e s with
  | none => rfl
  | some p => exact absurd (verify_iff.mp hv).2.2.1 h

theorem wrong_program {H e s} (h : s.owner ≠ e.program) : verify H e s = none := by
  cases hv : verify H e s with
  | none => rfl
  | some p => exact absurd (verify_iff.mp hv).2.2.2.1 h

/-- A perfect copy of the picture and the metadata, minted by someone else, is refused. -/
theorem copy_refused {H e s a} (ha : Asset.read s.account = some a) (h : a.authority ≠ e.issuer) : verify H e s = none := by
  cases hv : verify H e s with
  | none => rfl
  | some p =>
    obtain ⟨h1, -, -, -, h5, -⟩ := verify_iff.mp hv
    obtain rfl : a = p.1 := by rw [ha] at h1; simpa using h1
    exact absurd h5 h

theorem hexDigit_inj : ∀ a b : UInt8, a < 16 → b < 16 → hexDigit a = hexDigit b → a = b := by decide +kernel

theorem hex_inj : ∀ {a b : Bytes}, hex a = hex b → a = b
  | [], [], _ => rfl
  | [], _ :: _, h => by simp [hex] at h
  | _ :: _, [], h => by simp [hex] at h
  | x :: xs, y :: ys, h => by
    simp only [hex, List.flatMap_cons, List.cons_append, List.nil_append, List.cons.injEq] at h
    obtain ⟨h1, h2, h3⟩ := h
    have lt16 (z : UInt8) : z / 16 < 16 ∧ z % 16 < 16 := by
      constructor <;> rw [UInt8.lt_iff_toNat_lt] <;> simp <;> have := z.toNat_lt <;> omega
    have e1 := hexDigit_inj _ _ (lt16 x).1 (lt16 y).1 h1
    have e2 := hexDigit_inj _ _ (lt16 x).2 (lt16 y).2 h2
    have : x = y := by
      apply UInt8.toNat_inj.mp
      have e1 := congrArg UInt8.toNat e1; have e2 := congrArg UInt8.toNat e2
      simp at e1 e2; omega
    rw [this, hex_inj (a := xs) (b := ys) h3]

/-- One asset, one meaning: if the same account passes with two sets of files, the metadata and the picture are the same,
unless SHA-256 collides on exactly those files. -/
theorem one_card {H e s t p q} (hs : verify H e s = some p) (ht : verify H e t = some q) (same : s.account = t.account)
    (noJson : H s.json = H t.json → s.json = t.json) (noArt : H s.art = H t.art → s.art = t.art) :
    p = q ∧ s.json = t.json ∧ s.art = t.art := by
  obtain ⟨a1, c1, -, -, -, -, u1, r1⟩ := verify_iff.mp hs
  obtain ⟨a2, c2, -, -, -, -, u2, r2⟩ := verify_iff.mp ht
  have ea : p.1 = q.1 := by rw [same] at a1; exact Option.some.inj (a1.symm.trans a2)
  have eu : uriOf H e s.json = uriOf H e t.json := by rw [← u1, ← u2, ea]
  have ej : s.json = t.json := noJson (hex_inj (by simpa [uriOf] using eu))
  have ec : p.2 = q.2 := by rw [ej] at c1; exact Option.some.inj (c1.symm.trans c2)
  exact ⟨Prod.ext ea ec, ej, noArt (by rw [← r1, ← r2, ec])⟩

/-- Who holds the card changes nothing that the card says. -/
theorem holder_does_not_matter {H e s a c} (h : verify H e s = some (a, c)) {holder : Bytes} (hl : holder.length = 32) :
    verify H e { s with account := { a with owner := holder }.write } = some ({ a with owner := holder }, c) := by
  obtain ⟨ha, hc, hg, hp, hi, hn, hu, hr⟩ := verify_iff.mp h
  have hv := (Asset.write_read ha).2
  have : ({ a with owner := holder } : Asset).valid = true := by simp_all [Asset.valid]
  exact verify_iff.mpr ⟨Asset.read_write this, hc, hg, hp, hi, hn, hu, hr⟩

end PassportNft
