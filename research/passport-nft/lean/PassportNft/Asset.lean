import PassportNft.Codec
/-!
# The Metaplex Core asset, byte for byte

Only two shapes are read: a plain asset whose update authority is one address, and the same with the
`ImmutableMetadata` plugin. Anything else, even if Core accepts it, is refused as unsupported.
This describes account bytes. It is not a proof about the Core program.
-/
namespace PassportNft

structure Asset where
  owner : Bytes
  authority : Bytes
  name : Bytes
  uri : Bytes
  locked : Bool
deriving DecidableEq, Repr

namespace Asset

def u64 (n : Nat) : Bytes := u32 n ++ [0, 0, 0, 0]

/-- What Core writes after an asset of `n` bytes when its only plugin is `ImmutableMetadata`, held by the update authority. -/
def lock (n : Nat) : Bytes := [3] ++ u64 (n + 10) ++ [12] ++ [4, 1, 0, 0, 0, 12, 2] ++ u64 (n + 9) ++ [0, 0, 0, 0]

def plain (a : Asset) : Bytes :=
  1 :: (a.owner ++ 1 :: (a.authority ++ writeField a.name ++ writeField a.uri ++ [0]))

def write (a : Asset) : Bytes := a.plain ++ if a.locked then lock a.plain.length else []

def valid (a : Asset) : Bool :=
  a.owner.length == 32 && a.authority.length == 32 && decide (a.name.length < 2 ^ 32) && decide (a.uri.length < 2 ^ 32)

def split (n : Nat) (bs : Bytes) : Option (Bytes × Bytes) :=
  if n ≤ bs.length then some (bs.take n, bs.drop n) else none

theorem split_append {a rest : Bytes} {n : Nat} (h : a.length = n) : split n (a ++ rest) = some (a, rest) := by
  subst h; simp [split]

theorem append_split {bs a rest : Bytes} {n : Nat} (h : split n bs = some (a, rest)) : bs = a ++ rest ∧ a.length = n := by
  unfold split at h
  split at h
  · simp only [Option.some.injEq, Prod.mk.injEq] at h
    obtain ⟨rfl, rfl⟩ := h
    exact ⟨by simp, by simp; omega⟩
  · simp at h

def expect (b : UInt8) : Bytes → Option Bytes
  | x :: rest => if x = b then some rest else none
  | [] => none

theorem expect_cons (b : UInt8) (rest : Bytes) : expect b (b :: rest) = some rest := by simp [expect]

theorem cons_expect {b : UInt8} {bs rest : Bytes} (h : expect b bs = some rest) : bs = b :: rest := by
  cases bs with
  | nil => simp [expect] at h
  | cons x t => simp only [expect] at h; split at h <;> simp_all

def readBody (bs : Bytes) : Option (Bytes × Bytes × Bytes × Bytes × Bytes) :=
  (expect 1 bs).bind fun bs => (split 32 bs).bind fun (owner, bs) =>
  (expect 1 bs).bind fun bs => (split 32 bs).bind fun (authority, bs) =>
  (readField bs).bind fun (name, bs) => (readField bs).bind fun (uri, bs) =>
  (expect 0 bs).map fun rest => (owner, authority, name, uri, rest)

def read (bs : Bytes) : Option Asset :=
  match readBody bs with
  | some (owner, authority, name, uri, rest) =>
    let a : Asset := ⟨owner, authority, name, uri, false⟩
    if rest = [] then some a else if rest = lock a.plain.length then some { a with locked := true } else none
  | none => none

theorem readBody_plain {a : Asset} (h : a.valid = true) (rest : Bytes) :
    readBody (a.plain ++ rest) = some (a.owner, a.authority, a.name, a.uri, rest) := by
  simp only [valid, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h
  obtain ⟨⟨⟨ho, ha⟩, hn⟩, hu⟩ := h
  have e : a.plain ++ rest = 1 :: (a.owner ++ 1 :: (a.authority ++ (writeField a.name ++ (writeField a.uri ++ 0 :: rest)))) := by
    simp [plain, List.append_assoc]
  simp [e, readBody, expect_cons, split_append ho, split_append ha, readField_writeField hn, readField_writeField hu]

theorem plain_readBody {bs o au n u rest : Bytes} (h : readBody bs = some (o, au, n, u, rest)) :
    bs = (Asset.mk o au n u false).plain ++ rest ∧ (Asset.mk o au n u false).valid = true := by
  simp only [readBody, Option.bind_eq_some_iff, Option.map_eq_some_iff, Prod.exists, Prod.mk.injEq] at h
  obtain ⟨_, h1, _, _, h2, _, h3, _, _, h4, _, _, h5, _, _, h6, _, h7, rfl, rfl, rfl, rfl, rfl⟩ := h
  obtain rfl := cons_expect h1
  obtain ⟨rfl, lo⟩ := append_split h2
  obtain rfl := cons_expect h3
  obtain ⟨rfl, la⟩ := append_split h4
  obtain ⟨rfl, ln⟩ := writeField_readField h5
  obtain ⟨rfl, lu⟩ := writeField_readField h6
  obtain rfl := cons_expect h7
  exact ⟨by simp [plain, List.append_assoc], by simp [valid, lo, la]; omega⟩

/-- Reading what was written gives the asset back. -/
theorem read_write {a : Asset} (h : a.valid = true) : read a.write = some a := by
  have hp : a.plain = (Asset.mk a.owner a.authority a.name a.uri false).plain := rfl
  unfold read write
  rw [readBody_plain h]
  cases ha : a.locked with
  | false => cases a; simp_all
  | true =>
    have : lock a.plain.length ≠ [] := by simp [lock]
    simp only [ite_true, ite_eq_right this, ← hp]
    cases a; simp_all

/-- Account bytes that are accepted have one meaning, and nothing extra is hidden in them. -/
theorem write_read {bs : Bytes} {a : Asset} (h : read bs = some a) : a.write = bs ∧ a.valid = true := by
  unfold read at h
  split at h
  · rename_i o au n u rest hb
    obtain ⟨rfl, hv⟩ := plain_readBody hb
    dsimp only at h
    split at h
    · rename_i hr; obtain rfl := by simpa using h
      exact ⟨by simp [write, hr], hv⟩
    · split at h
      · rename_i hr; obtain rfl := by simpa using h
        exact ⟨by simp [write, hr, plain], hv⟩
      · simp at h
  · simp at h

end Asset
end PassportNft
