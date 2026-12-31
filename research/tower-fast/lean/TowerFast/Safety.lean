import TowerFast.Tower
import CrustAfterglow.Weight
/-!
# One-vote finality on Tower and Proof of History

A block is *confirmed* when enough stake voted for exactly that block, in any fork and at any time.
That is one round of ordinary Tower votes; no new message is needed.

A correct validator keeps two rules, both already in Agave 4.5.2:

* the lockout rule (`OnFork`), and
* the switch rule: to leave the fork of its last vote it needs *evidence* that more than 38% of the
  stake is locked out on, or has later voted for, a fork on the other side (`Evidence`).

The network is an adversary. A log holds every vote ever signed. A validator acts on any part of the
log, however old, so a partition, a delay, a loss and a repair are all just choices of that part.
Faulty validators sign anything, and their evidence may say anything.
-/
namespace CrustAfterglow.TowerFast
open CrustAfterglow

structure Net (V B : Type) where
  tree : Tree B
  voters : List V
  stake : V → Nat
  correct : V → Bool

/-- Votes signed so far, newest first. -/
abbrev Log (V B : Type) := List (V × B)

variable {V B : Type} [DecidableEq V] [DecidableEq B] (N : Net V B)

/-- The votes of one validator, newest first. -/
def own (v : V) (L : Log V B) : List B := (L.filter (fun e => e.1 = v)).map Prod.snd

def T : Nat := total N.stake N.voters
def weight (p : V → Bool) : Nat := wt N.stake p N.voters
def F : Nat := weight N (fun v => !N.correct v)
def votedFor (L : Log V B) (b : B) (v : V) : Bool := decide ((v, b) ∈ L)

/-- `c` split off no later than `s` did, seen from the last vote `l`: Agave's
`is_valid_switching_proof_vote`. `g` is the newest common ancestor of `c` and `l`. -/
def Side (C : Tree B) (c l s : B) : Prop :=
  ¬ C.le l c ∧ ∃ g, C.le g c ∧ C.le g l ∧ C.le g s ∧ ∀ x, C.le x c → C.le x l → C.le x g

/-- What a *correct* voter `p` must have done to be counted for a switch from `l` to `s`. `L1` is the
moment the evidence shows. Either the tower that bank `c` holds for `p` has a vote off the fork of `l`
that still locks out at the slot of `l`, or the newest vote of `p` is for `c`, above that slot. -/
def Evidence (L : Log V B) (p : V) (l s : B) : Prop :=
  ∃ L1, L1 <:+ L ∧ ∃ c, Side N.tree c l s ∧
    ((∃ e ∈ (tower N.tree (own p L1)).votes,
        N.tree.le e.blk c ∧ ¬ N.tree.le e.blk l ∧ N.tree.slot l ≤ lastLocked N.tree e) ∨
     ((own p L1).head? = some c ∧ N.tree.slot l < N.tree.slot c))

/-- May a correct `v` vote for `s`? `sw w t`: stake `w` out of `t` is enough to switch. -/
def Allowed (sw : Nat → Nat → Prop) (L : Log V B) (v : V) (s : B) : Prop :=
  (∀ x ∈ own v L, N.tree.slot x < N.tree.slot s) ∧
  OnFork N.tree s (tower N.tree (own v L)) ∧
  ∀ l, (own v L).head? = some l → N.tree.le l s ∨
    ∃ P : V → Bool, sw (weight N P) (T N) ∧
      ∀ p ∈ N.voters, P p = true → N.correct p = true → Evidence N L p l s

/-- A run: only correct validators are held to a rule. -/
def Run (sw : Nat → Nat → Prop) : Log V B → Prop
  | [] => True
  | (v, s) :: L => (N.correct v = true → Allowed N sw L v s) ∧ Run sw L

/-- Enough stake voted for exactly `b`. -/
def Confirmed (cf : Nat → Nat → Prop) (L : Log V B) (b : B) : Prop := cf (weight N (votedFor L b)) (T N)

/-! ## Bookkeeping -/

omit [DecidableEq B] in
theorem mem_own {v : V} {L : Log V B} {b : B} : b ∈ own v L ↔ (v, b) ∈ L := by
  simp [own]

omit [DecidableEq B] in
theorem own_suffix (v : V) {K L : Log V B} (h : K <:+ L) : own v K <:+ own v L := by
  obtain ⟨X, rfl⟩ := h
  exact ⟨own v X, by simp [own]⟩

variable {N}
variable {sw : Nat → Nat → Prop}

