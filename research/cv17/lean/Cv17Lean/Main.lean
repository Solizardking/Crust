import Cv17Lean.Decoder

/-!
# Native Lean 4.36.0 Differential CLI (`cv17_lean_diff`)

Reads tab-separated account lines from stdin:
  `<kind>\t<owner>\t<executable:0|1>\t<hex_bytes>`

Emits one JSON line per input to stdout with either:
  `{"status":"refused","reason":"..."}`
or:
  `{"status":"accepted","state":{...}}`
-/

namespace Cv17Lean.Main

def hexVal (c : Char) : Option UInt8 :=
  if '0' ≤ c && c ≤ '9' then some (UInt8.ofNat (c.toNat - '0'.toNat))
  else if 'a' ≤ c && c ≤ 'f' then some (UInt8.ofNat (c.toNat - 'a'.toNat + 10))
  else if 'A' ≤ c && c ≤ 'F' then some (UInt8.ofNat (c.toNat - 'A'.toNat + 10))
  else none

def decodeHex (s : String) : Except String ByteArray := do
  let cs := s.toList
  if cs.length % 2 != 0 then
    .error "odd hex length"
  let rec go (xs : List Char) (acc : ByteArray) : Except String ByteArray :=
    match xs with
    | [] => .ok acc
    | a :: b :: rest =>
      match hexVal a, hexVal b with
      | some hi, some lo => go rest (acc.push ((hi <<< 4) ||| lo))
      | _, _ => .error "invalid hex character"
    | _ => .error "odd hex length"
  go cs ByteArray.empty

def hexDigit (n : Nat) : Char :=
  if n < 10 then Char.ofNat ('0'.toNat + n)
  else Char.ofNat ('a'.toNat + (n - 10))

def encodeHex (bs : ByteArray) : String :=
  let rec go (i : Nat) (acc : List Char) : List Char :=
    if h : i < bs.size then
      let b := (bs.get i h).toNat
      go (i + 1) (hexDigit (b % 16) :: hexDigit (b / 16) :: acc)
    else
      acc.reverse
  String.ofList (go 0 [])

def jsonEscape (s : String) : String :=
  let rec go (cs : List Char) (acc : List Char) : List Char :=
    match cs with
    | [] => acc.reverse
    | '"' :: rest => go rest ('"' :: '\\' :: acc)
    | '\\' :: rest => go rest ('\\' :: '\\' :: acc)
    | '\n' :: rest => go rest ('n' :: '\\' :: acc)
    | c :: rest => go rest (c :: acc)
  "\"" ++ String.ofList (go s.toList []) ++ "\""

def jsonBool (b : Bool) : String :=
  if b then "true" else "false"

def jsonList (items : List String) : String :=
  "[" ++ String.intercalate "," items ++ "]"

def jsonVoteLockout (v : VoteLockout) : String :=
  "{\"latency\":" ++ toString v.latency ++
  ",\"slot\":" ++ toString v.slot ++
  ",\"confirmation_count\":" ++ toString v.confirmationCount ++ "}"

def jsonVoter (v : AuthorizedVoter) : String :=
  "{\"epoch\":" ++ toString v.epoch ++
  ",\"pubkey_hex\":" ++ jsonEscape (encodeHex v.pubkey) ++ "}"

def jsonCredit (c : EpochCredit) : String :=
  "{\"epoch\":" ++ toString c.epoch ++
  ",\"credits\":" ++ toString c.credits ++
  ",\"previous_credits\":" ++ toString c.previousCredits ++ "}"

def jsonVoteState (st : DecodedVoteState) : String :=
  let blsJson := match st.blsPubkeyCompressed with
    | none => "null"
    | some bs => jsonEscape (encodeHex bs)
  let rootJson := match st.root with
    | none => "null"
    | some r => toString r
  "{" ++
  "\"node_hex\":" ++ jsonEscape (encodeHex st.node) ++ "," ++
  "\"withdrawer_hex\":" ++ jsonEscape (encodeHex st.withdrawer) ++ "," ++
  "\"inflation_rewards_collector_hex\":" ++ jsonEscape (encodeHex st.inflationRewardsCollector) ++ "," ++
  "\"block_revenue_collector_hex\":" ++ jsonEscape (encodeHex st.blockRevenueCollector) ++ "," ++
  "\"inflation_commission_bps\":" ++ toString st.inflationCommissionBps ++ "," ++
  "\"block_commission_bps\":" ++ toString st.blockCommissionBps ++ "," ++
  "\"pending_delegator_rewards\":" ++ toString st.pendingDelegatorRewards ++ "," ++
  "\"bls_pubkey_compressed_hex\":" ++ blsJson ++ "," ++
  "\"votes\":" ++ jsonList (st.votes.map jsonVoteLockout) ++ "," ++
  "\"root\":" ++ rootJson ++ "," ++
  "\"root_equals_first_vote\":" ++ jsonBool st.rootEqualsFirstVote ++ "," ++
  "\"authorized_voters\":" ++ jsonList (st.authorizedVoters.map jsonVoter) ++ "," ++
  "\"epoch_credits\":" ++ jsonList (st.epochCredits.map jsonCredit) ++ "," ++
  "\"last_timestamp\":{\"slot\":" ++ toString st.lastTimestamp.slot ++
    ",\"unix_timestamp\":" ++ toString st.lastTimestamp.unixTimestamp ++ "}," ++
  "\"decoded_bytes\":" ++ toString st.decodedBytes ++ "," ++
  "\"trailing_bytes\":" ++ toString st.trailingBytes ++
  "}"

