import Governance
import Review

namespace CrustGovernance.Gov04

def voteCode : Vote → Nat
  | .abstain => 0
  | .yes => 1
  | .no => 2

def statusCode : ReviewStatus → Nat
  | .withdrawn => 0
  | .pendingEndorsement => 1
  | .pendingReviewWindow => 2
  | .readyForHumanReview => 3

def rowCsv (p : Proposal) (now : Nat) : String :=
  let b := p.ballot
  let w := if p.withdrawn then 1 else 0
  let r := if reviewReady p now then 1 else 0
  let s := statusCode (status p now)
  s!"{voteCode b.a},{voteCode b.b},{voteCode b.c},{p.reviewAfter},{now},{w},{r},{s}"

def allRows : List String :=
  cases.map fun (p, n) => rowCsv p n

#eval IO.println (String.intercalate "\n" allRows)

end CrustGovernance.Gov04