omit [DecidableEq B] in
theorem run_suffix {K L : Log V B} (h : K <:+ L) (hr : Run N sw L) : Run N sw K := by
  obtain ⟨X, rfl⟩ := h
  induction X with
  | nil => exact hr
  | cons e X ih => exact ih hr.2

omit [DecidableEq B] in
theorem own_kept {v : V} (hv : N.correct v = true) : ∀ {L : Log V B}, Run N sw L → Kept N.tree (own v L)
  | [], _ => trivial
  | (u, s) :: L, ⟨ha, hr⟩ => by
    by_cases h : u = v
    · subst h
      have : own u ((u, s) :: L) = s :: own u L := by simp [own]
      rw [this]
      exact ⟨(ha hv).1, (ha hv).2.1, own_kept hv hr⟩
    · have : own v ((u, s) :: L) = own v L := by simp [own, h]
      rw [this]; exact own_kept hv hr

/-! ## The theorem -/

/-- **Nobody correct leaves a confirmed block.** If `confirm + switch > all + faulty`, then every
correct validator that voted for a confirmed `b` votes only for `b` and its descendants from then on. -/
theorem stays {cf : Nat → Nat → Prop} {L : Log V B} {b : B}
    (num : ∀ x y, cf x (T N) → sw y (T N) → T N + F N < x + y)
    (hr : Run N sw L) (hc : Confirmed N cf L b) :
    ∀ v ∈ N.voters, N.correct v = true → (v, b) ∈ L →
      ∀ x, (v, x) ∈ L → N.tree.slot b ≤ N.tree.slot x → N.tree.le b x := by
  let C := N.tree
  suffices key : ∀ K, K <:+ L → ∀ v ∈ N.voters, N.correct v = true → (v, b) ∈ L →
      ∀ x, (v, x) ∈ K → C.slot b ≤ C.slot x → C.le b x from
    fun v hv hcv hb x hx => key L (List.suffix_refl _) v hv hcv hb x hx
  intro K
  induction K with
  | nil => simp
  | cons e K ih =>
    obtain ⟨u, s⟩ := e
    intro hK v hv hcv hbL x hx hle
    have hKL : K <:+ L := (List.suffix_cons _ _).trans hK
    have ih := ih hKL
    rcases (List.mem_cons.mp hx).symm with hx | heq
    · exact ih v hv hcv hbL x hx hle
    obtain ⟨rfl, rfl⟩ := Prod.mk.inj heq
    -- now `v` votes for `x`, and it voted for `b` at some time
    have hkL := own_kept hcv hr
    by_cases hbx : b = x
    · exact hbx ▸ C.refl _
    have hown : own v ((v, x) :: K) = x :: own v K := by simp [own]
    have hal := (run_suffix hK hr).1 hcv
    have hbK : b ∈ own v K := by
      obtain ⟨ys, hys⟩ := own_suffix v hK
      rw [hown] at hys
      have hbo : b ∈ own v L := mem_own.mpr hbL
      rw [← hys] at hbo hkL
      rcases List.mem_append.mp hbo with h | h
      · obtain ⟨pre, post, rfl⟩ := List.append_of_mem h
        rw [List.append_assoc] at hkL
        have := (kept_drop C hkL).1 x (by simp)
        omega
      · exact (List.mem_cons.mp h).resolve_left hbx
    obtain ⟨l, hl⟩ : ∃ l, (own v K).head? = some l := by
      cases h : own v K with
      | nil => simp [h] at hbK
      | cons l t => exact ⟨l, rfl⟩
    have hlm : l ∈ own v K := List.mem_of_mem_head? hl
    have hkK := own_kept hcv (run_suffix hKL hr)
    have hbl' : C.slot b ≤ C.slot l := by
      cases h : own v K with
      | nil => simp [h] at hbK
      | cons a t =>
        rw [h] at hl hbK hkK
        simp only [List.head?_cons, Option.some.injEq] at hl
        subst hl
        rcases List.mem_cons.mp hbK with rfl | hb
        · exact Nat.le_refl _
        · exact Nat.le_of_lt (hkK.1 b hb)
    have hbl : C.le b l := ih v hv hcv hbL l (mem_own.mp hlm) hbl'
    rcases hal.2.2 l hl with h | ⟨P, hP, hev⟩
    · exact C.trans hbl h
    apply Classical.byContradiction
    intro hno
    -- a vote for the side of `c` above `b` would put `x` above `b`
    have side : ∀ {c}, Side C c l x → ¬ C.le b c := by
      rintro c ⟨_, g, _, _, hgx, hmax⟩ hbc
      exact hno (C.trans (hmax b hbc hbl) hgx)
    have hdis : ∀ p ∈ N.voters, (N.correct p && votedFor L b p) = true → P p = true → False := by
      intro p hp hq hPp
      simp only [Bool.and_eq_true, votedFor, decide_eq_true_eq] at hq
      obtain ⟨hcp, hbp⟩ := hq
      obtain ⟨L1, hL1, c, hside, hor⟩ := hev p hp hPp hcp
      have hpL1 : ∀ y ∈ own p L1, (p, y) ∈ K := fun y hy => hL1.subset (mem_own.mp hy)
      rcases hor with ⟨e, he, hec, hel, hlock⟩ | ⟨hhd, hlt⟩
      · have hspine : e.blk ∈ spine (tower C (own p L1)) :=
          List.mem_append_left _ (List.mem_map_of_mem he)
        by_cases hsl : C.slot b ≤ C.slot e.blk
        · exact side hside (C.trans (ih p hp hcp hbp _ (hpL1 _ (spine_voted C _ _ hspine)) hsl) hec)
        · apply hel
          refine C.trans ?_ hbl
          obtain ⟨ys, hys⟩ := own_suffix p (hL1.trans hKL)
          have hkp := own_kept hcp hr
          have hbo : b ∈ own p L := mem_own.mpr hbp
          rw [← hys] at hbo hkp
          rcases List.mem_append.mp hbo with h | h
          · exact lock_binds C hkp he b h (Nat.le_trans hbl' hlock)
          · exact spine_below C (kept_drop C hkp) _ hspine b h (by omega)
      · have hc' : c ∈ own p L1 := List.mem_of_mem_head? hhd
        exact side hside (ih p hp hcp hbp c (hpL1 c hc') (Nat.le_trans hbl' (Nat.le_of_lt hlt)))
    have h1 := wt_disjoint N.stake (fun p => N.correct p && votedFor L b p) P N.voters hdis
    have h2 := wt_union N.stake (votedFor L b) (fun p => N.correct p && votedFor L b p)
      (fun p => !N.correct p) N.voters (by intro p _ h; cases hcp : N.correct p <;> simp [h])
    have := num _ _ hc hP
    simp only [T, F, weight] at *
    omega

omit [DecidableEq V] [DecidableEq B] in
/-- Two sets that together weigh more than all the stake plus the faulty stake share a correct voter. -/
theorem common {p q : V → Bool} (h : T N + F N < weight N p + weight N q) :
    ∃ v ∈ N.voters, N.correct v = true ∧ p v = true ∧ q v = true := by
  have h1 := wt_overlap N.stake p q (fun v => p v && q v) N.voters (by simp_all)
  have h2 := wt_union N.stake (fun v => p v && q v) (fun v => N.correct v && (p v && q v))
    (fun v => !N.correct v) N.voters (by intro v _ h; cases hc : N.correct v <;> simp_all)
  obtain ⟨v, hv, hx⟩ := exists_of_wt_pos N.stake (fun v => N.correct v && (p v && q v)) N.voters
    (by simp only [T, F, weight] at h; omega)
  simp only [Bool.and_eq_true] at hx
  exact ⟨v, hv, hx.1, hx.2.1, hx.2.2⟩

/-- **No conflicting finality.** Two confirmed blocks are always on one fork. -/
theorem no_conflict {cf : Nat → Nat → Prop} {L : Log V B} {a b : B}
    (num : ∀ x y, cf x (T N) → sw y (T N) → T N + F N < x + y)
    (two : ∀ x y, cf x (T N) → cf y (T N) → T N + F N < x + y)
    (hr : Run N sw L) (ha : Confirmed N cf L a) (hb : Confirmed N cf L b) :
    N.tree.le a b ∨ N.tree.le b a := by
  obtain ⟨v, hv, hcv, h1, h2⟩ := common (two _ _ ha hb)
  simp only [votedFor, decide_eq_true_eq] at h1 h2
  rcases Nat.le_total (N.tree.slot a) (N.tree.slot b) with h | h
  · exact Or.inl (stays num hr ha v hv hcv h1 b h2 h)
  · exact Or.inr (stays num hr hb v hv hcv h2 a h1 h)

/-- `v` made a block at or above `r` its root at some time. -/
def Rooted (N : Net V B) (L : Log V B) (r : B) (v : V) : Prop :=
  ∃ L1, L1 <:+ L ∧ ∃ r', (tower N.tree (own v L1)).root = some r' ∧ N.tree.le r r'

/-- A confirmed block and a block rooted by enough stake are on one fork. -/
theorem confirmed_vs_rooted {cf : Nat → Nat → Prop} {L : Log V B} {b r : B} {R : V → Bool}
    (num : ∀ x y, cf x (T N) → sw y (T N) → T N + F N < x + y)
    (two : ∀ x, cf x (T N) → T N + F N < x + weight N R)
    (hr : Run N sw L) (hb : Confirmed N cf L b)
    (hR : ∀ v ∈ N.voters, R v = true → N.correct v = true → Rooted N L r v) :
    N.tree.le b r ∨ N.tree.le r b := by
  obtain ⟨v, hv, hcv, h1, h2⟩ := common (two _ hb)
  simp only [votedFor, decide_eq_true_eq] at h1
  obtain ⟨L1, hL1, r', hr', hle⟩ := hR v hv h2 hcv
  have hsp : r' ∈ spine (tower N.tree (own v L1)) := List.mem_append_right _ (by simp [hr'])
  by_cases hs : N.tree.slot b ≤ N.tree.slot r'
  · have := stays num hr hb v hv hcv h1 r'
      (hL1.subset (mem_own.mp (spine_voted _ _ _ hsp))) hs
    exact N.tree.chain this hle
  · refine Or.inr (N.tree.trans hle ?_)
    obtain ⟨ys, hys⟩ := own_suffix v hL1
    have hk := own_kept hcv hr
    have hbo : b ∈ own v L := mem_own.mpr h1
    rw [← hys] at hbo hk
    rcases List.mem_append.mp hbo with h | h
    · exact root_binds _ hk hr' b h
    · exact spine_below _ (kept_drop _ hk) _ hsp b h (by omega)

