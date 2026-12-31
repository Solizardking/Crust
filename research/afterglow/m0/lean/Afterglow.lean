import Lean

namespace CrustAfterglow

/-- Each element is one weight in an already authenticated, unique eligible universe.
    Boolean flags represent membership in two signer sets, not signature verification. -/
structure Entry where
  weight : Nat
  a : Bool
  b : Bool

def total : List Entry → Nat
  | [] => 0
  | e :: es => e.weight + total es

def stakeA : List Entry → Nat
  | [] => 0
  | e :: es => (if e.a then e.weight else 0) + stakeA es

def stakeB : List Entry → Nat
  | [] => 0
  | e :: es => (if e.b then e.weight else 0) + stakeB es

def overlap : List Entry → Nat
  | [] => 0
  | e :: es => (if e.a && e.b then e.weight else 0) + overlap es

theorem weighted_intersection (xs : List Entry) :
    stakeA xs + stakeB xs ≤ total xs + overlap xs := by
  induction xs with
  | nil => simp [stakeA, stakeB, total, overlap]
  | cons e es ih =>
    cases e with
    | mk w a b =>
      cases a <;> cases b <;> simp [stakeA, stakeB, total, overlap] <;> omega

theorem fast_fast (xs : List Entry)
    (ha : 4 * total xs ≤ 5 * stakeA xs)
    (hb : 4 * total xs ≤ 5 * stakeB xs) :
    3 * total xs ≤ 5 * overlap xs := by
  have h := weighted_intersection xs
  omega

theorem fast_fallback (xs : List Entry)
    (ha : 4 * total xs ≤ 5 * stakeA xs)
    (hb : 3 * total xs ≤ 5 * stakeB xs) :
    2 * total xs ≤ 5 * overlap xs := by
  have h := weighted_intersection xs
  omega

theorem fallback_fallback (xs : List Entry)
    (ha : 3 * total xs ≤ 5 * stakeA xs)
    (hb : 3 * total xs ≤ 5 * stakeB xs) :
    total xs ≤ 5 * overlap xs := by
  have h := weighted_intersection xs
  omega

theorem tower_strict_overlap (xs : List Entry)
    (ha : 2 * total xs < 3 * stakeA xs)
    (hb : 2 * total xs < 3 * stakeB xs) :
    total xs < 3 * overlap xs := by
  have h := weighted_intersection xs
  omega

/-- A fast-fast pair cannot have an overlap whose weight is at most 20% of
    positive total stake. This is arithmetic, not a Votor consensus theorem. -/
theorem fast_fast_not_only_twenty_percent (xs : List Entry)
    (ht : 0 < total xs)
    (ha : 4 * total xs ≤ 5 * stakeA xs)
    (hb : 4 * total xs ≤ 5 * stakeB xs) :
    ¬ 5 * overlap xs ≤ total xs := by
  have h := fast_fast xs ha hb
  omega

#print axioms weighted_intersection
#print axioms fast_fast
#print axioms fast_fallback
#print axioms fallback_fallback
#print axioms tower_strict_overlap
#print axioms fast_fast_not_only_twenty_percent
end CrustAfterglow
