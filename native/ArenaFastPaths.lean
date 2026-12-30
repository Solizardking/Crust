import ArenaFast

/-! Written by verify/arena_fast_paths.py from the bytes of one program.
SHA-256 db49a71fdd74790b666ecf82c4edc00c2c794ffc94608cc2e38774e4426f8af0, 4080 bytes.
79 of 96 paths have a theorem. Without one: 1 for a pool of another length, 16 for the 128-bit division. -/

set_option linter.unusedVariables false

namespace ArenaFast

theorem path1 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h13 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x + a).toNat, (y - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))).toNat, 2, [a.toNat, ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (x + a).toNat, (y - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot x y a h9 h10 h11
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path2 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h13 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot x y a h9 h10 h11
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path3 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot x y a h9 h10 h11
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path4 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h13 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot x y a h9 h10 h11
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * y) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * y) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path5 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h17 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (x + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h13 h9 h14
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path6 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h17 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h13 h9 h14
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path7 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h13 h9 h14
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path8 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h13 h9 h14
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path9 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h13 h9 h14
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path10 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ¬ a.toNat = 0)
    (h15 : (x + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path11 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : ¬ a.toNat = 0)
    (h13 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h14 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path12 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ¬ ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ (((x + a) + y) >>> (43 : UInt64)).toNat = 0)
    (h12 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path13 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h14 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h16 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (x + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h12 h9 h13
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path14 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h14 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h16 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h12 h9 h13
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path15 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h14 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h15 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h12 h9 h13
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path16 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h14 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h15 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h12 h9 h13
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path17 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h14 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h15 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h12 h9 h13
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path18 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (x + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path19 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h13 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path20 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : ¬ (x + a).toNat ≤ a.toNat)
    (h10 : ((x + a) + y).toNat < y.toNat)
    (h11 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path21 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : (x + a).toNat ≤ a.toNat)
    (h10 : ¬ a.toNat = 0)
    (h11 : (x + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path22 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : ¬ flag.toNat = 0)
    (h9 : (x + a).toNat ≤ a.toNat)
    (h10 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path23 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : tag.toNat = 1)
    (h8 : flag.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 4, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path24 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h14 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))).toNat, (y + a).toNat, 2, [a.toNat, ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (y + a).toNat, (x - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot y x a h10 h11 h12
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path25 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h14 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot y x a h10 h11 h12
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path26 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h14 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot y x a h10 h11 h12
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path27 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat = 0)
    (h14 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := hot y x a h10 h11 h12
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))))
  generalize ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * x) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * x) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path28 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h18 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (y + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h14 h10 h15
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path29 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h18 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h14 h10 h15
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path30 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h14 h10 h15
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path31 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h14 h10 h15
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path32 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h14 h10 h15
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path33 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ¬ a.toNat = 0)
    (h16 : (y + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path34 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : ¬ a.toNat = 0)
    (h14 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h15 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path35 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ¬ ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ (((y + a) + x) >>> (43 : UInt64)).toNat = 0)
    (h13 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path36 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h17 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (y + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h13 h10 h14
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path37 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h17 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h13 h10 h14
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path38 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h13 h10 h14
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path39 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h13 h10 h14
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path40 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h15 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h16 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h13 h10 h14
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path41 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h14 : ¬ a.toNat = 0)
    (h15 : (y + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path42 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : ¬ a.toNat = 0)
    (h13 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h14 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path43 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : ¬ (y + a).toNat ≤ a.toNat)
    (h11 : ((y + a) + x).toNat < x.toNat)
    (h12 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path44 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : (y + a).toNat ≤ a.toNat)
    (h11 : ¬ a.toNat = 0)
    (h12 : (y + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path45 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : ¬ flag.toNat = 0)
    (h10 : (y + a).toNat ≤ a.toNat)
    (h11 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path46 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : tag.toNat = 2)
    (h9 : flag.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 4, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path47 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h18 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h19 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (y + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h15 h13 h16
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path48 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h18 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h19 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (y + a).toNat, (x - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h15 h13 h16
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path49 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h18 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h15 h13 h16
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path50 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h17 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h18 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h15 h13 h16
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path51 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ((((y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h17 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h18 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide y x a h15 h13 h16
  have k6 := below (net a.toNat) y.toNat x.toNat k2
  have k6' := empty (net a.toNat) y.toNat x.toNat
  have k7 := sub_word x (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (x % (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((x / (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (y + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize x - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat * x.toNat / (y.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path52 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h16 : ¬ a.toNat = 0)
    (h17 : (y + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path53 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h16 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path54 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : ¬ (y + a).toNat ≤ a.toNat)
    (h14 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path55 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : (y + a).toNat ≤ a.toNat)
    (h14 : ¬ a.toNat = 0)
    (h15 : (y + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path56 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : tag.toNat = 2)
    (h13 : (y + a).toNat ≤ a.toNat)
    (h14 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow y a
  have k3 := UInt64.toNat_add y a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := y.toNat_lt
  have kr := x.toNat_lt
  have ka := a.toNat_lt
  generalize y + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path57 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : ¬ tag.toNat = 1)
    (h12 : ¬ tag.toNat = 2)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 1, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path58 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h18 : ¬ tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, (x + a).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h14 h12 h15
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path59 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    (h18 : tag.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, flag.toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 2, [a.toNat, (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, (x + a).toNat, (y - (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))).toNat, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h14 h12 h15
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path60 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : ¬ (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat < b.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 5, flag.toNat, x.toNat, y.toNat, 3, [(((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat, b.toNat, 0, 0, 0]⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h14 h12 h15
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path61 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : ¬ a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 7, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h14 h12 h15
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path62 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ((((x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (3 : UInt64)) ||| (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) >>> (40 : UInt64)).toNat = 0)
    (h16 : (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))).toNat = 0)
    (h17 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩
      ∧ 0 < (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))).toNat := by
  simp only [amm, swap]
  obtain ⟨k1, k2, k3, k4, k5⟩ := wide x y a h14 h12 h15
  have k6 := below (net a.toNat) x.toNat y.toNat k2
  have k6' := empty (net a.toNat) x.toNat y.toNat
  have k7 := sub_word y (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))
  generalize (((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) + ((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) - ((((((((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)) >>> (20 : UInt64)) * (y % (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) <<< (20 : UInt64)) * (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))))) + ((y / (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) * (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64)))) = q at *
  generalize (x + (((a * (997 : UInt64)) + (999 : UInt64)) / (1000 : UInt64))) = d at *
  generalize y - q = left at *
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat * y.toNat / (x.toNat + net a.toNat) = out at *
  generalize net a.toNat = after at *
  arena_path

theorem path63 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h15 : ¬ a.toNat = 0)
    (h16 : (x + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path64 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : ¬ (a >>> (54 : UInt64)).toNat = 0)
    (h15 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path65 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : ¬ (x + a).toNat ≤ a.toNat)
    (h13 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path66 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : (x + a).toNat ≤ a.toNat)
    (h13 : ¬ a.toNat = 0)
    (h14 : (x + (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64))))).toNat < (a - (((a / (1000 : UInt64)) * (3 : UInt64)) + (((a % (1000 : UInt64)) * (3 : UInt64)) / (1000 : UInt64)))).toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨none, flag.toNat, x.toNat, y.toNat, 4, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path67 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    (h11 : tag.toNat = 1)
    (h12 : (x + a).toNat ≤ a.toNat)
    (h13 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  obtain ⟨k1, k2⟩ := slow x a
  have k3 := UInt64.toNat_add x a
  have k8 := net_pos a.toNat
  have k9 := net_le a.toNat
  have k0 := x.toNat_lt
  have kr := y.toNat_lt
  have ka := a.toNat_lt
  generalize x + a = total at *
  generalize net a.toNat = after at *
  arena_path

theorem path68 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : ¬ tag.toNat = 0)
    (h10 : flag.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 4, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path69 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : tag.toNat = 0)
    (h10 : flag.toNat = 0)
    (h11 : ¬ a.toNat = 0)
    (h12 : ¬ b.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 0, 1, a.toNat, b.toNat, 1, [a.toNat, b.toNat, 0, 0, 0]⟩ := by
  simp only [amm, swap]
  arena_path

theorem path70 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : tag.toNat = 0)
    (h10 : flag.toNat = 0)
    (h11 : ¬ a.toNat = 0)
    (h12 : b.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path71 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : tag.toNat = 0)
    (h10 : flag.toNat = 0)
    (h11 : a.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 6, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path72 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : o3.toNat = p3.toNat)
    (h7 : ¬ tag.toNat = 1)
    (h8 : ¬ tag.toNat = 2)
    (h9 : tag.toNat = 0)
    (h10 : ¬ flag.toNat = 0)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 3, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path73 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : o2.toNat = p2.toNat)
    (h6 : ¬ o3.toNat = p3.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 2, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path74 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : o1.toNat = p1.toNat)
    (h5 : ¬ o2.toNat = p2.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 2, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path75 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : o0.toNat = p0.toNat)
    (h4 : ¬ o1.toNat = p1.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 2, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path76 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ixlen.toNat = 24)
    (h3 : ¬ o0.toNat = p0.toNat)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 2, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path77 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : writable.toNat = 1)
    (h2 : ¬ ixlen.toNat = 24)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 8, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path78 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : accounts.toNat = 1)
    (h1 : ¬ writable.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 8, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

theorem path79 (accounts writable ixlen o0 o1 o2 o3 p0 p1 p2 p3 tag a b flag x y : UInt64)
    (h0 : ¬ accounts.toNat = 1)
    : amm accounts.toNat writable.toNat ixlen.toNat o0.toNat o1.toNat o2.toNat o3.toNat p0.toNat p1.toNat p2.toNat p3.toNat tag.toNat a.toNat b.toNat flag.toNat x.toNat y.toNat
      = ⟨some 8, flag.toNat, x.toNat, y.toNat, 0, []⟩ := by
  simp only [amm, swap]
  arena_path

end ArenaFast
