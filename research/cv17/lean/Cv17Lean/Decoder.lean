/-!
# CV-17 VoteStateV4 and StakeStateV2 Inventory Decoders (Lean 4.36.0)

Models the bounded Python inventory decoders:
- `research/cv17/vote_state_inventory.py`
- `research/cv17/stake_inventory.py`

Offline research model only. Does not perform stake authentication, effective
stake calculation, vote execution, consensus, or voting.
-/

namespace Cv17Lean

def VOTE_OWNER : String := "Vote111111111111111111111111111111111111111"
def STAKE_OWNER : String := "Stake11111111111111111111111111111111111111"

def VOTE_SIZE : Nat := 3762
def STAKE_SIZE : Nat := 200
def U64_MAX : Nat := (1 <<< 64) - 1
def I64_SIGN_BIT : Nat := 1 <<< 63
def TWO_POW_64 : Nat := 1 <<< 64

structure AccountInput where
  owner : String
  executable : Bool
  data : ByteArray
  deriving BEq

structure Reader where
  data : ByteArray
  pos : Nat

/-- Take `n` bytes starting at `r.pos`, refusing with `"truncated vote state"`
if `r.pos + n > r.data.size`. Never reads past `r.data.size`. -/
def Reader.take (r : Reader) (n : Nat) : Except String (ByteArray × Reader) :=
  if r.pos + n ≤ r.data.size then
    let slice := r.data.extract r.pos (r.pos + n)
    .ok (slice, { r with pos := r.pos + n })
  else
    .error "truncated vote state"

def leNat (bs : ByteArray) : Nat :=
  let rec go (i : Nat) (acc : Nat) : Nat :=
    if h : i < bs.size then
      go (i + 1) (acc + (bs.get i h).toNat * (1 <<< (8 * i)))
    else
      acc
  go 0 0

