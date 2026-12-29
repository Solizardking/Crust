"""Crust prover: compile a chain spec and discharge its obligations.

Modeled on rattle-prover's discipline, with Crust as the language
being proved (no Rattle/AnTT dependency, no AnTT verdicts):

- Kernel-first verdicts. An obligation is `proved` only when a real
  checker accepted it: the local Lean kernel (exit code 0, axiom list
  audited via `#print axioms`), a prover v2 endpoint response that
  carries an explicit kernel verdict, or an Aristotle intake verdict
  under the existing adapter's verdict law. Host-side agreement, model
  confidence and status flags are never evidence.
- Open obligations stay open. A failed or unattempted obligation is
  reported with its last refusal/reason attached; a receipt whose
  summary claimed otherwise would be rejected by `verify_receipt`.
- Kernel evidence and chain anchors are separate record types
  (conformance/proof_request.py). This lane mints no chain anchors.
"""