/-! ## With numbers -/

/-- Agave's `SWITCH_FORK_THRESHOLD`: more than 38%. -/
def Switch38 (w t : Nat) : Prop := 38 * t < 100 * w
/-- Agave's `VOTE_THRESHOLD_SIZE`: more than two thirds. -/
def TwoThirds (w t : Nat) : Prop := 2 * t < 3 * w
/-- The fast certificate: at least 80%. -/
def Fast80 (w t : Nat) : Prop := 4 * t ≤ 5 * w

/-- Today's optimistic confirmation: safe while faulty stake is at most 14/300, or 4.66%. -/
theorem today_no_conflict {L : Log V B} {a b : B} (hF : 300 * F N ≤ 14 * T N)
    (hr : Run N Switch38 L) (ha : Confirmed N TwoThirds L a) (hb : Confirmed N TwoThirds L b) :
    N.tree.le a b ∨ N.tree.le b a :=
  no_conflict (by simp only [TwoThirds, Switch38]; omega) (by simp only [TwoThirds]; omega) hr ha hb

/-- **The fast path.** Same votes, same validator rules, 80% instead of two thirds: safe while faulty
stake is at most 18%. -/
theorem fast80_no_conflict {L : Log V B} {a b : B} (hT : 0 < T N) (hF : 100 * F N ≤ 18 * T N)
    (hr : Run N Switch38 L) (ha : Confirmed N Fast80 L a) (hb : Confirmed N Fast80 L b) :
    N.tree.le a b ∨ N.tree.le b a :=
  no_conflict (by simp only [Fast80, Switch38]; omega) (by simp only [Fast80]; omega) hr ha hb

