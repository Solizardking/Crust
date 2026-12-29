# aristotle-agent integration: the prover-intake backend

`conformance/aristotle.py` makes
[Solizardking/aristotle-agent](https://github.com/Solizardking/aristotle-agent)
(the "Son of Anton" operator agent for Harmonic's Aristotle platform,
pinned here at commit `17a9db35aed7b212ccf55c51a8b5f1bb0914bf31`) the real
backend behind the Crust prover intake contract defined in
`docs/receipt-conformance.md`. It is an adapter between the two repos'
native record shapes; it changes no shared interface in either repo.

## Data flow

    Crust proof request (crust/proof-request/v1)
      + the Lean model source it names (exact bytes, sha256-bound)
        |  conformance.aristotle.write_bundle
        v
    aristotle-agent bundle (staged directory)
      SPEC.md      one property, in aristotle-agent's canonical parseable
                   shape:  - **R-1 `consume_once`**: Prove the theorem ...
      PROMPT.txt   verify SPEC.md; do not change any statement
      <Model>.lean the model source, byte-identical to the request digest
      manifest.json  request binding + bundle content_hash, computed
                   exactly as aristotle_api/bundles.py computes it
                   (sha256 over "path NUL sha256(file bytes)", sorted)
        |  a backend object submits (see Backends)
        v
    aristotle-agent run result (verbatim)
      {project_id, task_status, properties: [{name, status, evidence,
       why, source, artifacts}]}   -- the shape of
       aristotle_solana.agent.properties / RunResult
        |  conformance.aristotle.evidence_from_result
        v
    Crust kernel-check evidence (crust/kernel-check-evidence/v1)
      wrapped in crust/aristotle-intake-result/v1, which carries the
      backend attribution (repo, commit, project id, task status), the
      matched property row verbatim, and the claim caveats below.

Before staging, the bundle passes a secret scan (PEM blocks, `PRIVATE
KEY` markers, mnemonic / seed-phrase text, `api_key=` assignments) that
mirrors aristotle-agent's upload gate: a hit refuses staging.

## Record mapping

| Crust | aristotle-agent |
| --- | --- |
| proof request `theorem` (e.g. `Crust.P1.consume_once`) | SPEC property name = last dotted segment (`consume_once`); the full name stays in the statement text and the manifest |
| proof request `source_sha256` / `artifact_sha256` | quoted in SPEC.md and `manifest.json`; the staged model file is the exact source bytes |
| proof request `checker` / `checker_version` (`lean` / `4.36.0`, the `lean-toolchain` pin) | the checker the verdict is ultimately attributed to; Aristotle checks its Lean model with its own hosted toolchain (see caveats) |
| run result `task_status` + property `status` | kernel-check evidence `checker_exit_code` by derivation only: `0` iff task `COMPLETE` and property `PROVED`; `1` iff task `COMPLETE` and property `REFUTED`; anything else mints **no evidence** (`NoVerdictError`) |
| run result, verbatim | bound into the evidence as its checker log: `log_sha256` is the sha256 of the result's canonical JSON |

## Verdict law (never a supplied flag)

Inherited from aristotle-agent's `aristotle_api/verdicts.py` and enforced
in `evidence_from_result`:

- Only `PROVED` on a `COMPLETE` task is a pass. `REFUTED` on a `COMPLETE`
  task is a rejection, and the counterexample row is preserved verbatim
  in the intake result.
- A task that ended `OUT_OF_BUDGET` or `COMPLETE_WITH_ERRORS` has **no
  verdict at all**, whatever any property row says. `UNRESOLVED`,
  `IN_PROGRESS`, a missing property, a running/failed/canceled task, or
  a bare `{"status": "PROVED"}` flag with no backend task status all
  raise `NoVerdictError` and mint nothing.
- The adapter never answers Aristotle's clarifying questions, never
  buys credits, and never continues a run. Those remain operator acts
  inside aristotle-agent, under its own rails.

## Backends

- `StubAristotleBackend` — deterministic, offline, mirrors
  aristotle-agent's mock mode. Maps a property name to a canned
  (task_status, property_status) outcome; the default outcome is
  `COMPLETE`/`UNRESOLVED` (no verdict). This is the only backend the
  tests use. It never contacts Harmonic and spends no credits.
- `CliAristotleBackend` — invokes aristotle-agent's `clawd-aristotle`
  CLI: `verify <bundle>` to submit (its report line
  `task: <status>  project: <id>` and the property table are parsed) and
  `props <project>` for property reads. Submission is hard-gated: it
  raises unless `CRUST_ARISTOTLE_LIVE=1` is set, which an operator
  sets only under aristotle-agent's per-project disclosure approval.
  Note that `props` alone carries no task status, so a result read that
  way can never mint evidence — by design.

`run_intake(request, source_text, backend, bundle_dir)` runs the whole
pass: stage bundle → submit → read result → convert, returning
`(manifest, intake_result)`.

## Trust boundary — what a verdict does and does not establish

Every intake result carries these caveats verbatim:

- **Host-only.** The verdict is recorded exactly as
  "Aristotle verdict · host-only · not independently replayable":
  Aristotle compiles the submitted source into a Lean model under
  Harmonic's toolchain and checks that model on Harmonic's
  infrastructure. The record alone cannot be replayed locally; the
  independent local check is the pinned Lean invocation in
  `docs/receipt-conformance.md`.
- **No Solana/SBF target.** Aristotle says nothing about deployed
  bytecode, sBPF equivalence, or on-chain execution.
- **Model only.** Correspondence between the Crust Python interpreter
  and the Lean model is not proved; a verdict is about the Lean model.
- **No axiom audit from the backend.** The evidence `axioms` list is
  empty for Aristotle results; the axiom list comes from the local
  pinned Lean run (`#print axioms`), not from the backend.

## What does not fit the additive boundary

- **aristotle-agent's FastAPI confirm flow is not reimplemented.**
  Its `POST /api/runs/submit/prepare` → `POST /api/runs/submit` pair
  gates a billed submission behind a one-time token bound to the exact
  payload hash, behind Dynamic-JWT user auth. Reproducing that flow
  inside Crust would duplicate a security boundary in a second repo;
  instead, live submission goes through aristotle-agent's own operator
  surface (the `clawd-aristotle` CLI, gated as above), where its rails
  — per-project disclosure approval, credit caps, human-answered
  questions — remain the single enforcement point.
- **No Ergo supervisor / cap-watcher wiring.** aristotle-agent's Ergo
  CreditGate/ProjectGate and its balance cap watcher operate on live
  runs from inside that repo's deployment. The Crust lane is offline
  and run-free; integrating the supervisor would require deploying
  aristotle-agent services, which is outside this lane's boundaries.
- **No automatic submission of Crust theorems.** The adapter stages
  bundles and converts results; whether any Crust project is ever
  submitted to Harmonic is a separate per-project decision under
  aristotle-agent's disclosure gate (and, at the time of writing, a
  zero available-credit balance).

## Tests

    python3 -m unittest discover -s conformance/tests -p "check_*.py" -v

`conformance/tests/check_aristotle.py` covers bundle shape and content
hash (recomputed independently), the SPEC property-name rule, the secret
scan, the full verdict-law matrix (including `OUT_OF_BUDGET` + `PROVED`
minting nothing), verbatim-result binding into `log_sha256`, the stub
backend end to end, and the CLI backend's gate (nothing is invoked while
the gate is off) and report parsing (with a fake runner; no live calls).
