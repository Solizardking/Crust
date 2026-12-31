/-!
# The commitment of a card

A commitment is a list of fields, each written as a 4-byte little-endian length and then its bytes.
`read_write` and `write_read` say that every valid commitment has exactly one spelling, and every spelling one meaning.
The functions here are the ones that the checker runs.
-/
namespace PassportNft

abbrev Bytes := List UInt8

def u32 (n : Nat) : Bytes :=
  [UInt8.ofNat n, UInt8.ofNat (n / 256), UInt8.ofNat (n / 65536), UInt8.ofNat (n / 16777216)]

def readU32 : Bytes → Option (Nat × Bytes)
  | a :: b :: c :: d :: rest => some (a.toNat + 256 * b.toNat + 65536 * c.toNat + 16777216 * d.toNat, rest)
  | _ => none

theorem readU32_u32 {n : Nat} (h : n < 2 ^ 32) (rest : Bytes) : readU32 (u32 n ++ rest) = some (n, rest) := by
  simp only [u32, readU32, List.cons_append, List.nil_append, UInt8.toNat_ofNat']
  congr 2
  omega

theorem u32_readU32 {bs rest : Bytes} {n : Nat} (h : readU32 bs = some (n, rest)) : bs = u32 n ++ rest ∧ n < 2 ^ 32 := by
  match bs with
  | a :: b :: c :: d :: tl =>
    simp only [readU32, Option.some.injEq, Prod.mk.injEq] at h
    obtain ⟨h, rfl⟩ := h
    have ha := a.toNat_lt; have hb := b.toNat_lt; have hc := c.toNat_lt; have hd := d.toNat_lt
    refine ⟨?_, by omega⟩
    simp only [u32, List.cons_append, List.nil_append, List.cons.injEq, and_true]
    refine ⟨?_, ?_, ?_, ?_⟩ <;> apply UInt8.toNat_inj.mp <;> simp only [UInt8.toNat_ofNat'] <;> omega
  | [] | [_] | [_, _] | [_, _, _] => simp [readU32] at h

/-- One field: its length, then its bytes. -/
def writeField (f : Bytes) : Bytes := u32 f.length ++ f

def readField (bs : Bytes) : Option (Bytes × Bytes) :=
  match readU32 bs with
  | some (n, rest) => if n ≤ rest.length then some (rest.take n, rest.drop n) else none
  | none => none

theorem readField_writeField {f : Bytes} (h : f.length < 2 ^ 32) (rest : Bytes) :
    readField (writeField f ++ rest) = some (f, rest) := by
  simp [readField, writeField, List.append_assoc, readU32_u32 h]

theorem writeField_readField {bs f rest : Bytes} (h : readField bs = some (f, rest)) :
    bs = writeField f ++ rest ∧ f.length < 2 ^ 32 := by
  unfold readField at h
  split at h
  · rename_i n tl hn
    obtain ⟨rfl, hlt⟩ := u32_readU32 hn
    split at h
    · rename_i hle
      simp only [Option.some.injEq, Prod.mk.injEq] at h
      obtain ⟨rfl, rfl⟩ := h
      have : (tl.take n).length = n := by simp [List.length_take]; omega
      exact ⟨by simp [writeField, this, List.append_assoc], by omega⟩
    · simp at h
  · simp at h

def write : List Bytes → Bytes
  | [] => []
  | f :: fs => writeField f ++ write fs

/-- Read exactly `k` fields and nothing after them. -/
def read : Nat → Bytes → Option (List Bytes)
  | 0, [] => some []
  | 0, _ :: _ => none
  | k + 1, bs => match readField bs with
    | some (f, rest) => (read k rest).map (f :: ·)
    | none => none

theorem read_write {fs : List Bytes} (h : ∀ f ∈ fs, f.length < 2 ^ 32) : read fs.length (write fs) = some fs := by
  induction fs with
  | nil => rfl
  | cons f fs ih =>
    simp only [List.length_cons, read, write, readField_writeField (h f (by simp))]
    rw [ih fun g hg => h g (by simp [hg])]; rfl

theorem write_read {k : Nat} {bs : Bytes} {fs : List Bytes} (h : read k bs = some fs) :
    bs = write fs ∧ fs.length = k ∧ ∀ f ∈ fs, f.length < 2 ^ 32 := by
  induction k generalizing bs fs with
  | zero => cases bs <;> simp [read] at h; subst h; simp [write]
  | succ k ih =>
    simp only [read] at h
    split at h
    · rename_i f rest hf
      simp only [Option.map_eq_some_iff] at h
      obtain ⟨gs, hgs, rfl⟩ := h
      obtain ⟨rfl, hl⟩ := writeField_readField hf
      obtain ⟨rfl, rfl, hall⟩ := ih hgs
      exact ⟨rfl, rfl, by simpa using ⟨hl, hall⟩⟩
    · simp at h

/-! ## The commitment itself -/

/-- What a card commits to. Every field is bytes; `valid` gives the exact sizes. -/
structure Commitment where
  origin : Bytes      -- [0] in the public catalog, [1] made by anyone, nobody checked it
  passport : Bytes    -- the passport's own SHA-256
  title : Bytes
  repository : Bytes
  revision : Bytes    -- a Git commit, 20 bytes
  kind : Bytes        -- 1 byte
  artifact : Bytes    -- the program's SHA-256, or empty
  status : Bytes      -- one byte for each of the eight checks, in order
  receipts : Bytes    -- the SHA-256 of each receipt, in order
  scope : Bytes       -- SHA-256 of the claim, result, rules, assumptions, tools and what is not shown
  renderer : Bytes
  art : Bytes         -- SHA-256 of the picture
deriving DecidableEq, Repr

namespace Commitment

/-- "crust/passport-nft/v1": it keeps these bytes from ever being read as something else. -/
def tag : Bytes :=
  [99, 114, 117, 115, 116, 47, 112, 97, 115, 115, 112, 111, 114, 116, 45, 110, 102, 116, 47, 118, 49]

def fields (c : Commitment) : List Bytes :=
  [tag, c.origin, c.passport, c.title, c.repository, c.revision, c.kind, c.artifact, c.status, c.receipts, c.scope, c.renderer, c.art]

def ofFields : List Bytes → Option Commitment
  | [t, a, b, c, d, e, f, g, h, i, j, k, l] => if t = tag then some ⟨a, b, c, d, e, f, g, h, i, j, k, l⟩ else none
  | _ => none

def valid (c : Commitment) : Bool :=
  (c.origin == [0] || c.origin == [1]) && c.passport.length == 32 && (0 < c.title.length && c.title.length ≤ 200)
    && (0 < c.repository.length && c.repository.length ≤ 200) && c.revision.length == 20
    && (c.kind.length == 1 && c.kind.all (· < 8)) && (c.artifact.length == 0 || c.artifact.length == 32)
    && (c.status.length == 8 && c.status.all (· < 8)) && (c.receipts.length % 32 == 0 && c.receipts.length ≤ 1024)
    && c.scope.length == 32 && (0 < c.renderer.length && c.renderer.length ≤ 64) && c.art.length == 32

def encode (c : Commitment) : Bytes := write c.fields

def decode (bs : Bytes) : Option Commitment :=
  match (read 13 bs).bind ofFields with
  | some c => if c.valid then some c else none
  | none => none

theorem valid_small {c : Commitment} (h : c.valid = true) : ∀ f ∈ c.fields, f.length < 2 ^ 32 := by
  simp only [valid, Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq, decide_eq_true_eq] at h
  have ht : tag.length < 2 ^ 32 := by decide
  have ho : c.origin.length = 1 := by rcases h with ⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨h | h, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩, _⟩ <;> rw [h] <;> rfl
  intro f hf
  simp only [fields, List.mem_cons, List.not_mem_nil, or_false] at hf
  rcases hf with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> omega

/-- Writing and reading gives the same commitment back. -/
theorem decode_encode {c : Commitment} (h : c.valid = true) : decode (encode c) = some c := by
  have : read 13 (write c.fields) = some c.fields := read_write (valid_small h)
  unfold decode encode
  rw [this]
  simp [fields, ofFields, h]

/-- Bytes that are accepted are the only spelling of what they say: no second version, nothing left over. -/
theorem encode_decode {bs : Bytes} {c : Commitment} (h : decode bs = some c) : encode c = bs ∧ c.valid = true := by
  unfold decode at h
  split at h
  · rename_i d hd
    split at h
    · rename_i hv
      obtain rfl : d = c := by simpa using h
      simp only [Option.bind_eq_some_iff] at hd
      obtain ⟨fs, hfs, hof⟩ := hd
      obtain ⟨rfl, -, -⟩ := write_read hfs
      refine ⟨?_, hv⟩
      unfold ofFields at hof
      split at hof
      · split at hof
        · rename_i ht
          obtain rfl := by simpa using hof
          simp [encode, fields, ht]
        · simp at hof
      · simp at hof
    · simp at h
  · simp at h

/-- Change any field and the bytes change. -/
theorem encode_inj {c d : Commitment} (hc : c.valid = true) (hd : d.valid = true) (h : encode c = encode d) : c = d := by
  have := decode_encode hc
  rw [h, decode_encode hd] at this
  simpa using this.symm

/-- `H` stands for SHA-256. Nothing is proved about it: that these two inputs don't collide is a stated assumption. -/
theorem digest_binds {D : Type} (H : Bytes → D) {c d : Commitment} (hc : c.valid = true) (hd : d.valid = true)
    (noCollision : H (encode c) = H (encode d) → encode c = encode d) (h : H (encode c) = H (encode d)) : c = d :=
  encode_inj hc hd (noCollision h)

end Commitment
end PassportNft
