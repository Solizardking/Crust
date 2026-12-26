-- Core Lean only. 64×64 → 128 product from 32-bit limbs, matching emit_muldiv.

def limb (x : Nat) : Nat := x % 2 ^ 32
def high (x : Nat) : Nat := x / 2 ^ 32

theorem split32 (x : Nat) : high x * 2 ^ 32 + limb x = x := by
  unfold high limb
  rw [Nat.mul_comm]
  exact Nat.div_add_mod x (2 ^ 32)

theorem two32_pos : 0 < (2 : Nat) ^ 32 := by decide
theorem two64 : (2 : Nat) ^ 64 = 2 ^ 32 * 2 ^ 32 := by decide

def mulHi (a b : Nat) : Nat :=
  let a0 := limb a; let a1 := high a
  let b0 := limb b; let b1 := high b
  let k := a0 * b0 / 2 ^ 32
  let t := a1 * b0 + k
  let w1 := t % 2 ^ 32
  let w2 := t / 2 ^ 32
  let k2 := (a0 * b1 + w1) / 2 ^ 32
  a1 * b1 + w2 + k2

def mulLo (a b : Nat) : Nat :=
  let a0 := limb a; let b0 := limb b
  let t := high a * b0 + a0 * b0 / 2 ^ 32
  let w1 := t % 2 ^ 32
  let t2 := a0 * high b + w1
  (t2 % 2 ^ 32) * 2 ^ 32 + a0 * b0 % 2 ^ 32

theorem mulLo_lt (a b : Nat) : mulLo a b < 2 ^ 64 := by
  simp only [mulLo]
  let x := (limb a * high b + (high a * limb b + limb a * limb b / 2 ^ 32) % 2 ^ 32) % 2 ^ 32
  let y := limb a * limb b % 2 ^ 32
  have hx : x ≤ 2 ^ 32 - 1 := Nat.le_pred_of_lt (Nat.mod_lt _ two32_pos)
  have hy : y ≤ 2 ^ 32 - 1 := Nat.le_pred_of_lt (Nat.mod_lt _ two32_pos)
  have hmul : x * 2 ^ 32 ≤ (2 ^ 32 - 1) * 2 ^ 32 := Nat.mul_le_mul_right _ hx
  have e : (2 : Nat) ^ 64 = 2 ^ 32 * 2 ^ 32 := two64
  change x * 2 ^ 32 + y < 2 ^ 64
  omega