/-- A fast block never conflicts with a block that more than two thirds rooted (31 votes deep). -/
theorem fast80_vs_rooted {L : Log V B} {b r : B} {R : V → Bool} (hF : 100 * F N ≤ 18 * T N)
    (hr : Run N Switch38 L) (hb : Confirmed N Fast80 L b) (hw : TwoThirds (weight N R) (T N))
    (hR : ∀ v ∈ N.voters, R v = true → N.correct v = true → Rooted N L r v) :
    N.tree.le b r ∨ N.tree.le r b :=
  confirmed_vs_rooted (by simp only [Fast80, Switch38]; omega)
    (by simp only [Fast80, TwoThirds] at *; omega) hr hb hR

/-! ## Room to heal

Arithmetic only, not a liveness theorem. `H` is the correct stake and `g` one side of a split. -/

/-- With at most 18% faulty and silent, every side but one sees more than 38% on the other sides. -/
theorem smaller_side_has_room {t f g : Nat} (hf : 100 * f ≤ 18 * t) (ht : 0 < t) (hg : 2 * g ≤ t - f) :
    Switch38 (t - f - g) t := by simp only [Switch38]; omega

/-- A 40% switch rule would tolerate 20%, but an even split of the rest could then never heal. -/
theorem forty_can_stick : ∃ t f g, 100 * f ≤ 20 * t ∧ 2 * g = t - f ∧ ¬ 40 * t < 100 * (t - f - g) :=
  ⟨10, 2, 4, by omega⟩

end CrustAfterglow.TowerFast
