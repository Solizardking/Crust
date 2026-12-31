# Crust Solana Software Factory (M0 + M1 Research Prototype)

> **Product identity:** Crust, the Solana Software Factory — an offline, evidence-first proof-to-artifact pipeline. "Software factory" is our product identity only, not an endorsement or partnership claim with the Solana Foundation.

## What M0 + M1 Implement

This module connects existing Crust toolchain components into a deterministic, offline proof-to-artifact pipeline (`crust/factory-job/v1` -> `crust/factory-passport/v1`):

1. **Deterministic policy controller & CAS journal (`controller.py`)**
   - Enforces the exact state machine (`IDEA -> SPECIFIED -> PLAN_REVIEWED -> BUILD_QUEUED -> BUILT -> CHECKED -> REFERENCE_REPLAYED -> INDEPENDENT_REVIEWED -> RELEASE_CANDIDATE -> OWNER_RELEASE_REVIEW`, plus terminal/pause states `refused`, `failed`, `unresolved`, `unsupported`, `cancelled`, `blocked`, `superseded`).
   - Backed by a SQLite WAL `BEGIN IMMEDIATE` CAS journal with worker leases, expired-lease crash recovery, duplicate `job_id` conflict refusal, hash-chained transition events, and hash-bound human approvals.
   - Reuses the status vocabulary and fail-closed anti-elevation design from `lean-solana-client` (`crust/lean-client-evidence/v1`: `observed`, `trusted_rpc`, `locally_replayed`, `independently_matched`, `kernel_checked`, `authenticated`, `unsupported`, `blocked`, `not_run`).

2. **Isolated local worker (`runner.py`)**
   - Copies only manifest-pinned inputs into a read-only (`0444`/`0555`) temp staging sandbox.
   - Strips ambient secrets/tokens from the subprocess environment, disables network (`CRUST_NETWORK=off`), enforces an executable allowlist (`python3`, `lean`, no `shell=True`), enforces wall-clock timeouts, bounds logs, and redacts secret patterns.
   - Executes real local entry points on `examples/programs/agent_budget.crust`:
     - `crust program` -> compiled sBPF ELF (`agent_budget.so`, 1,744 B), Anchor IDL (`agent_budget.idl.json`), Z3 bytecode & rule proof (`agent_budget.proof.json`, 10/10 obligations).
     - `crust client-gen` -> Rust, `no_std` CPI, and TypeScript clients plus `abi.json`.
     - Lean 4 kernel + `#print axioms` audit on `examples/evidence-set/AgentBudget.lean` (2/2 theorems, standard axioms only, strictly separated from executable equivalence).
     - `crust_sdk.LocalVm` (LiteSVM offline) replay of 9 deterministic accepted and refused fixture transactions.
   - Emits `receipt.json` (`crust/factory-passport/v1`) with deterministic `content_sha256` independent of timestamps/host environment, plus `RESULT.md` and `SHA256SUMS`.

3. **Independent verifier (`verify.py`)**
   - Separates `--bytes-only` (offline schema/digest/chain check; explicitly refuses promotion) from full independent verification.
   - Full mode refuses self-declared independence (`verifier_runner_id == runner_id`) and physically re-runs `crust program --receipt`, Lean 4 kernel + axiom audit, and LiteSVM replay before promoting a bundle to `RELEASE_CANDIDATE`.

4. **Adapter CLI (`cli.py`)**
   - Implements `new`, `plan`, `run --local-only`, `verify`, and `status` without modifying the global `crust` entrypoint yet.

## Quick Start (Offline Local Run)

```sh
python3 research/software-factory/cli.py new --template agent-budget --out /tmp/factory-demo
python3 research/software-factory/cli.py plan /tmp/factory-demo/factory.json
python3 research/software-factory/cli.py run /tmp/factory-demo/factory.json --local-only --out /tmp/factory-run
python3 research/software-factory/cli.py verify /tmp/factory-run/receipt.json --promote --verifier-id verifier-2
python3 research/software-factory/cli.py status /tmp/factory-run
```

Run the full M0 + M1 test suite:

```sh
PYTHONPATH=sdk/python:. pytest -v research/software-factory/tests/test_factory.py
```

## Reused Stack Components

- `examples/programs/agent_budget.crust` (reference `.crust` program)
- `examples/evidence-set/AgentBudget.lean` and `verify/evidence_set.py` (separate Lean 4 model + Z3 evidence pattern)
- `crust program`, `crust program --receipt`, `crust client-gen` (real compiler, Z3 prover, receipt re-checker, and client generator)
- `sdk/python/crust_sdk/vm.py` (`LocalVm` / `solders.litesvm.LiteSVM` offline replay)
- `research/agent-kit/journal.py` & `manifest_validator.py` (SQLite WAL CAS journal & canonical digest pattern)
- `lean-solana-client/research/crust-integration/bridge/evidence_schema.py` (`crust/lean-client-evidence/v1` status vocabulary & fail-closed anti-elevation)

## Explicit Proof Scope and Limits

- **Model proofs vs. program equivalence:** `AgentBudget.lean` proves properties of a hand-written Lean 4 model only (`implies_program_equivalence: false`). It does not prove equivalence to `agent_budget.so`.
- **Executable Z3 proof:** checks compiled sBPF instructions against the `.crust` source semantics and written rules; it is an automated check, not a human security audit.
- **LiteSVM replay:** runs offline with `sigverify(False)`; it does not prove consensus, whole-bank parity, or live Devnet/Mainnet state.
- **Cross-architecture replay:** reproduced locally on Linux `x86_64`; ARM64/Mac cross-architecture comparison is pending an owner Mac run.
- **CI status:** GitHub Actions is currently billing-locked; all tests and reference builds were executed locally.
- **No live writes:** `policy.network` is locked to `"off"`, `allow_sign` and `allow_broadcast` are locked to `false`. Signing and deployment remain human-only actions.