theorem mulHi_mulLo (a b : Nat) :
    mulHi a b * 2 ^ 64 + mulLo a b = a * b := by
  have ea := split32 a
  have eb := split32 b
  have expand :
      a * b =
        high a * high b * 2 ^ 64
          + (high a * limb b + limb a * high b) * 2 ^ 32
          + limb a * limb b := by
    have h1 : a * b = (high a * 2 ^ 32 + limb a) * (high b * 2 ^ 32 + limb b) := by
      rw [ea, eb]
    rw [h1, Nat.mul_add, Nat.add_mul, Nat.add_mul]
    -- (a1*2^32)*(b1*2^32) = a1*b1*2^64
    have p : high a * 2 ^ 32 * (high b * 2 ^ 32) = high a * high b * 2 ^ 64 := by
      rw [two64]
      simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
    have q : limb a * (high b * 2 ^ 32) = limb a * high b * 2 ^ 32 := by
      simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
    have r : high a * 2 ^ 32 * limb b = high a * limb b * 2 ^ 32 := by
      simp [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
    rw [p, q, r, Nat.add_mul]
    ac_rfl
  let a0 := limb a; let a1 := high a
  let b0 := limb b; let b1 := high b
  let p00 := a0 * b0
  let k := p00 / 2 ^ 32
  let t := a1 * b0 + k
  let w1 := t % 2 ^ 32
  let w2 := t / 2 ^ 32
  let t2 := a0 * b1 + w1
  let k2 := t2 / 2 ^ 32
  have hp00 : p00 = k * 2 ^ 32 + p00 % 2 ^ 32 := by
    have h := Nat.div_add_mod p00 (2 ^ 32)
    rw [Nat.mul_comm] at h
    exact h.symm
  have ht : t = w2 * 2 ^ 32 + w1 := by
    have h := Nat.div_add_mod t (2 ^ 32)
    rw [Nat.mul_comm] at h
    exact h.symm
  have ht2 : t2 = k2 * 2 ^ 32 + t2 % 2 ^ 32 := by
    have h := Nat.div_add_mod t2 (2 ^ 32)
    rw [Nat.mul_comm] at h
    exact h.symm
  have mid :
      (a1 * b0 + a0 * b1) * 2 ^ 32 + p00 =
        (w2 + k2) * 2 ^ 64 + (t2 % 2 ^ 32) * 2 ^ 32 + p00 % 2 ^ 32 := by
    rw [Nat.add_mul]
    have hp00' : p00 = k * 2 ^ 32 + p00 % 2 ^ 32 := hp00
    have s1 : a1 * b0 * 2 ^ 32 + k * 2 ^ 32 = t * 2 ^ 32 := by
      rw [← Nat.add_mul]
    calc
      a1 * b0 * 2 ^ 32 + a0 * b1 * 2 ^ 32 + p00
          = a1 * b0 * 2 ^ 32 + a0 * b1 * 2 ^ 32 + (k * 2 ^ 32 + p00 % 2 ^ 32) :=
            congrArg (fun x => a1 * b0 * 2 ^ 32 + a0 * b1 * 2 ^ 32 + x) hp00'
      _ = (a1 * b0 * 2 ^ 32 + k * 2 ^ 32) + a0 * b1 * 2 ^ 32 + p00 % 2 ^ 32 := by
            ac_rfl
      _ = t * 2 ^ 32 + a0 * b1 * 2 ^ 32 + p00 % 2 ^ 32 := by rw [s1]
      _ = (w2 * 2 ^ 32 + w1) * 2 ^ 32 + a0 * b1 * 2 ^ 32 + p00 % 2 ^ 32 := by rw [ht]
      _ = w2 * 2 ^ 32 * 2 ^ 32 + w1 * 2 ^ 32 + a0 * b1 * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [Nat.add_mul]
      _ = w2 * 2 ^ 64 + (a0 * b1 + w1) * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [Nat.mul_assoc, ← two64, Nat.add_mul]
            ac_rfl
      _ = w2 * 2 ^ 64 + t2 * 2 ^ 32 + p00 % 2 ^ 32 := rfl
      _ = w2 * 2 ^ 64 + (k2 * 2 ^ 32 + t2 % 2 ^ 32) * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [show t2 * 2 ^ 32 = (k2 * 2 ^ 32 + t2 % 2 ^ 32) * 2 ^ 32 from
              congrArg (· * 2 ^ 32) ht2]
      _ = w2 * 2 ^ 64 + k2 * 2 ^ 32 * 2 ^ 32 + t2 % 2 ^ 32 * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [Nat.add_mul]
            ac_rfl
      _ = w2 * 2 ^ 64 + k2 * 2 ^ 64 + t2 % 2 ^ 32 * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [Nat.mul_assoc, two64]
      _ = (w2 + k2) * 2 ^ 64 + t2 % 2 ^ 32 * 2 ^ 32 + p00 % 2 ^ 32 := by
            rw [Nat.add_mul]
  have sum :
      a * b = (a1 * b1 + w2 + k2) * 2 ^ 64
        + (t2 % 2 ^ 32) * 2 ^ 32 + p00 % 2 ^ 32 := by
    rw [expand]
    have hx :
        high a * high b * 2 ^ 64
            + (high a * limb b + limb a * high b) * 2 ^ 32
            + limb a * limb b
          = a1 * b1 * 2 ^ 64 + ((a1 * b0 + a0 * b1) * 2 ^ 32 + p00) := by
      simp [a0, a1, b0, b1, p00, Nat.add_assoc]
    rw [hx, mid]
    simp [Nat.add_mul, Nat.add_assoc, Nat.mul_assoc]
  have hhi : mulHi a b = a1 * b1 + w2 + k2 := rfl
  have hlo : mulLo a b = (t2 % 2 ^ 32) * 2 ^ 32 + p00 % 2 ^ 32 := rfl
  rw [hhi, hlo, sum]
  simp [Nat.add_mul, Nat.add_assoc, Nat.mul_assoc]

#print axioms mulHi_mulLo
#print axioms mulLo_lt

theorem mulLo_eq_mod {a b : Nat} (ha : a < 2 ^ 64) (hb : b < 2 ^ 64) :
    mulLo a b = a * b % 2 ^ 64 := by
  have h := mulHi_mulLo a b
  have hlo := mulLo_lt a b
  have hab : a * b = mulHi a b * 2 ^ 64 + mulLo a b := h.symm
  rw [hab, Nat.mul_comm (mulHi a b), Nat.add_comm, Nat.add_mul_mod_self_left,
      Nat.mod_eq_of_lt hlo]

theorem mulHi_eq_div {a b : Nat} (ha : a < 2 ^ 64) (hb : b < 2 ^ 64) :
    mulHi a b = a * b / 2 ^ 64 := by
  have h := mulHi_mulLo a b
  have hlo := mulLo_lt a b
  have hab : a * b = mulLo a b + 2 ^ 64 * mulHi a b := by
    rw [← h, Nat.mul_comm (mulHi a b), Nat.add_comm]
  rw [hab, Nat.add_mul_div_left _ _ (by decide : 0 < 2 ^ 64), Nat.div_eq_of_lt hlo,
      Nat.zero_add]

/-- Fast path: a zero high half means the product fits in u64. -/
theorem fast_path {a b d : Nat} (ha : a < 2 ^ 64) (hb : b < 2 ^ 64)
    (hz : mulHi a b = 0) (hd : 0 < d) :
    a * b / d = mulLo a b / d := by
  have h := mulHi_mulLo a b
  rw [hz, Nat.zero_mul, Nat.zero_add] at h
  rw [h]

/-- If the high half is at least the divisor, the quotient does not fit in u64. -/
theorem overflow_path {a b d : Nat} (ha : a < 2 ^ 64) (hb : b < 2 ^ 64)
    (hd : 0 < d) (hov : d ≤ mulHi a b) :
    2 ^ 64 ≤ a * b / d := by
  have h := mulHi_mulLo a b
  have hprod : mulHi a b * 2 ^ 64 ≤ a * b := by
    rw [← h]; exact Nat.le_add_right _ _
  have hdiv : mulHi a b * 2 ^ 64 / d ≤ a * b / d := Nat.div_le_div_right hprod
  have : 2 ^ 64 ≤ mulHi a b * 2 ^ 64 / d := by
    have hle : d * 2 ^ 64 ≤ mulHi a b * 2 ^ 64 := Nat.mul_le_mul_right _ hov
    have := Nat.div_le_div_right (c := d) hle
    rwa [Nat.mul_comm d, Nat.mul_div_cancel _ hd] at this
  exact Nat.le_trans this hdiv

#print axioms fast_path
#print axioms overflow_path
#print axioms mulHi_eq_div
set_option maxRecDepth 10000  -- pragma: allowlist secret

theorem schoolbook {hi lo d : Nat} (hd : 0 < d) (_hd32 : d < 2 ^ 32) (hhi : hi < d)
    (_hlo : lo < 2 ^ 64) :
    let n1 := hi * 2 ^ 32 + lo / 2 ^ 32
    let q1 := n1 / d
    let r := n1 % d
    let n0 := r * 2 ^ 32 + lo % 2 ^ 32
    let q0 := n0 / d
    q1 < 2 ^ 32 ∧ q0 < 2 ^ 32 ∧
      q1 * 2 ^ 32 + q0 = (hi * 2 ^ 64 + lo) / d := by
  intro n1 q1 r n0 q0
  have two32 : 0 < (2 : Nat) ^ 32 := by decide
  have hlohi : lo / 2 ^ 32 < 2 ^ 32 :=
    Nat.div_lt_of_lt_mul (by
      have hpow : (2 : Nat) ^ 64 = 2 ^ 32 * 2 ^ 32 := by decide
      exact Nat.lt_of_lt_of_eq _hlo hpow)
  have hn1 : n1 < (hi + 1) * 2 ^ 32 := by
    have : n1 < hi * 2 ^ 32 + 2 ^ 32 := Nat.add_lt_add_left hlohi _
    rwa [← Nat.succ_mul] at this
  have hsucc : hi + 1 ≤ d := Nat.succ_le_of_lt hhi
  have hn1d : n1 < d * 2 ^ 32 :=
    Nat.lt_of_lt_of_le hn1 (Nat.mul_le_mul_right _ hsucc)
  have hq1 : q1 < 2 ^ 32 := Nat.div_lt_of_lt_mul hn1d
  have hr : r < d := Nat.mod_lt _ hd
  have hlo0 : lo % 2 ^ 32 < 2 ^ 32 := Nat.mod_lt _ two32
  have hn0 : n0 < (r + 1) * 2 ^ 32 := by
    have : n0 < r * 2 ^ 32 + 2 ^ 32 := Nat.add_lt_add_left hlo0 _
    rwa [← Nat.succ_mul] at this
  have hn0d : n0 < d * 2 ^ 32 :=
    Nat.lt_of_lt_of_le hn0 (Nat.mul_le_mul_right _ (Nat.succ_le_of_lt hr))
  have hq0 : q0 < 2 ^ 32 := Nat.div_lt_of_lt_mul hn0d
  have hsplit : lo = lo / 2 ^ 32 * 2 ^ 32 + lo % 2 ^ 32 := by
    have h := Nat.div_add_mod lo (2 ^ 32)
    rw [Nat.mul_comm] at h
    exact h.symm
  have hn1split : n1 = q1 * d + r := by
    have h := Nat.div_add_mod n1 d
    rw [Nat.mul_comm] at h
    exact h.symm
  have hn0split : n0 = q0 * d + n0 % d := by
    have h := Nat.div_add_mod n0 d
    rw [Nat.mul_comm] at h
    exact h.symm
  have htwo : (2 : Nat) ^ 64 = 2 ^ 32 * 2 ^ 32 := by decide
  have n_eq : hi * 2 ^ 64 + lo = (q1 * 2 ^ 32 + q0) * d + n0 % d := by
    have step1 : hi * 2 ^ 64 + lo =
        hi * (2 ^ 32 * 2 ^ 32) + (lo / 2 ^ 32 * 2 ^ 32 + lo % 2 ^ 32) :=
      congrArg (fun x => hi * 2 ^ 64 + x) hsplit |>.trans (by rw [htwo])
    have step2 : hi * (2 ^ 32 * 2 ^ 32) + (lo / 2 ^ 32 * 2 ^ 32 + lo % 2 ^ 32) =
        n1 * 2 ^ 32 + lo % 2 ^ 32 := by
      simp [n1, Nat.add_mul, Nat.mul_assoc, Nat.add_assoc]
    have step3 : n1 * 2 ^ 32 + lo % 2 ^ 32 =
        (q1 * d + r) * 2 ^ 32 + lo % 2 ^ 32 :=
      congrArg (fun x => x * 2 ^ 32 + lo % 2 ^ 32) hn1split
    have step4 : (q1 * d + r) * 2 ^ 32 + lo % 2 ^ 32 =
        q1 * 2 ^ 32 * d + n0 := by
      simp [n0, Nat.add_mul, Nat.mul_assoc, Nat.mul_comm, Nat.add_assoc]
    have step5 : q1 * 2 ^ 32 * d + n0 =
        q1 * 2 ^ 32 * d + (q0 * d + n0 % d) :=
      congrArg (fun x => q1 * 2 ^ 32 * d + x) hn0split
    have step6 : q1 * 2 ^ 32 * d + (q0 * d + n0 % d) =
        (q1 * 2 ^ 32 + q0) * d + n0 % d := by
      simp [Nat.add_mul, Nat.add_assoc]
    exact step1.trans (step2.trans (step3.trans (step4.trans (step5.trans step6))))
  have hrem : n0 % d < d := Nat.mod_lt _ hd
  have hdiv : (hi * 2 ^ 64 + lo) / d = q1 * 2 ^ 32 + q0 := by
    rw [n_eq, Nat.mul_comm ((q1 * 2 ^ 32 + q0)) d, Nat.add_comm,
        Nat.add_mul_div_left _ _ hd, Nat.div_eq_of_lt hrem, Nat.zero_add]
  exact ⟨hq1, hq0, hdiv.symm⟩

#print axioms schoolbook
