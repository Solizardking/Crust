import VotorLab
import Lean
/-! Fails if any theorem of this package rests on more than the three standard axioms of Lean. -/
open Lean Elab Command
run_cmd do
  let env ← getEnv
  let allowed : List Name := [``propext, ``Classical.choice, ``Quot.sound]
  let mut count := 0
  for (n, info) in env.constants.map₁.toList do
    let some i := env.getModuleIdxFor? n | continue
    if (`VotorLab).isPrefixOf env.header.moduleNames[i.toNat]! then
      for a in ← liftCoreM (collectAxioms n) do
        unless allowed.contains a do throwError "{n} uses {a}"
      if info matches .axiomInfo _ then throwError "{n} is an axiom"
      if info matches .thmInfo _ then unless n.isInternalDetail do count := count + 1
  logInfo m!"{count} theorems, axioms within {allowed}"
#check @CrustAfterglow.Votor.run_safety
#check @CrustAfterglow.Votor.file_safety
#print axioms CrustAfterglow.Votor.run_safety
#print axioms CrustAfterglow.Votor.slot_resolves
#print axioms CrustAfterglow.Votor.fast_final
#print axioms CrustAfterglow.Votor.slow_final
#print axioms CrustAfterglow.Votor.file_safety
