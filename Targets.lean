namespace Crust.TargetModel

inductive Chain where
  | solana | bitcoin | ethereum | zcash
  deriving DecidableEq

inductive Evidence where
  | solanaFinalized | bitcoinDepth | ethereumFinalized | zcashTransparentDepth
  deriving DecidableEq

def expected : Chain → Evidence
  | .solana => .solanaFinalized
  | .bitcoin => .bitcoinDepth
  | .ethereum => .ethereumFinalized
  | .zcash => .zcashTransparentDepth

def shapeOK (chain : Chain) (evidence : Evidence) : Prop :=
  evidence = expected chain

instance (chain : Chain) (evidence : Evidence) : Decidable (shapeOK chain evidence) :=
  inferInstanceAs (Decidable (evidence = expected chain))

theorem rejects_wrong_evidence (chain : Chain) (evidence : Evidence)
    (different : evidence ≠ expected chain) : ¬ shapeOK chain evidence :=
  different

theorem distinct_targets_have_distinct_evidence (a b : Chain)
    (different : a ≠ b) : expected a ≠ expected b := by
  cases a <;> cases b <;> simp_all [expected]

theorem solana_shape : shapeOK .solana .solanaFinalized := rfl
theorem bitcoin_shape : shapeOK .bitcoin .bitcoinDepth := rfl
theorem ethereum_shape : shapeOK .ethereum .ethereumFinalized := rfl
theorem zcash_shape : shapeOK .zcash .zcashTransparentDepth := rfl

#print axioms rejects_wrong_evidence
#print axioms solana_shape
#print axioms bitcoin_shape
#print axioms ethereum_shape
#print axioms zcash_shape

end Crust.TargetModel
