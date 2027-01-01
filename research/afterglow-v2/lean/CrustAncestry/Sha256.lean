/-!
# SHA-256 (FIPS 180-4) on lists of bytes

Written out so that the checker can run. Only the length of the result is proved here. That the bytes
are those of SHA-256 is compared with other implementations, not proved.
-/
namespace CrustAncestry.Sha256

def K : Array UInt32 := #[
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]

structure St where
  (a b c d e f g h : UInt32)

def rot (x n : UInt32) : UInt32 := (x >>> n) ||| (x <<< (32 - n))

def pad (m : List Nat) : List Nat :=
  let bits := 8 * m.length
  m ++ 128 :: List.replicate ((119 - m.length % 64) % 64) 0 ++ (List.range 8).map fun i => bits / 256 ^ (7 - i) % 256

def word (m : Array Nat) (i : Nat) : UInt32 :=
  UInt32.ofNat (((m.getD i 0 * 256 + m.getD (i + 1) 0) * 256 + m.getD (i + 2) 0) * 256 + m.getD (i + 3) 0)

def schedule (m : Array Nat) (at' : Nat) : Array UInt32 :=
  (List.range 48).foldl (init := ((List.range 16).map fun i => word m (at' + 4 * i)).toArray) fun w i =>
    let x := w.getD (i + 1) 0; let y := w.getD (i + 14) 0
    w.push (w.getD i 0 + (rot x 7 ^^^ rot x 18 ^^^ (x >>> 3)) + w.getD (i + 9) 0 + (rot y 17 ^^^ rot y 19 ^^^ (y >>> 10)))

def round (w : Array UInt32) (s : St) (i : Nat) : St :=
  let t1 := s.h + (rot s.e 6 ^^^ rot s.e 11 ^^^ rot s.e 25) + ((s.e &&& s.f) ^^^ (~~~s.e &&& s.g)) + K.getD i 0 + w.getD i 0
  let t2 := (rot s.a 2 ^^^ rot s.a 13 ^^^ rot s.a 22) + ((s.a &&& s.b) ^^^ (s.a &&& s.c) ^^^ (s.b &&& s.c))
  ⟨t1 + t2, s.a, s.b, s.c, s.d + t1, s.e, s.f, s.g⟩

def chunk (m : Array Nat) (s : St) (i : Nat) : St :=
  let w := schedule m (64 * i)
  let r := (List.range 64).foldl (round w) s
  ⟨s.a + r.a, s.b + r.b, s.c + r.c, s.d + r.d, s.e + r.e, s.f + r.f, s.g + r.g, s.h + r.h⟩

def bytes (x : UInt32) : List Nat :=
  [x.toNat / 16777216 % 256, x.toNat / 65536 % 256, x.toNat / 256 % 256, x.toNat % 256]

def out (s : St) : List Nat :=
  bytes s.a ++ bytes s.b ++ bytes s.c ++ bytes s.d ++ bytes s.e ++ bytes s.f ++ bytes s.g ++ bytes s.h

def start : St := ⟨0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19⟩

def sha256 (m : List Nat) : List Nat :=
  let p := (pad m).toArray
  out ((List.range (p.size / 64)).foldl (chunk p) start)

theorem sha256_length (m : List Nat) : (sha256 m).length = 32 := by
  simp [sha256, out, bytes]

end CrustAncestry.Sha256
