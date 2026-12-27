-- GOV-04 probe: print the 162 fictional cases of the pinned governance model
-- (Percolator × Crust PR #41, Governance.lean + Review.lean) as CSV.
-- Run from a directory holding the pinned Governance.olean and Review.olean:
--   LEAN_PATH=. lean emit_lean_cases.lean > governance_cases.csv
import Review
open CrustGovernance

def vstr : Vote -> String
  | .abstain => "abstain"
  | .yes => "yes"
  | .no => "no"

def sstr : ReviewStatus -> String
  | .withdrawn => "withdrawn"
  | .pendingEndorsement => "pendingEndorsement"
  | .pendingReviewWindow => "pendingReviewWindow"
  | .readyForHumanReview => "readyForHumanReview"

def row (x : Proposal × Nat) : String :=
  let p := x.1
  let n := x.2
  s!"{p.reference},{vstr p.ballot.a},{vstr p.ballot.b},{vstr p.ballot.c},{p.withdrawn},{p.reviewAfter},{n},{reviewReady p n},{sstr (status p n)},{oracle p n}"

#eval IO.println "reference,a,b,c,withdrawn,reviewAfter,now,reviewReady,status,oracle"
#eval cases.forM fun x => IO.println (row x)
