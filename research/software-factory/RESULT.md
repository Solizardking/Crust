# RESULT.md — Crust Factory Run: `agent_budget_reference_m0`

- **Schema:** `crust/factory-passport/v1` (vocabulary: `crust/lean-client-evidence/v1`)
- **State:** `RELEASE_CANDIDATE`
- **Release candidate:** `True`
- **Job SHA-256:** `e7b3db712bdc9adcb156fa652d7cfa438ba54959cddbb6b32f6707fa146bea73`
- **Passport content SHA-256:** `5aeeaa5d6f8b7c4835c412245d9f2158c2f073824f2913047599ac50f39cd79c`
- **Event chain head SHA-256:** `97ed03db68348a0375cdc75404c740c03cc1b47cbc451ec591982dc82c7420c6`

## Gate Summary

| Gate | Verdict | Evidence Status |
|---|---|---|
| `bytecode_checked` | `passed` | `kernel_checked` |
| `independent_review` | `passed` | `independently_matched` |
| `model_checked` | `passed` | `kernel_checked` |
| `reference_replayed` | `passed` | `locally_replayed` |
| `source_pinned` | `passed` | `observed` |

## Artifacts

| Artifact | Path | Bytes | SHA-256 |
|---|---|---:|---|
| `client_abi_json` | `artifacts/client/abi.json` | 4486 | `14646da4471aa97d6524186733d3bde491011317c51353b8459107b832ef5686` |
| `client_cpi_src_lib_rs` | `artifacts/client/cpi/src/lib.rs` | 2864 | `98a7134e2529af0a00d8ac35cfe718f2a89e030ce94f6d93b6ae80bfe9b827af` |
| `client_rust_src_lib_rs` | `artifacts/client/rust/src/lib.rs` | 2577 | `2903c0771e35ad5f0849f79d053e589dcb196f9edf6ab37023f4342c14bf0d92` |
| `client_ts_client_ts` | `artifacts/client/ts/client.ts` | 7351 | `28e64f77ce73314594900929b6164dda16b00b19eee4e17bad0eee7f7634fa00` |
| `idl_json` | `artifacts/agent_budget.idl.json` | 2786 | `1aa7dc6a24cee277074340646d67165e3f8df8ebe28e92ca13b62d86020bbe17` |
| `lean_model_source` | `artifacts/AgentBudget.lean` | 1496 | `9d4e46e4a904e99fee7b6b0eedba83d1a6889378f983996fe18c807d9d4fe0db` |
| `model_proof` | `artifacts/model_proof.json` | 713 | `1b8fdfeb1cc833cabc38c22ba9bd9a5cd53cc5c8b7a365f1441ce8c0ba897f52` |
| `program_so` | `artifacts/agent_budget.so` | 1744 | `2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a` |
| `proof_receipt` | `artifacts/agent_budget.proof.json` |  | `8d3b30c662956a6219be59a7fabf62099b4f87a1b42fe9faf8a6ea7f4a52bc6e` |
| `replay_fixtures` | `artifacts/agent_budget_fixtures.json` | 2650 | `7b07bfe64f68efbd2bc1bdeb2818aae4a99a23c496c263e65b4dc14a15bf6adf` |
| `runtime_replay` | `artifacts/runtime_replay.json` | 3713 | `52d301729f0caf723c4304e51a430f55957f0193136ae73d49f76f365c077dee` |
| `source_crust` | `artifacts/agent_budget.crust` | 1162 | `95cb811fede30e666991106371ec326a73ed7b708212f90e72afa275528fe82a` |
| `spec_md` | `SPEC.md` | 2582 | `73bf3169cc3659ca3c438487d4f853863296f253544b3b65a895d5167ad06cc1` |

## Executable Proof (Z3 Compiled-Byte Scope)

- Status: `kernel_checked` | Verdict: `passed`
- Proved obligations: 10/10
- Scope: compiled sBPF bytes against source semantics and written rules; says nothing about Lean model or deployment

## Hand-Written Lean Model Proof (Separate from Executable Bytes)

- Status: `kernel_checked` | Verdict: `passed`
- Implies program equivalence: `False`
- Proved theorems: 2/2

## Reference Runtime Replay (LiteSVM Offline)

- Status: `locally_replayed` | Verdict: `passed`
- Matched fixtures: 9/9
- Replay digest: `9fd3d6aab901d8359e98edf361fbb7666f221fd50f5326fcba69af333fd74bb9`

| Step | Instruction | Signer | Expected OK | Actual OK | CU | State After |
|---|---|---|---:|---:|---:|---|
| `open_budget` | `open` | `owner` | True | True | 217 | `limit=100, spent=0` |
| `spend_60_allowed` | `spend` | `agent` | True | True | 73 | `limit=100, spent=60` |
| `spend_50_over_limit_refused` | `spend` | `agent` | False | False | 68 | `limit=100, spent=60` |
| `spend_zero_refused` | `spend` | `agent` | False | False | 62 | `limit=100, spent=60` |
| `agent_raises_own_limit_refused` | `set_limit` | `agent` | False | False | 66 | `limit=100, spent=60` |
| `owner_lowers_below_spent_refused` | `set_limit` | `owner` | False | False | 78 | `limit=100, spent=60` |
| `spend_40_exact_limit_allowed` | `spend` | `agent` | True | True | 73 | `limit=100, spent=100` |
| `owner_raises_limit_150_allowed` | `set_limit` | `owner` | True | True | 80 | `limit=150, spent=100` |
| `spend_25_after_raise_allowed` | `spend` | `agent` | True | True | 73 | `limit=150, spent=125` |

## Explicit Limits

- Executable Z3 proof checks compiled sBPF instructions against source semantics and written rules only; it is not a human security audit.
- Hand-written Lean 4 model theorems prove properties of the model only and do not imply equivalence to the compiled sBPF binary.
- LiteSVM local replay runs offline with sigverify=False and does not prove consensus, whole-bank parity, or live Devnet/Mainnet state.
- Offline byte verification alone is not proof replay; independent review requires a distinct runner physically re-running all checkers.
- Mainnet and Devnet deployment, transaction signing, and fund transfers remain disabled and require explicit human owner authority.

## Reproducible Verification Commands

```sh
python3 research/software-factory/cli.py verify <bundle_dir>/receipt.json --repo-root .
python3 crust program examples/programs/agent_budget.crust --receipt <bundle_dir>/artifacts/agent_budget.proof.json
python3 -m verify.evidence_set check examples/evidence-set/agent_budget.json
```
