# Lexical resource invariant model

Lean 4.36.0 checks six abstract state lemmas: initial validity, shared and
exclusive loan creation, loan termination, and resource consumption preserve
an invariant of no simultaneous writer/readers and no loan on a consumed owner.
Each lemma declares its premises. This is a single abstract resource model,
not a soundness theorem for the parser, checker, native backend, or all Crust.
The link between these transitions and the implementation is not yet proved.
Run `lean -DwarningAsError=true research/ownership-model/Lexical.lean`.
All six declarations depend only on Lean's standard `propext` axiom.

## Executable abstract transition correspondence
`Correspondence.lean` defines a computable transition function and a separate
declarative transition relation for one resource. The kernel-checked
`accepted_step` theorem establishes that a successful transition of the
computable model belongs to the relation. This moves toward implementation
correspondence, but the Python checker/parser has not been formally linked
to this transition function. It is not a claim of full compiler soundness.
Run `lean -DwarningAsError=true research/ownership-model/Correspondence.lean`.
The theorem uses only the three standard Lean axioms.
