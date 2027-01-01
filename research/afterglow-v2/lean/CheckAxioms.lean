import CrustAncestry
import Lean
/-! Fails if any theorem of this package rests on more than the three standard axioms of Lean. -/
open Lean Elab Command
run_cmd do
  let env ← getEnv
  let allowed : List Name := [``propext, ``Classical.choice, ``Quot.sound]
  let mut count := 0
  for (n, info) in env.constants.map₁.toList do
    if (`CrustAncestry).isPrefixOf (privateToUserName n) then
      let used ← liftCoreM (collectAxioms n)
      for a in used do
        unless allowed.contains a do throwError "{n} uses {a}"
      if info matches .axiomInfo _ then throwError "{n} is an axiom"
      if info matches .thmInfo _ then unless n.isInternalDetail do count := count + 1
  logInfo m!"{count} theorems, axioms within {allowed}"
#print axioms CrustAncestry.accept_sound
#print axioms CrustAncestry.block_names
#print axioms CrustAncestry.checker_sound