def jsonStakeState (st : DecodedStakeState) : String :=
  "{" ++
  "\"stored_rent_reserve\":" ++ toString st.storedRentReserve ++ "," ++
  "\"staker_hex\":" ++ jsonEscape (encodeHex st.staker) ++ "," ++
  "\"withdrawer_hex\":" ++ jsonEscape (encodeHex st.withdrawer) ++ "," ++
  "\"lockup\":{\"unix_timestamp\":" ++ toString st.lockup.unixTimestamp ++
    ",\"epoch\":" ++ toString st.lockup.epoch ++
    ",\"custodian_hex\":" ++ jsonEscape (encodeHex st.lockup.custodian) ++ "}," ++
  "\"delegated_vote_account_hex\":" ++ jsonEscape (encodeHex st.delegatedVoteAccount) ++ "," ++
  "\"delegated_lamports\":" ++ toString st.delegatedLamports ++ "," ++
  "\"activation_epoch\":" ++ toString st.activationEpoch ++ "," ++
  "\"deactivation_epoch\":" ++ toString st.deactivationEpoch ++ "," ++
  "\"bootstrap_epoch_marker\":" ++ jsonBool st.bootstrapEpochMarker ++ "," ++
  "\"not_deactivated_epoch_marker\":" ++ jsonBool st.notDeactivatedEpochMarker ++ "," ++
  "\"reserved_hex\":" ++ jsonEscape (encodeHex st.reserved) ++ "," ++
  "\"credits_observed\":" ++ toString st.creditsObserved ++ "," ++
  "\"flags\":" ++ toString st.flags ++ "," ++
  "\"decoded_bytes\":" ++ toString st.decodedBytes ++ "," ++
  "\"trailing_bytes\":" ++ toString st.trailingBytes ++
  "}"

def stripLineEnding (s : String) : String :=
  String.ofList (s.toList.reverse.dropWhile (fun c => c == '\n' || c == '\r')).reverse

def processLine (line : String) : String :=
  let trimmed := stripLineEnding line
  let parts := trimmed.splitOn "\t"
  match parts with
  | [kind, owner, execStr, hexStr] =>
    let dataHex := if hexStr == "-" then "" else hexStr
    match decodeHex dataHex with
    | .error err =>
      "{\"status\":\"error\",\"reason\":" ++ jsonEscape err ++ "}"
    | .ok data =>
      let acc : AccountInput := {
        owner
        executable := execStr == "1"
        data
      }
      if kind == "vote" then
        match decodeVote acc with
        | .error reason =>
          "{\"status\":\"refused\",\"reason\":" ++ jsonEscape reason ++ "}"
        | .ok st =>
          "{\"status\":\"accepted\",\"state\":" ++ jsonVoteState st ++ "}"
      else if kind == "stake" then
        match decodeStake acc with
        | .error reason =>
          "{\"status\":\"refused\",\"reason\":" ++ jsonEscape reason ++ "}"
        | .ok st =>
          "{\"status\":\"accepted\",\"state\":" ++ jsonStakeState st ++ "}"
      else
        "{\"status\":\"error\",\"reason\":\"unknown kind\"}"
  | _ =>
    "{\"status\":\"error\",\"reason\":\"malformed input line\"}"

partial def loop (stdin : IO.FS.Stream) (stdout : IO.FS.Stream) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then
    pure ()
  else
    stdout.putStrLn (processLine line)
    loop stdin stdout

end Cv17Lean.Main

def main : IO Unit := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  Cv17Lean.Main.loop stdin stdout
