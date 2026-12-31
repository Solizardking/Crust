import Cv17Lean.Decoder

/-!
# Formal Proofs for CV-17 VoteStateV4 and StakeStateV2 Inventory Decoders

Every theorem below is machine-checked in Lean 4.36.0 with zero `sorry` and
zero custom axioms. `#print axioms` is emitted at the bottom of this file for
direct verification.
-/

namespace Cv17Lean

/-! ## `Except` Simplification Lemmas -/

@[simp] theorem except_bind_ok {ε α β : Type} (a : α) (f : α → Except ε β) :
    ((Except.ok a : Except ε α) >>= f) = f a := rfl

@[simp] theorem except_bind_error {ε α β : Type} (e : ε) (f : α → Except ε β) :
    ((Except.error e : Except ε α) >>= f) = Except.error e := rfl

@[simp] theorem except_map_ok {ε α β : Type} (a : α) (f : α → β) :
    (f <$> (Except.ok a : Except ε α)) = Except.ok (f a) := rfl

@[simp] theorem except_map_error {ε α β : Type} (e : ε) (f : α → β) :
    (f <$> (Except.error e : Except ε α)) = Except.error e := rfl

@[simp] theorem except_pure {ε α : Type} (a : α) :
    (pure a : Except ε α) = Except.ok a := rfl

@[simp] theorem except_seqRight_ok {ε α β : Type} (a : α) (m : Except ε β) :
    ((Except.ok a : Except ε α) *> m) = m := rfl

@[simp] theorem except_seqRight_error {ε α β : Type} (e : ε) (m : Except ε β) :
    ((Except.error e : Except ε α) *> m) = Except.error e := rfl

/-! ## Helper Lemmas -/

theorem strictlyIncreasing_of_bool :
    ∀ {xs : List Nat}, strictlyIncreasingBool xs = true → StrictlyIncreasing xs
  | [], _ => trivial
  | [_], _ => trivial
  | a :: b :: rest, h => by
    simp only [strictlyIncreasingBool, Bool.and_eq_true, decide_eq_true_eq] at h
    exact ⟨h.1, strictlyIncreasing_of_bool h.2⟩