def Reader.readU8 (r : Reader) : Except String (Nat × Reader) := do
  let (bs, r') ← r.take 1
  pure (leNat bs, r')

def Reader.readU16 (r : Reader) : Except String (Nat × Reader) := do
  let (bs, r') ← r.take 2
  pure (leNat bs, r')

def Reader.readU32 (r : Reader) : Except String (Nat × Reader) := do
  let (bs, r') ← r.take 4
  pure (leNat bs, r')

def Reader.readU64 (r : Reader) : Except String (Nat × Reader) := do
  let (bs, r') ← r.take 8
  pure (leNat bs, r')

def Reader.readI64 (r : Reader) : Except String (Int × Reader) := do
  let (u, r') ← r.readU64
  let signed : Int :=
    if u ≥ I64_SIGN_BIT then (u : Int) - (TWO_POW_64 : Int) else (u : Int)
  pure (signed, r')

def Reader.readKey (r : Reader) : Except String (ByteArray × Reader) :=
  r.take 32

def Reader.readOption {α : Type} (r : Reader) (read : Reader → Except String (α × Reader)) :
    Except String (Option α × Reader) := do
  let (flag, r1) ← r.readU8
  if flag == 0 then
    pure (none, r1)
  else if flag == 1 then
    let (v, r2) ← read r1
    pure (some v, r2)
  else
    .error "invalid option discriminant"

def readMany {α : Type} (count : Nat) (r : Reader)
    (read : Reader → Except String (α × Reader)) :
    Except String (List α × Reader) :=
  match count with
  | 0 => pure ([], r)
  | n + 1 => do
    let (x, r1) ← read r
    let (xs, r2) ← readMany n r1 read
    pure (x :: xs, r2)

def Reader.readRows {α : Type} (r : Reader) (maximum : Nat)
    (read : Reader → Except String (α × Reader)) :
    Except String (List α × Reader) := do
  let (count, r1) ← r.readU64
  if count > maximum then
    .error "unsupported collection size"
  else
    readMany count r1 read

/-- Strictly increasing check matching `not any(a >= b for a, b in zip(xs, xs[1:]))`. -/
def strictlyIncreasingBool : List Nat → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => (a < b) && strictlyIncreasingBool (b :: rest)

/-- Propositional strictly increasing predicate over `List Nat`. -/
def StrictlyIncreasing : List Nat → Prop
  | [] => True
  | [_] => True
  | a :: b :: rest => a < b ∧ StrictlyIncreasing (b :: rest)

structure VoteLockout where
  latency : Nat
  slot : Nat
  confirmationCount : Nat
  deriving BEq

structure AuthorizedVoter where
  epoch : Nat
  pubkey : ByteArray
  deriving BEq

structure EpochCredit where
  epoch : Nat
  credits : Nat
  previousCredits : Nat
  deriving BEq

structure BlockTimestamp where
  slot : Nat
  unixTimestamp : Int
  deriving BEq

structure DecodedVoteState where
  node : ByteArray
  withdrawer : ByteArray
  inflationRewardsCollector : ByteArray
  blockRevenueCollector : ByteArray
  inflationCommissionBps : Nat
  blockCommissionBps : Nat
  pendingDelegatorRewards : Nat
  blsPubkeyCompressed : Option ByteArray
  votes : List VoteLockout
  root : Option Nat
  rootEqualsFirstVote : Bool
  authorizedVoters : List AuthorizedVoter
  epochCredits : List EpochCredit
  lastTimestamp : BlockTimestamp
  decodedBytes : Nat
  trailingBytes : Nat
  deriving BEq

structure StakeLockup where
  unixTimestamp : Int
  epoch : Nat
  custodian : ByteArray
  deriving BEq

structure DecodedStakeState where
  storedRentReserve : Nat
  staker : ByteArray
  withdrawer : ByteArray
  lockup : StakeLockup
  delegatedVoteAccount : ByteArray
  delegatedLamports : Nat
  activationEpoch : Nat
  deactivationEpoch : Nat
  bootstrapEpochMarker : Bool
  notDeactivatedEpochMarker : Bool
  reserved : ByteArray
  creditsObserved : Nat
  flags : Nat
  decodedBytes : Nat
  trailingBytes : Nat
  deriving BEq

def readVoteRow (r : Reader) : Except String (VoteLockout × Reader) := do
  let (latency, r1) ← r.readU8
  let (slot, r2) ← r1.readU64
  let (conf, r3) ← r2.readU32
  pure ({ latency, slot, confirmationCount := conf }, r3)

def readVoterRow (r : Reader) : Except String (AuthorizedVoter × Reader) := do
  let (epoch, r1) ← r.readU64
  let (pubkey, r2) ← r1.readKey
  pure ({ epoch, pubkey }, r2)

def readCreditRow (r : Reader) : Except String (EpochCredit × Reader) := do
  let (epoch, r1) ← r.readU64
  let (credits, r2) ← r1.readU64
  let (prev, r3) ← r2.readU64
  pure ({ epoch, credits, previousCredits := prev }, r3)

/-- Exact set of documented refusal reason strings for `decodeVote`. -/
def voteRefusalReasons : List String :=
  [ "not a supported owned nonexecutable vote account"
  , "truncated vote state"
  , "only VoteStateV4 supported"
  , "unsupported commission"
  , "invalid option discriminant"
  , "unsupported collection size"
  , "unsupported confirmation count"
  , "unordered vote slots"
  , "missing or noncanonical voter epochs"
  , "invalid credit history"
  , "unordered credit epochs"
  ]

/-- Exact set of documented refusal reason strings for `decodeStake`. -/
def stakeRefusalReasons : List String :=
  [ "not a supported stake account"
  , "truncated vote state"
  , "only delegated StakeStateV2 supported"
  , "unrecognized stake flags"
  ]

/-- Lean 4.36.0 model of `research/cv17/vote_state_inventory.py:decode`. -/
def decodeVote (acc : AccountInput) : Except String DecodedVoteState := do
  if acc.owner != VOTE_OWNER || acc.executable || acc.data.size != VOTE_SIZE then
    .error "not a supported owned nonexecutable vote account"
  else
  let r0 : Reader := { data := acc.data, pos := 0 }
  let (ver, r1) ← r0.readU32
  if ver != 3 then
    .error "only VoteStateV4 supported"
  else
  let (node, r2) ← r1.readKey
  let (withdrawer, r3) ← r2.readKey
  let (inflation, r4) ← r3.readKey
  let (blockRev, r5) ← r4.readKey
  let (inflationBps, r6) ← r5.readU16
  let (blockBps, r7) ← r6.readU16
  let (pending, r8) ← r7.readU64
  if max inflationBps blockBps > 10000 then
    .error "unsupported commission"
  else
  let (bls, r9) ← r8.readOption (fun r => r.take 48)
  let (votes, r10) ← r9.readRows 31 readVoteRow
  let (root, r11) ← r10.readOption Reader.readU64
  let (voters, r12) ← r11.readRows 64 readVoterRow
  let (credits, r13) ← r12.readRows 64 readCreditRow
  let (lastSlot, r14) ← r13.readU64
  let (lastTs, r15) ← r14.readI64
  if votes.any (fun v => !(1 ≤ v.confirmationCount && v.confirmationCount ≤ 31)) then
    .error "unsupported confirmation count"
  else if !strictlyIncreasingBool (votes.map (·.slot)) then
    .error "unordered vote slots"
  else if voters.isEmpty || !strictlyIncreasingBool (voters.map (·.epoch)) then
    .error "missing or noncanonical voter epochs"
  else if credits.any (fun c => c.previousCredits > c.credits) then
    .error "invalid credit history"
  else if !strictlyIncreasingBool (credits.map (·.epoch)) then
    .error "unordered credit epochs"
  else
  let rootEqFirst :=
    match votes, root with
    | v :: _, some rSlot => rSlot == v.slot
    | _, _ => false
  pure {
    node
    withdrawer
    inflationRewardsCollector := inflation
    blockRevenueCollector := blockRev
    inflationCommissionBps := inflationBps
    blockCommissionBps := blockBps
    pendingDelegatorRewards := pending
    blsPubkeyCompressed := bls
    votes
    root
    rootEqualsFirstVote := rootEqFirst
    authorizedVoters := voters
    epochCredits := credits
    lastTimestamp := { slot := lastSlot, unixTimestamp := lastTs }
    decodedBytes := r15.pos
    trailingBytes := VOTE_SIZE - r15.pos
  }

/-- Lean 4.36.0 model of `research/cv17/stake_inventory.py:decode`. -/
def decodeStake (acc : AccountInput) : Except String DecodedStakeState := do
  if acc.owner != STAKE_OWNER || acc.executable || acc.data.size != STAKE_SIZE then
    .error "not a supported stake account"
  else
  let r0 : Reader := { data := acc.data, pos := 0 }
  let (ver, r1) ← r0.readU32
  if ver != 2 then
    .error "only delegated StakeStateV2 supported"
  else
  let (rent, r2) ← r1.readU64
  let (staker, r3) ← r2.readKey
  let (withdrawer, r4) ← r3.readKey
  let (lockTs, r5) ← r4.readI64
  let (lockEpoch, r6) ← r5.readU64
  let (custodian, r7) ← r6.readKey
  let (voter, r8) ← r7.readKey
  let (delegated, r9) ← r8.readU64
  let (activation, r10) ← r9.readU64
  let (deactivation, r11) ← r10.readU64
  let (reserved, r12) ← r11.take 8
  let (credits, r13) ← r12.readU64
  let (flags, r14) ← r13.readU8
  if flags != 0 && flags != 1 then
    .error "unrecognized stake flags"
  else
  pure {
    storedRentReserve := rent
    staker
    withdrawer
    lockup := { unixTimestamp := lockTs, epoch := lockEpoch, custodian }
    delegatedVoteAccount := voter
    delegatedLamports := delegated
    activationEpoch := activation
    deactivationEpoch := deactivation
    bootstrapEpochMarker := activation == U64_MAX
    notDeactivatedEpochMarker := deactivation == U64_MAX
    reserved
    creditsObserved := credits
    flags
    decodedBytes := r14.pos
    trailingBytes := STAKE_SIZE - r14.pos
  }

end Cv17Lean