/-- `Reader.take` succeeds only when `r.pos + n ≤ r.data.size`, preserves the
underlying buffer, and advances `pos` by exactly `n`. -/
theorem reader_take_in_bounds {r : Reader} {n : Nat} {bs : ByteArray} {r' : Reader}
    (h : r.take n = .ok (bs, r')) :
    r.pos + n ≤ r.data.size ∧ r'.pos = r.pos + n ∧ r'.data = r.data := by
  unfold Reader.take at h
  split at h
  · rename_i hle
    cases h
    exact ⟨hle, rfl, rfl⟩
  · cases h

theorem reader_take_err {r : Reader} {n : Nat} {e : String}
    (h : r.take n = .error e) : e = "truncated vote state" := by
  unfold Reader.take at h
  split at h
  · cases h
  · cases h; rfl

theorem reader_readU8_in_bounds {r : Reader} {v : Nat} {r' : Reader}
    (h : r.readU8 = .ok (v, r')) :
    r.pos + 1 ≤ r.data.size ∧ r'.pos = r.pos + 1 ∧ r'.data = r.data := by
  unfold Reader.readU8 at h
  cases ht : r.take 1 with
  | error e => simp [ht] at h
  | ok p =>
    rcases p with ⟨bs, r1⟩
    simp [ht] at h
    rcases h with ⟨_, rfl⟩
    exact reader_take_in_bounds ht

theorem reader_readU8_err {r : Reader} {e : String}
    (h : r.readU8 = .error e) : e = "truncated vote state" := by
  unfold Reader.readU8 at h
  cases ht : r.take 1 with
  | error e' =>
    simp [ht] at h
    subst h
    exact reader_take_err ht
  | ok p => simp [ht] at h

theorem reader_readU16_in_bounds {r : Reader} {v : Nat} {r' : Reader}
    (h : r.readU16 = .ok (v, r')) :
    r.pos + 2 ≤ r.data.size ∧ r'.pos = r.pos + 2 ∧ r'.data = r.data := by
  unfold Reader.readU16 at h
  cases ht : r.take 2 with
  | error e => simp [ht] at h
  | ok p =>
    rcases p with ⟨bs, r1⟩
    simp [ht] at h
    rcases h with ⟨_, rfl⟩
    exact reader_take_in_bounds ht

theorem reader_readU16_err {r : Reader} {e : String}
    (h : r.readU16 = .error e) : e = "truncated vote state" := by
  unfold Reader.readU16 at h
  cases ht : r.take 2 with
  | error e' =>
    simp [ht] at h
    subst h
    exact reader_take_err ht
  | ok p => simp [ht] at h

theorem reader_readU32_in_bounds {r : Reader} {v : Nat} {r' : Reader}
    (h : r.readU32 = .ok (v, r')) :
    r.pos + 4 ≤ r.data.size ∧ r'.pos = r.pos + 4 ∧ r'.data = r.data := by
  unfold Reader.readU32 at h
  cases ht : r.take 4 with
  | error e => simp [ht] at h
  | ok p =>
    rcases p with ⟨bs, r1⟩
    simp [ht] at h
    rcases h with ⟨_, rfl⟩
    exact reader_take_in_bounds ht

theorem reader_readU32_err {r : Reader} {e : String}
    (h : r.readU32 = .error e) : e = "truncated vote state" := by
  unfold Reader.readU32 at h
  cases ht : r.take 4 with
  | error e' =>
    simp [ht] at h
    subst h
    exact reader_take_err ht
  | ok p => simp [ht] at h

theorem reader_readU64_in_bounds {r : Reader} {v : Nat} {r' : Reader}
    (h : r.readU64 = .ok (v, r')) :
    r.pos + 8 ≤ r.data.size ∧ r'.pos = r.pos + 8 ∧ r'.data = r.data := by
  unfold Reader.readU64 at h
  cases ht : r.take 8 with
  | error e => simp [ht] at h
  | ok p =>
    rcases p with ⟨bs, r1⟩
    simp [ht] at h
    rcases h with ⟨_, rfl⟩
    exact reader_take_in_bounds ht

theorem reader_readU64_err {r : Reader} {e : String}
    (h : r.readU64 = .error e) : e = "truncated vote state" := by
  unfold Reader.readU64 at h
  cases ht : r.take 8 with
  | error e' =>
    simp [ht] at h
    subst h
    exact reader_take_err ht
  | ok p => simp [ht] at h

theorem reader_readI64_in_bounds {r : Reader} {v : Int} {r' : Reader}
    (h : r.readI64 = .ok (v, r')) :
    r.pos + 8 ≤ r.data.size ∧ r'.pos = r.pos + 8 ∧ r'.data = r.data := by
  unfold Reader.readI64 at h
  cases hu : r.readU64 with
  | error e => simp [hu] at h
  | ok p =>
    rcases p with ⟨u, r1⟩
    simp [hu] at h
    rcases h with ⟨_, rfl⟩
    exact reader_readU64_in_bounds hu

theorem reader_readI64_err {r : Reader} {e : String}
    (h : r.readI64 = .error e) : e = "truncated vote state" := by
  unfold Reader.readI64 at h
  cases hu : r.readU64 with
  | error e' =>
    simp [hu] at h
    subst h
    exact reader_readU64_err hu
  | ok p => simp [hu] at h

theorem reader_readKey_in_bounds {r : Reader} {k : ByteArray} {r' : Reader}
    (h : r.readKey = .ok (k, r')) :
    r.pos + 32 ≤ r.data.size ∧ r'.pos = r.pos + 32 ∧ r'.data = r.data :=
  reader_take_in_bounds h

theorem reader_readKey_err {r : Reader} {e : String}
    (h : r.readKey = .error e) : e = "truncated vote state" :=
  reader_take_err h

theorem readOption_in_bounds {α : Type} {r : Reader}
    {read : Reader → Except String (α × Reader)} {v : Option α} {r' : Reader}
    (hread : ∀ {r1 : Reader} {x : α} {r2 : Reader},
      read r1 = .ok (x, r2) → r2.pos ≤ r2.data.size ∧ r2.data = r1.data)
    (h : r.readOption read = .ok (v, r')) :
    r'.pos ≤ r'.data.size ∧ r'.data = r.data := by
  unfold Reader.readOption at h
  cases hf : r.readU8 with
  | error e => simp [hf] at h
  | ok p =>
    rcases p with ⟨flag, r1⟩
    simp [hf] at h
    have hb1 := reader_readU8_in_bounds hf
    by_cases h0 : flag = 0
    · simp [h0] at h
      rcases h with ⟨_, rfl⟩
      rw [hb1.2.2]; exact ⟨by omega, rfl⟩
    · simp [h0] at h
      by_cases h1 : flag = 1
      · simp [h1] at h
        cases hr : read r1 with
        | error e => simp [hr] at h
        | ok q =>
          rcases q with ⟨x, r2⟩
          simp [hr] at h
          rcases h with ⟨_, rfl⟩
          have hb2 := hread hr
          exact ⟨hb2.1, hb2.2.trans hb1.2.2⟩
      · simp [h1] at h

theorem readOption_err {α : Type} {r : Reader}
    {read : Reader → Except String (α × Reader)} {e : String}
    (hread : ∀ {r1 : Reader} {e' : String},
      read r1 = .error e' → e' = "truncated vote state")
    (h : r.readOption read = .error e) :
    e = "truncated vote state" ∨ e = "invalid option discriminant" := by
  unfold Reader.readOption at h
  cases hf : r.readU8 with
  | error e' =>
    simp [hf] at h
    subst h
    exact Or.inl (reader_readU8_err hf)
  | ok p =>
    rcases p with ⟨flag, r1⟩
    simp [hf] at h
    by_cases h0 : flag = 0
    · simp [h0] at h
    · simp [h0] at h
      by_cases h1 : flag = 1
      · simp [h1] at h
        cases hr : read r1 with
        | error e' =>
          simp [hr] at h
          subst h
          exact Or.inl (hread hr)
        | ok q => simp [hr] at h
      · simp [h1] at h
        exact Or.inr h.symm

theorem readMany_spec {α : Type} {read : Reader → Except String (α × Reader)}
    (hread : ∀ {r1 : Reader} {x : α} {r2 : Reader},
      read r1 = .ok (x, r2) → r2.pos ≤ r2.data.size ∧ r2.data = r1.data) :
    ∀ {count : Nat} {r : Reader} {xs : List α} {r' : Reader},
      r.pos ≤ r.data.size →
      readMany count r read = .ok (xs, r') →
      xs.length = count ∧ r'.pos ≤ r'.data.size ∧ r'.data = r.data
  | 0, r, xs, r', hpos, h => by
    simp [readMany] at h
    rcases h with ⟨rfl, rfl⟩
    exact ⟨rfl, hpos, rfl⟩
  | n + 1, r, xs, r', _, h => by
    simp only [readMany] at h
    cases hr : read r with
    | error e => simp [hr] at h
    | ok p =>
      rcases p with ⟨x, r1⟩
      simp [hr] at h
      have hb1 := hread hr
      cases hm : readMany n r1 read with
      | error e => simp [hm] at h
      | ok q =>
        rcases q with ⟨rest, r2⟩
        simp [hm] at h
        rcases h with ⟨rfl, rfl⟩
        have hb2 := readMany_spec hread hb1.1 hm
        exact ⟨by simp [hb2.1], hb2.2.1, hb2.2.2.trans hb1.2⟩

theorem readMany_err {α : Type} {read : Reader → Except String (α × Reader)}
    (hread : ∀ {r1 : Reader} {e' : String},
      read r1 = .error e' → e' = "truncated vote state") :
    ∀ {count : Nat} {r : Reader} {e : String},
      readMany count r read = .error e → e = "truncated vote state"
  | 0, _, _, h => by simp [readMany] at h
  | n + 1, r, e, h => by
    simp only [readMany] at h
    cases hr : read r with
    | error e' =>
      simp [hr] at h
      subst h
      exact hread hr
    | ok p =>
      rcases p with ⟨x, r1⟩
      simp [hr] at h
      cases hm : readMany n r1 read with
      | error e' =>
        simp [hm] at h
        subst h
        exact readMany_err hread hm
      | ok q => simp [hm] at h

theorem readRows_spec {α : Type} {r : Reader} {maximum : Nat}
    {read : Reader → Except String (α × Reader)} {xs : List α} {r' : Reader}
    (hread : ∀ {r1 : Reader} {x : α} {r2 : Reader},
      read r1 = .ok (x, r2) → r2.pos ≤ r2.data.size ∧ r2.data = r1.data)
    (h : r.readRows maximum read = .ok (xs, r')) :
    xs.length ≤ maximum ∧ r'.pos ≤ r'.data.size ∧ r'.data = r.data := by
  unfold Reader.readRows at h
  cases hc : r.readU64 with
  | error e => simp [hc] at h
  | ok p =>
    rcases p with ⟨count, r1⟩
    simp [hc] at h
    have hb1 := reader_readU64_in_bounds hc
    by_cases hgt : count > maximum
    · simp [hgt] at h
    · simp [hgt] at h
      have hpos1 : r1.pos ≤ r1.data.size := by rw [hb1.2.2]; omega
      have hm := readMany_spec hread hpos1 h
      refine ⟨?_, hm.2.1, hm.2.2.trans hb1.2.2⟩
      omega

theorem readRows_err {α : Type} {r : Reader} {maximum : Nat}
    {read : Reader → Except String (α × Reader)} {e : String}
    (hread : ∀ {r1 : Reader} {e' : String},
      read r1 = .error e' → e' = "truncated vote state")
    (h : r.readRows maximum read = .error e) :
    e = "truncated vote state" ∨ e = "unsupported collection size" := by
  unfold Reader.readRows at h
  cases hc : r.readU64 with
  | error e' =>
    simp [hc] at h
    subst h
    exact Or.inl (reader_readU64_err hc)
  | ok p =>
    rcases p with ⟨count, r1⟩
    simp [hc] at h
    by_cases hgt : count > maximum
    · simp [hgt] at h
      exact Or.inr h.symm
    · simp [hgt] at h
      exact Or.inl (readMany_err hread h)

theorem readVoteRow_in_bounds {r : Reader} {v : VoteLockout} {r' : Reader}
    (h : readVoteRow r = .ok (v, r')) :
    r'.pos ≤ r'.data.size ∧ r'.data = r.data := by
  unfold readVoteRow at h
  cases h1 : r.readU8 with
  | error e => simp [h1] at h
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readU64 with
    | error e => simp [h2] at h
    | ok p2 =>
      rcases p2 with ⟨_, r2⟩; simp [h2] at h
      cases h3 : r2.readU32 with
      | error e => simp [h3] at h
      | ok p3 =>
        rcases p3 with ⟨_, r3⟩; simp [h3] at h
        rcases h with ⟨_, rfl⟩
        have b1 := reader_readU8_in_bounds h1
        have b2 := reader_readU64_in_bounds h2
        have b3 := reader_readU32_in_bounds h3
        exact ⟨by rw [b3.2.2]; omega, b3.2.2.trans (b2.2.2.trans b1.2.2)⟩

theorem readVoteRow_err {r : Reader} {e : String}
    (h : readVoteRow r = .error e) : e = "truncated vote state" := by
  unfold readVoteRow at h
  cases h1 : r.readU8 with
  | error e' => simp [h1] at h; subst h; exact reader_readU8_err h1
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readU64 with
    | error e' => simp [h2] at h; subst h; exact reader_readU64_err h2
    | ok p2 =>
      rcases p2 with ⟨_, r2⟩; simp [h2] at h
      cases h3 : r2.readU32 with
      | error e' => simp [h3] at h; subst h; exact reader_readU32_err h3
      | ok p3 => simp [h3] at h

theorem readVoterRow_in_bounds {r : Reader} {v : AuthorizedVoter} {r' : Reader}
    (h : readVoterRow r = .ok (v, r')) :
    r'.pos ≤ r'.data.size ∧ r'.data = r.data := by
  unfold readVoterRow at h
  cases h1 : r.readU64 with
  | error e => simp [h1] at h
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readKey with
    | error e => simp [h2] at h
    | ok p2 =>
      rcases p2 with ⟨_, r2⟩; simp [h2] at h
      rcases h with ⟨_, rfl⟩
      have b1 := reader_readU64_in_bounds h1
      have b2 := reader_readKey_in_bounds h2
      exact ⟨by rw [b2.2.2]; omega, b2.2.2.trans b1.2.2⟩

theorem readVoterRow_err {r : Reader} {e : String}
    (h : readVoterRow r = .error e) : e = "truncated vote state" := by
  unfold readVoterRow at h
  cases h1 : r.readU64 with
  | error e' => simp [h1] at h; subst h; exact reader_readU64_err h1
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readKey with
    | error e' => simp [h2] at h; subst h; exact reader_readKey_err h2
    | ok p2 => simp [h2] at h

theorem readCreditRow_in_bounds {r : Reader} {c : EpochCredit} {r' : Reader}
    (h : readCreditRow r = .ok (c, r')) :
    r'.pos ≤ r'.data.size ∧ r'.data = r.data := by
  unfold readCreditRow at h
  cases h1 : r.readU64 with
  | error e => simp [h1] at h
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readU64 with
    | error e => simp [h2] at h
    | ok p2 =>
      rcases p2 with ⟨_, r2⟩; simp [h2] at h
      cases h3 : r2.readU64 with
      | error e => simp [h3] at h
      | ok p3 =>
        rcases p3 with ⟨_, r3⟩; simp [h3] at h
        rcases h with ⟨_, rfl⟩
        have b1 := reader_readU64_in_bounds h1
        have b2 := reader_readU64_in_bounds h2
        have b3 := reader_readU64_in_bounds h3
        exact ⟨by rw [b3.2.2]; omega, b3.2.2.trans (b2.2.2.trans b1.2.2)⟩

theorem readCreditRow_err {r : Reader} {e : String}
    (h : readCreditRow r = .error e) : e = "truncated vote state" := by
  unfold readCreditRow at h
  cases h1 : r.readU64 with
  | error e' => simp [h1] at h; subst h; exact reader_readU64_err h1
  | ok p1 =>
    rcases p1 with ⟨_, r1⟩; simp [h1] at h
    cases h2 : r1.readU64 with
    | error e' => simp [h2] at h; subst h; exact reader_readU64_err h2
    | ok p2 =>
      rcases p2 with ⟨_, r2⟩; simp [h2] at h
      cases h3 : r2.readU64 with
      | error e' => simp [h3] at h; subst h; exact reader_readU64_err h3
      | ok p3 => simp [h3] at h

/-! ## Theorem Group 1: Accepted VoteStateV4 Guarantees -/

/-- Master invariant theorem for accepted `VoteStateV4` accounts:
owner/non-executable/size, commission ≤ 10,000 bps, collection size bounds
(≤ 31 votes, 1..64 authorized voters, ≤ 64 epoch credits), confirmation counts
in [1, 31], strictly increasing vote slots, strictly increasing voter epochs,
non-falling credit history, strictly increasing credit epochs, and in-bounds
byte accounting. -/
theorem decodeVote_accepted_invariants {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    acc.owner = VOTE_OWNER ∧
    acc.executable = false ∧
    acc.data.size = VOTE_SIZE ∧
    st.inflationCommissionBps ≤ 10000 ∧
    st.blockCommissionBps ≤ 10000 ∧
    st.votes.length ≤ 31 ∧
    (∀ v ∈ st.votes, 1 ≤ v.confirmationCount ∧ v.confirmationCount ≤ 31) ∧
    StrictlyIncreasing (st.votes.map (·.slot)) ∧
    1 ≤ st.authorizedVoters.length ∧
    st.authorizedVoters.length ≤ 64 ∧
    StrictlyIncreasing (st.authorizedVoters.map (·.epoch)) ∧
    st.epochCredits.length ≤ 64 ∧
    (∀ c ∈ st.epochCredits, c.previousCredits ≤ c.credits) ∧
    StrictlyIncreasing (st.epochCredits.map (·.epoch)) ∧
    st.decodedBytes ≤ acc.data.size ∧
    st.decodedBytes + st.trailingBytes = VOTE_SIZE := by
  unfold decodeVote at h
  split at h
  · cases h
  · rename_i hhdr
    have hhdr' : acc.owner = VOTE_OWNER ∧ acc.executable = false ∧ acc.data.size = VOTE_SIZE := by
      simp only [Bool.or_eq_true, bne_iff_ne, ne_eq, not_or, Decidable.not_not, Bool.not_eq_true] at hhdr
      exact ⟨hhdr.1.1, hhdr.1.2, hhdr.2⟩
    cases h1 : ({ data := acc.data, pos := 0 } : Reader).readU32 with
    | error e => simp only [h1, except_bind_error] at h; cases h
    | ok p1 =>
      rcases p1 with ⟨ver, r1⟩; simp only [h1, except_bind_ok] at h
      split at h
      · cases h
      · cases h2 : r1.readKey with
        | error e => simp only [h2, except_bind_error] at h; cases h
        | ok p2 =>
          rcases p2 with ⟨node, r2⟩; simp only [h2, except_bind_ok] at h
          cases h3 : r2.readKey with
          | error e => simp only [h3, except_bind_error] at h; cases h
          | ok p3 =>
            rcases p3 with ⟨withdrawer, r3⟩; simp only [h3, except_bind_ok] at h
            cases h4 : r3.readKey with
            | error e => simp only [h4, except_bind_error] at h; cases h
            | ok p4 =>
              rcases p4 with ⟨inflation, r4⟩; simp only [h4, except_bind_ok] at h
              cases h5 : r4.readKey with
              | error e => simp only [h5, except_bind_error] at h; cases h
              | ok p5 =>
                rcases p5 with ⟨blockRev, r5⟩; simp only [h5, except_bind_ok] at h
                cases h6 : r5.readU16 with
                | error e => simp only [h6, except_bind_error] at h; cases h
                | ok p6 =>
                  rcases p6 with ⟨inflationBps, r6⟩; simp only [h6, except_bind_ok] at h
                  cases h7 : r6.readU16 with
                  | error e => simp only [h7, except_bind_error] at h; cases h
                  | ok p7 =>
                    rcases p7 with ⟨blockBps, r7⟩; simp only [h7, except_bind_ok] at h
                    cases h8 : r7.readU64 with
                    | error e => simp only [h8, except_bind_error] at h; cases h
                    | ok p8 =>
                      rcases p8 with ⟨pending, r8⟩; simp only [h8, except_bind_ok] at h
                      split at h
                      · cases h
                      · rename_i hcomm
                        cases h9 : r8.readOption (fun r => r.take 48) with
                        | error e => simp only [h9, except_bind_error] at h; cases h
                        | ok p9 =>
                          rcases p9 with ⟨bls, r9⟩; simp only [h9, except_bind_ok] at h
                          cases h10 : r9.readRows 31 readVoteRow with
                          | error e => simp only [h10, except_bind_error] at h; cases h
                          | ok p10 =>
                            rcases p10 with ⟨votes, r10⟩; simp only [h10, except_bind_ok] at h
                            cases h11 : r10.readOption Reader.readU64 with
                            | error e => simp only [h11, except_bind_error] at h; cases h
                            | ok p11 =>
                              rcases p11 with ⟨root, r11⟩; simp only [h11, except_bind_ok] at h
                              cases h12 : r11.readRows 64 readVoterRow with
                              | error e => simp only [h12, except_bind_error] at h; cases h
                              | ok p12 =>
                                rcases p12 with ⟨voters, r12⟩; simp only [h12, except_bind_ok] at h
                                cases h13 : r12.readRows 64 readCreditRow with
                                | error e => simp only [h13, except_bind_error] at h; cases h
                                | ok p13 =>
                                  rcases p13 with ⟨credits, r13⟩; simp only [h13, except_bind_ok] at h
                                  cases h14 : r13.readU64 with
                                  | error e => simp only [h14, except_bind_error] at h; cases h
                                  | ok p14 =>
                                    rcases p14 with ⟨lastSlot, r14⟩; simp only [h14, except_bind_ok] at h
                                    cases h15 : r14.readI64 with
                                    | error e => simp only [h15, except_bind_error] at h; cases h
                                    | ok p15 =>
                                      rcases p15 with ⟨lastTs, r15⟩; simp only [h15, except_bind_ok] at h
                                      split at h
                                      · cases h
                                      · rename_i hconf
                                        split at h
                                        · cases h
                                        · rename_i hvord
                                          split at h
                                          · cases h
                                          · rename_i hvoters
                                            split at h
                                            · cases h
                                            · rename_i hcred
                                              split at h
                                              · cases h
                                              · rename_i hcord
                                                simp only [except_pure] at h
                                                cases h
                                                have b1 := reader_readU32_in_bounds h1
                                                have b2 := reader_readKey_in_bounds h2
                                                have b3 := reader_readKey_in_bounds h3
                                                have b4 := reader_readKey_in_bounds h4
                                                have b5 := reader_readKey_in_bounds h5
                                                have b6 := reader_readU16_in_bounds h6
                                                have b7 := reader_readU16_in_bounds h7
                                                have b8 := reader_readU64_in_bounds h8
                                                have b9 := readOption_in_bounds
                                                  (fun htake => by
                                                    have bt := reader_take_in_bounds htake
                                                    exact ⟨by rw [bt.2.2]; omega, bt.2.2⟩) h9
                                                have b10 := readRows_spec readVoteRow_in_bounds h10
                                                have b11 := readOption_in_bounds
                                                  (fun hu => by
                                                    have bu := reader_readU64_in_bounds hu
                                                    exact ⟨by rw [bu.2.2]; omega, bu.2.2⟩) h11
                                                have b12 := readRows_spec readVoterRow_in_bounds h12
                                                have b13 := readRows_spec readCreditRow_in_bounds h13
                                                have b14 := reader_readU64_in_bounds h14
                                                have b15 := reader_readI64_in_bounds h15
                                                have hdata15 : r15.data = acc.data := by
                                                  rw [b15.2.2, b14.2.2, b13.2.2, b12.2.2,
                                                      b11.2, b10.2.2, b9.2, b8.2.2, b7.2.2,
                                                      b6.2.2, b5.2.2, b4.2.2, b3.2.2, b2.2.2, b1.2.2]
                                                have hpos15 : r15.pos ≤ acc.data.size := by
                                                  have h15' : r14.pos + 8 ≤ r14.data.size := b15.1
                                                  rw [b15.2.1, ← hdata15, b15.2.2]
                                                  exact h15'
                                                have hconf_all : ∀ v ∈ votes, 1 ≤ v.confirmationCount ∧ v.confirmationCount ≤ 31 := by
                                                  intro v hv
                                                  rw [List.any_eq_true] at hconf
                                                  have hv' : ¬ (v ∈ votes ∧ (!(1 ≤ v.confirmationCount && v.confirmationCount ≤ 31)) = true) :=
                                                    fun hx => hconf ⟨v, hx⟩
                                                  have hv'' : ¬ ((!(1 ≤ v.confirmationCount && v.confirmationCount ≤ 31)) = true) :=
                                                    fun hx => hv' ⟨hv, hx⟩
                                                  simp only [Bool.not_eq_true', Bool.and_eq_false_iff,
                                                    decide_eq_false_iff_not, not_or, Decidable.not_not] at hv''
                                                  exact hv''
                                                have hvslots : StrictlyIncreasing (votes.map (·.slot)) := by
                                                  apply strictlyIncreasing_of_bool
                                                  simp only [Bool.not_eq_true', Bool.not_eq_false] at hvord
                                                  exact hvord
                                                have hvnonempty : 1 ≤ voters.length := by
                                                  simp only [Bool.or_eq_true, Bool.not_eq_true', not_or] at hvoters
                                                  cases voters with
                                                  | nil => simp at hvoters
                                                  | cons _ _ => simp
                                                have hvepochs : StrictlyIncreasing (voters.map (·.epoch)) := by
                                                  apply strictlyIncreasing_of_bool
                                                  simp only [Bool.or_eq_true, Bool.not_eq_true', not_or,
                                                    Bool.not_eq_false] at hvoters
                                                  exact hvoters.2
                                                have hcred_all : ∀ c ∈ credits, c.previousCredits ≤ c.credits := by
                                                  intro c hc
                                                  rw [List.any_eq_true] at hcred
                                                  have hc' : ¬ (c ∈ credits ∧ decide (c.previousCredits > c.credits) = true) :=
                                                    fun hx => hcred ⟨c, hx⟩
                                                  have hc'' : ¬ (decide (c.previousCredits > c.credits) = true) :=
                                                    fun hx => hc' ⟨hc, hx⟩
                                                  simp only [decide_eq_true_eq, Nat.not_lt] at hc''
                                                  exact hc''
                                                have hcepochs : StrictlyIncreasing (credits.map (·.epoch)) := by
                                                  apply strictlyIncreasing_of_bool
                                                  simp only [Bool.not_eq_true', Bool.not_eq_false] at hcord
                                                  exact hcord
                                                dsimp only
                                                refine ⟨hhdr'.1, hhdr'.2.1, hhdr'.2.2,
                                                  by omega, by omega, b10.1, hconf_all, hvslots,
                                                  hvnonempty, b12.1, hvepochs, b13.1, hcred_all,
                                                  hcepochs, hpos15, ?_⟩
                                                omega

/-- Accepted vote accounts have both inflation and block commissions ≤ 10,000 bps. -/
theorem decodeVote_commission_bounded {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    st.inflationCommissionBps ≤ 10000 ∧ st.blockCommissionBps ≤ 10000 :=
  let inv := decodeVote_accepted_invariants h
  ⟨inv.2.2.2.1, inv.2.2.2.2.1⟩

/-- Accepted vote accounts have confirmation counts in `[1, 31]` and strictly increasing slots. -/
theorem decodeVote_votes_valid {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    st.votes.length ≤ 31 ∧
    (∀ v ∈ st.votes, 1 ≤ v.confirmationCount ∧ v.confirmationCount ≤ 31) ∧
    StrictlyIncreasing (st.votes.map (·.slot)) :=
  let inv := decodeVote_accepted_invariants h
  ⟨inv.2.2.2.2.2.1, inv.2.2.2.2.2.2.1, inv.2.2.2.2.2.2.2.1⟩

/-- Accepted vote accounts have 1..64 authorized voters with strictly increasing epochs. -/
theorem decodeVote_voters_valid {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    1 ≤ st.authorizedVoters.length ∧
    st.authorizedVoters.length ≤ 64 ∧
    StrictlyIncreasing (st.authorizedVoters.map (·.epoch)) :=
  let inv := decodeVote_accepted_invariants h
  ⟨inv.2.2.2.2.2.2.2.2.1, inv.2.2.2.2.2.2.2.2.2.1, inv.2.2.2.2.2.2.2.2.2.2.1⟩

/-- Accepted vote accounts have ≤ 64 credit rows with non-falling credits and strictly increasing epochs. -/
theorem decodeVote_credits_valid {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    st.epochCredits.length ≤ 64 ∧
    (∀ c ∈ st.epochCredits, c.previousCredits ≤ c.credits) ∧
    StrictlyIncreasing (st.epochCredits.map (·.epoch)) :=
  let inv := decodeVote_accepted_invariants h
  ⟨inv.2.2.2.2.2.2.2.2.2.2.2.1, inv.2.2.2.2.2.2.2.2.2.2.2.2.1, inv.2.2.2.2.2.2.2.2.2.2.2.2.2.1⟩

/-! ## Theorem Group 2: Accepted StakeStateV2 Guarantees -/

/-- Master invariant theorem for accepted delegated `StakeStateV2` accounts:
owner/non-executable/200-byte size, flags ∈ {0, 1}, and exact byte accounting
(`decodedBytes = 197`, `trailingBytes = 3`). -/
theorem decodeStake_accepted_invariants {acc : AccountInput} {st : DecodedStakeState}
    (h : decodeStake acc = .ok st) :
    acc.owner = STAKE_OWNER ∧
    acc.executable = false ∧
    acc.data.size = STAKE_SIZE ∧
    (st.flags = 0 ∨ st.flags = 1) ∧
    st.decodedBytes = 197 ∧
    st.trailingBytes = 3 ∧
    st.decodedBytes ≤ acc.data.size := by
  unfold decodeStake at h
  split at h
  · cases h
  · rename_i hhdr
    have hhdr' : acc.owner = STAKE_OWNER ∧ acc.executable = false ∧ acc.data.size = STAKE_SIZE := by
      simp only [Bool.or_eq_true, bne_iff_ne, ne_eq, not_or, Decidable.not_not, Bool.not_eq_true] at hhdr
      exact ⟨hhdr.1.1, hhdr.1.2, hhdr.2⟩
    cases h1 : ({ data := acc.data, pos := 0 } : Reader).readU32 with
    | error e => simp only [h1, except_bind_error] at h; cases h
    | ok p1 =>
      rcases p1 with ⟨ver, r1⟩; simp only [h1, except_bind_ok] at h
      split at h
      · cases h
      · cases h2 : r1.readU64 with
        | error e => simp only [h2, except_bind_error] at h; cases h
        | ok p2 =>
          rcases p2 with ⟨rent, r2⟩; simp only [h2, except_bind_ok] at h
          cases h3 : r2.readKey with
          | error e => simp only [h3, except_bind_error] at h; cases h
          | ok p3 =>
            rcases p3 with ⟨staker, r3⟩; simp only [h3, except_bind_ok] at h
            cases h4 : r3.readKey with
            | error e => simp only [h4, except_bind_error] at h; cases h
            | ok p4 =>
              rcases p4 with ⟨withdrawer, r4⟩; simp only [h4, except_bind_ok] at h
              cases h5 : r4.readI64 with
              | error e => simp only [h5, except_bind_error] at h; cases h
              | ok p5 =>
                rcases p5 with ⟨lockTs, r5⟩; simp only [h5, except_bind_ok] at h
                cases h6 : r5.readU64 with
                | error e => simp only [h6, except_bind_error] at h; cases h
                | ok p6 =>
                  rcases p6 with ⟨lockEpoch, r6⟩; simp only [h6, except_bind_ok] at h
                  cases h7 : r6.readKey with
                  | error e => simp only [h7, except_bind_error] at h; cases h
                  | ok p7 =>
                    rcases p7 with ⟨custodian, r7⟩; simp only [h7, except_bind_ok] at h
                    cases h8 : r7.readKey with
                    | error e => simp only [h8, except_bind_error] at h; cases h
                    | ok p8 =>
                      rcases p8 with ⟨voter, r8⟩; simp only [h8, except_bind_ok] at h
                      cases h9 : r8.readU64 with
                      | error e => simp only [h9, except_bind_error] at h; cases h
                      | ok p9 =>
                        rcases p9 with ⟨delegated, r9⟩; simp only [h9, except_bind_ok] at h
                        cases h10 : r9.readU64 with
                        | error e => simp only [h10, except_bind_error] at h; cases h
                        | ok p10 =>
                          rcases p10 with ⟨activation, r10⟩; simp only [h10, except_bind_ok] at h
                          cases h11 : r10.readU64 with
                          | error e => simp only [h11, except_bind_error] at h; cases h
                          | ok p11 =>
                            rcases p11 with ⟨deactivation, r11⟩; simp only [h11, except_bind_ok] at h
                            cases h12 : r11.take 8 with
                            | error e => simp only [h12, except_bind_error] at h; cases h
                            | ok p12 =>
                              rcases p12 with ⟨reserved, r12⟩; simp only [h12, except_bind_ok] at h
                              cases h13 : r12.readU64 with
                              | error e => simp only [h13, except_bind_error] at h; cases h
                              | ok p13 =>
                                rcases p13 with ⟨credits, r13⟩; simp only [h13, except_bind_ok] at h
                                cases h14 : r13.readU8 with
                                | error e => simp only [h14, except_bind_error] at h; cases h
                                | ok p14 =>
                                  rcases p14 with ⟨flags, r14⟩; simp only [h14, except_bind_ok] at h
                                  split at h
                                  · cases h
                                  · rename_i hfl
                                    simp only [except_pure] at h
                                    cases h
                                    have b1 := reader_readU32_in_bounds h1
                                    have b2 := reader_readU64_in_bounds h2
                                    have b3 := reader_readKey_in_bounds h3
                                    have b4 := reader_readKey_in_bounds h4
                                    have b5 := reader_readI64_in_bounds h5
                                    have b6 := reader_readU64_in_bounds h6
                                    have b7 := reader_readKey_in_bounds h7
                                    have b8 := reader_readKey_in_bounds h8
                                    have b9 := reader_readU64_in_bounds h9
                                    have b10 := reader_readU64_in_bounds h10
                                    have b11 := reader_readU64_in_bounds h11
                                    have b12 := reader_take_in_bounds h12
                                    have b13 := reader_readU64_in_bounds h13
                                    have b14 := reader_readU8_in_bounds h14
                                    have hpos14 : r14.pos = 197 := by dsimp only at b1; omega
                                    have hflags : flags = 0 ∨ flags = 1 := by
                                      simp only [Bool.and_eq_true, bne_iff_ne, ne_eq, not_and,
                                        Decidable.not_not] at hfl
                                      by_cases h0 : flags = 0
                                      · exact Or.inl h0
                                      · exact Or.inr (hfl h0)
                                    refine ⟨hhdr'.1, hhdr'.2.1, hhdr'.2.2, hflags, hpos14, ?_, ?_⟩
                                    · simp [STAKE_SIZE, hpos14]
                                    · dsimp only; rw [hhdr'.2.2, STAKE_SIZE, hpos14]; omega

/-! ## Theorem Group 3: Determinism and Documented Refusals -/

/-- `decodeVote` is deterministic: identical inputs produce identical outputs. -/
theorem decodeVote_deterministic {a b : AccountInput} (h : a = b) :
    decodeVote a = decodeVote b :=
  congrArg decodeVote h

/-- `decodeStake` is deterministic: identical inputs produce identical outputs. -/
theorem decodeStake_deterministic {a b : AccountInput} (h : a = b) :
    decodeStake a = decodeStake b :=
  congrArg decodeStake h

/-- Every refusal returned by `decodeVote` is one of the 11 documented refusal reasons. -/
theorem decodeVote_refusal_documented {acc : AccountInput} {reason : String}
    (h : decodeVote acc = .error reason) :
    reason ∈ voteRefusalReasons := by
  unfold decodeVote at h
  split at h
  · cases h; simp [voteRefusalReasons]
  · cases h1 : ({ data := acc.data, pos := 0 } : Reader).readU32 with
    | error e => simp only [h1, except_bind_error] at h; cases h; have := reader_readU32_err h1; subst this; simp [voteRefusalReasons]
    | ok p1 =>
      rcases p1 with ⟨ver, r1⟩; simp only [h1, except_bind_ok] at h
      split at h
      · cases h; simp [voteRefusalReasons]
      · cases h2 : r1.readKey with
        | error e => simp only [h2, except_bind_error] at h; cases h; have := reader_readKey_err h2; subst this; simp [voteRefusalReasons]
        | ok p2 =>
          rcases p2 with ⟨node, r2⟩; simp only [h2, except_bind_ok] at h
          cases h3 : r2.readKey with
          | error e => simp only [h3, except_bind_error] at h; cases h; have := reader_readKey_err h3; subst this; simp [voteRefusalReasons]
          | ok p3 =>
            rcases p3 with ⟨withdrawer, r3⟩; simp only [h3, except_bind_ok] at h
            cases h4 : r3.readKey with
            | error e => simp only [h4, except_bind_error] at h; cases h; have := reader_readKey_err h4; subst this; simp [voteRefusalReasons]
            | ok p4 =>
              rcases p4 with ⟨inflation, r4⟩; simp only [h4, except_bind_ok] at h
              cases h5 : r4.readKey with
              | error e => simp only [h5, except_bind_error] at h; cases h; have := reader_readKey_err h5; subst this; simp [voteRefusalReasons]
              | ok p5 =>
                rcases p5 with ⟨blockRev, r5⟩; simp only [h5, except_bind_ok] at h
                cases h6 : r5.readU16 with
                | error e => simp only [h6, except_bind_error] at h; cases h; have := reader_readU16_err h6; subst this; simp [voteRefusalReasons]
                | ok p6 =>
                  rcases p6 with ⟨inflationBps, r6⟩; simp only [h6, except_bind_ok] at h
                  cases h7 : r6.readU16 with
                  | error e => simp only [h7, except_bind_error] at h; cases h; have := reader_readU16_err h7; subst this; simp [voteRefusalReasons]
                  | ok p7 =>
                    rcases p7 with ⟨blockBps, r7⟩; simp only [h7, except_bind_ok] at h
                    cases h8 : r7.readU64 with
                    | error e => simp only [h8, except_bind_error] at h; cases h; have := reader_readU64_err h8; subst this; simp [voteRefusalReasons]
                    | ok p8 =>
                      rcases p8 with ⟨pending, r8⟩; simp only [h8, except_bind_ok] at h
                      split at h
                      · cases h; simp [voteRefusalReasons]
                      · cases h9 : r8.readOption (fun r => r.take 48) with
                        | error e =>
                          simp only [h9, except_bind_error] at h; cases h
                          rcases readOption_err (fun ht => reader_take_err ht) h9 with rfl | rfl <;>
                            simp [voteRefusalReasons]
                        | ok p9 =>
                          rcases p9 with ⟨bls, r9⟩; simp only [h9, except_bind_ok] at h
                          cases h10 : r9.readRows 31 readVoteRow with
                          | error e =>
                            simp only [h10, except_bind_error] at h; cases h
                            rcases readRows_err readVoteRow_err h10 with rfl | rfl <;>
                              simp [voteRefusalReasons]
                          | ok p10 =>
                            rcases p10 with ⟨votes, r10⟩; simp only [h10, except_bind_ok] at h
                            cases h11 : r10.readOption Reader.readU64 with
                            | error e =>
                              simp only [h11, except_bind_error] at h; cases h
                              rcases readOption_err reader_readU64_err h11 with rfl | rfl <;>
                                simp [voteRefusalReasons]
                            | ok p11 =>
                              rcases p11 with ⟨root, r11⟩; simp only [h11, except_bind_ok] at h
                              cases h12 : r11.readRows 64 readVoterRow with
                              | error e =>
                                simp only [h12, except_bind_error] at h; cases h
                                rcases readRows_err readVoterRow_err h12 with rfl | rfl <;>
                                  simp [voteRefusalReasons]
                              | ok p12 =>
                                rcases p12 with ⟨voters, r12⟩; simp only [h12, except_bind_ok] at h
                                cases h13 : r12.readRows 64 readCreditRow with
                                | error e =>
                                  simp only [h13, except_bind_error] at h; cases h
                                  rcases readRows_err readCreditRow_err h13 with rfl | rfl <;>
                                    simp [voteRefusalReasons]
                                | ok p13 =>
                                  rcases p13 with ⟨credits, r13⟩; simp only [h13, except_bind_ok] at h
                                  cases h14 : r13.readU64 with
                                  | error e => simp only [h14, except_bind_error] at h; cases h; have := reader_readU64_err h14; subst this; simp [voteRefusalReasons]
                                  | ok p14 =>
                                    rcases p14 with ⟨lastSlot, r14⟩; simp only [h14, except_bind_ok] at h
                                    cases h15 : r14.readI64 with
                                    | error e => simp only [h15, except_bind_error] at h; cases h; have := reader_readI64_err h15; subst this; simp [voteRefusalReasons]
                                    | ok p15 =>
                                      rcases p15 with ⟨lastTs, r15⟩; simp only [h15, except_bind_ok] at h
                                      split at h
                                      · cases h; simp [voteRefusalReasons]
                                      · split at h
                                        · cases h; simp [voteRefusalReasons]
                                        · split at h
                                          · cases h; simp [voteRefusalReasons]
                                          · split at h
                                            · cases h; simp [voteRefusalReasons]
                                            · split at h
                                              · cases h; simp [voteRefusalReasons]
                                              · simp only [except_pure] at h; cases h

/-- Every refusal returned by `decodeStake` is one of the 4 documented refusal reasons. -/
theorem decodeStake_refusal_documented {acc : AccountInput} {reason : String}
    (h : decodeStake acc = .error reason) :
    reason ∈ stakeRefusalReasons := by
  unfold decodeStake at h
  split at h
  · cases h; simp [stakeRefusalReasons]
  · cases h1 : ({ data := acc.data, pos := 0 } : Reader).readU32 with
    | error e => simp only [h1, except_bind_error] at h; cases h; have := reader_readU32_err h1; subst this; simp [stakeRefusalReasons]
    | ok p1 =>
      rcases p1 with ⟨ver, r1⟩; simp only [h1, except_bind_ok] at h
      split at h
      · cases h; simp [stakeRefusalReasons]
      · cases h2 : r1.readU64 with
        | error e => simp only [h2, except_bind_error] at h; cases h; have := reader_readU64_err h2; subst this; simp [stakeRefusalReasons]
        | ok p2 =>
          rcases p2 with ⟨rent, r2⟩; simp only [h2, except_bind_ok] at h
          cases h3 : r2.readKey with
          | error e => simp only [h3, except_bind_error] at h; cases h; have := reader_readKey_err h3; subst this; simp [stakeRefusalReasons]
          | ok p3 =>
            rcases p3 with ⟨staker, r3⟩; simp only [h3, except_bind_ok] at h
            cases h4 : r3.readKey with
            | error e => simp only [h4, except_bind_error] at h; cases h; have := reader_readKey_err h4; subst this; simp [stakeRefusalReasons]
            | ok p4 =>
              rcases p4 with ⟨withdrawer, r4⟩; simp only [h4, except_bind_ok] at h
              cases h5 : r4.readI64 with
              | error e => simp only [h5, except_bind_error] at h; cases h; have := reader_readI64_err h5; subst this; simp [stakeRefusalReasons]
              | ok p5 =>
                rcases p5 with ⟨lockTs, r5⟩; simp only [h5, except_bind_ok] at h
                cases h6 : r5.readU64 with
                | error e => simp only [h6, except_bind_error] at h; cases h; have := reader_readU64_err h6; subst this; simp [stakeRefusalReasons]
                | ok p6 =>
                  rcases p6 with ⟨lockEpoch, r6⟩; simp only [h6, except_bind_ok] at h
                  cases h7 : r6.readKey with
                  | error e => simp only [h7, except_bind_error] at h; cases h; have := reader_readKey_err h7; subst this; simp [stakeRefusalReasons]
                  | ok p7 =>
                    rcases p7 with ⟨custodian, r7⟩; simp only [h7, except_bind_ok] at h
                    cases h8 : r7.readKey with
                    | error e => simp only [h8, except_bind_error] at h; cases h; have := reader_readKey_err h8; subst this; simp [stakeRefusalReasons]
                    | ok p8 =>
                      rcases p8 with ⟨voter, r8⟩; simp only [h8, except_bind_ok] at h
                      cases h9 : r8.readU64 with
                      | error e => simp only [h9, except_bind_error] at h; cases h; have := reader_readU64_err h9; subst this; simp [stakeRefusalReasons]
                      | ok p9 =>
                        rcases p9 with ⟨delegated, r9⟩; simp only [h9, except_bind_ok] at h
                        cases h10 : r9.readU64 with
                        | error e => simp only [h10, except_bind_error] at h; cases h; have := reader_readU64_err h10; subst this; simp [stakeRefusalReasons]
                        | ok p10 =>
                          rcases p10 with ⟨activation, r10⟩; simp only [h10, except_bind_ok] at h
                          cases h11 : r10.readU64 with
                          | error e => simp only [h11, except_bind_error] at h; cases h; have := reader_readU64_err h11; subst this; simp [stakeRefusalReasons]
                          | ok p11 =>
                            rcases p11 with ⟨deactivation, r11⟩; simp only [h11, except_bind_ok] at h
                            cases h12 : r11.take 8 with
                            | error e => simp only [h12, except_bind_error] at h; cases h; have := reader_take_err h12; subst this; simp [stakeRefusalReasons]
                            | ok p12 =>
                              rcases p12 with ⟨reserved, r12⟩; simp only [h12, except_bind_ok] at h
                              cases h13 : r12.readU64 with
                              | error e => simp only [h13, except_bind_error] at h; cases h; have := reader_readU64_err h13; subst this; simp [stakeRefusalReasons]
                              | ok p13 =>
                                rcases p13 with ⟨credits, r13⟩; simp only [h13, except_bind_ok] at h
                                cases h14 : r13.readU8 with
                                | error e => simp only [h14, except_bind_error] at h; cases h; have := reader_readU8_err h14; subst this; simp [stakeRefusalReasons]
                                | ok p14 =>
                                  rcases p14 with ⟨flags, r14⟩; simp only [h14, except_bind_ok] at h
                                  split at h
                                  · cases h; simp [stakeRefusalReasons]
                                  · simp only [except_pure] at h; cases h

/-! ## Theorem Group 4: No Out-of-Bounds Reads -/

/-- Accepted `decodeVote` never reads past `acc.data.size`. -/
theorem decodeVote_no_oob_reads {acc : AccountInput} {st : DecodedVoteState}
    (h : decodeVote acc = .ok st) :
    st.decodedBytes ≤ acc.data.size :=
  (decodeVote_accepted_invariants h).2.2.2.2.2.2.2.2.2.2.2.2.2.2.1

/-- Accepted `decodeStake` never reads past `acc.data.size`. -/
theorem decodeStake_no_oob_reads {acc : AccountInput} {st : DecodedStakeState}
    (h : decodeStake acc = .ok st) :
    st.decodedBytes ≤ acc.data.size :=
  (decodeStake_accepted_invariants h).2.2.2.2.2.2

/-! ## Axiom Audit -/

#print axioms reader_take_in_bounds
#print axioms decodeVote_accepted_invariants
#print axioms decodeVote_commission_bounded
#print axioms decodeVote_votes_valid
#print axioms decodeVote_voters_valid
#print axioms decodeVote_credits_valid
#print axioms decodeStake_accepted_invariants
#print axioms decodeVote_deterministic
#print axioms decodeStake_deterministic
#print axioms decodeVote_refusal_documented
#print axioms decodeStake_refusal_documented
#print axioms decodeVote_no_oob_reads
#print axioms decodeStake_no_oob_reads

end Cv17Lean
