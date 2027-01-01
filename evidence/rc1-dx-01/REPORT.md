# RC1-DX-01 — Local Studio/MCP onboarding reliability

**Issue:** [Solizardking/Crust#1054](https://github.com/Solizardking/Crust/issues/1054)
**Working branch:** `submission/rc1-dx-01-20261229`
**Submission target:** `2027-01-06`
**Source pin at start of work:** `51cc5d198bd567d684ab4f23488f94421ef79a0d`
**Activation ledger merge:** PR #1080, merged `2026-12-28T23:58:53Z`; assignment activation is separately recorded in the canonical ledger

## Scope and boundaries

This work addresses one developer-experience discrepancy in local Studio/MCP discovery. It uses only repository source and synthetic local examples. No production credentials, wallets, RPC calls, signing, deployment, transfers, or public-site probing were used. The change is isolated from the earlier DEFAI-05 delivery.

## Employer-requirement checklist

1. **Reproduce the documented local first-program workflow:** reproduced `solana-program` generation, Studio starter discovery, MCP discovery, and the local CLI proof.
2. **Compare Studio/MCP offline discovery and examples with the documentation:** compared the six Studio starter IDs, 15 native compiler targets, the MCP tool schema, and the first-program guide.
3. **Identify one actionable developer-experience discrepancy:** the documented `agent_budget` Studio starter was not retrievable through MCP `crust_example`, which accepted only native target names.
4. **Propose and implement one narrow corrective patch:** added a mutually exclusive `program` selector sourced from the Studio registry, retained the existing `target` path, and added fail-closed regression tests.
5. **Use synthetic/local fixtures and a normal clean environment:** used a clean worktree at the exact source pin and local synthetic examples only; no live credentials or external operations.
6. **Document before/after workflow, exact source pin, commands/results, CLI evidence, and unsupported cases:** recorded in this report and `COMMANDS_AND_RESULTS.md`.
7. **Provide DCO and AI-use disclosure:** AI-use disclosure is included, and this delivery commit carries the contributor's DCO sign-off using the name and verified email on the authenticated GitHub profile.
8. **Submit a signed-off PR and await independent review:** this signed-off commit is the proposed PR head; independent maintainer review remains pending.

The change does not claim that MCP performs the program proof. `crust_check` parses and type-checks only; the local CLI `crust program` command performs the Z3 compiled-byte rule checks used in the five-minute guide.

## Reproduction and finding

The five-minute guide and Studio expose `agent_budget` as the first-program starter. The local CLI template `solana-program` generates the same source. The Studio starter registry contains six IDs:

- `agent_budget`
- `escrow`
- `token_escrow`
- `key_vault`
- `piggy_bank`
- `launch_curve`

Before the change, MCP `crust_example` accepted only a `target` argument. Calling it with `target=agent_budget` returned `Unknown target. Call crust_targets for the list.` The `crust_targets` list contained 15 native compiler targets, not the six Studio starter-program IDs. By contrast, `crust_example` with `target=sbpf-counter` succeeded.

This is a namespace mismatch, not a compiler failure: `agent_budget` is a Studio `program <name>;` starter, while `sbpf-counter` is a native sBPF compile target. The MCP example tool did not provide a route to retrieve the documented Studio starter.

The Studio and CLI `agent_budget` source matched byte-for-byte before the change. Its SHA-256 was:

`95cb811fede30e666991106371ec326a73ed7b708212f90e72afa275528fe82a`

## Corrective change

`crust_example` now accepts exactly one of:

- `target`: a native target name from `crust_targets` (existing behavior retained); or
- `program`: a Studio starter-program ID from the published enum in the MCP schema.

For a Studio starter, the tool returns the program ID, title, summary, repository-relative source path, and exact source text. The program IDs are taken from the existing Studio starter registry, not duplicated in a second hand-maintained list. Empty, ambiguous, and unknown requests fail closed.

Documentation and MCP onboarding instructions now distinguish program starters from native compiler targets and state that `crust_check` does not prove program rules. The site skill copy and plugin README were updated to match.

## Before/after workflow

**Before**

1. Studio/CLI offered `agent_budget`.
2. MCP `crust_targets` listed native compile targets only.
3. MCP `crust_example(target="agent_budget")` failed as an unknown target.
4. A user following the first-program guide could not retrieve that starter through MCP.

**After**

1. Call MCP `crust_example(program="agent_budget")` to retrieve the exact Studio starter.
2. Call `crust_check` to parse and type-check it; the response explicitly says no proof was run.
3. Save the source and run `crust program agent_budget.crust --out-dir build` locally to compile and prove the rules.
4. For native target examples, keep using `crust_targets` followed by `crust_example(target="sbpf-counter")` and `crust_compile`.

## Verification

Environment: Windows PowerShell, Python `3.12.10`, Z3 `5.5.0`.

- All six Studio starter IDs were retrieved through the MCP dispatcher and matched their Studio registry source exactly.
- Existing native target example retrieval for `sbpf-counter` remained functional.
- The MCP-retrieved `agent_budget` source passed `crust_check` as `kind=program`; the response explicitly stated `No proof was run.`
- The same MCP-retrieved source passed the local CLI proof: **9 of 9 rules**, **1744 bytes**, exit code `0`.
- Positive artifact SHA-256: `agent_budget.so` = `2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a`
- Proof receipt SHA-256: `agent_budget.proof.json` = `0157ebdcda9ba6f282bc6fc046fba087659a19299a4794a8bdd9447808c473b8`.
- Removing `require amount <= budget.limit - budget.spent;` produced the counterexample `amount = 1`, `limit = 0`, `spent: 0 -> 1`; result **8 of 9 rules**, `NOT PROVED`, exit code `1`; no ELF was written.
- Scoped regression suite: **98 tests passed**.
- Conformance suite: **34 tests passed**.
- Python compile check for changed Python modules and tests: passed.
- `git diff --check`: passed.

### Commands

```powershell
python -m unittest -v `
  tests.test_mcp_discovery_m2 `
  tests.test_crust_trade.ToolchainTests `
  tests.test_crust_trade.SiteFileTests.test_copies_are_current `
  tests.test_crust_trade.SiteFileTests.test_skill_lists_every_toolchain_tool `
  tests.test_studio.StudioServiceTests `
  tests.test_studio_hub `
  tests.test_beginner `
  tests.test_mcp_plugin_sync `
  tests.test_mcp_bounty_vnext.CompatibilityTests `
  tests.test_docs_parity_gate

python -m unittest discover -s conformance/tests -p 'check_*.py' -v

python -m py_compile studio/toolchain.py studio/hub.py `
  tests/test_crust_trade.py tests/test_studio_hub.py
```

## Wider-suite limitations

A repository-wide `python -m unittest -v` run was attempted but was not a clean, completed gate in this Windows environment. Some unrelated tests require `/bin/bash` through WSL, which was unavailable (`execvpe(/bin/bash) failed`); optional Lean/GCC/PQ-provider tests were skipped when prerequisites were absent; and the broad run encountered existing environment and repository-level failures before it was stopped during a long-running proof test.

The unrelated `/CRUST.md` static-link failure was reproduced on a separate clean worktree at the same base commit `51cc5d198bd567d684ab4f23488f94421ef79a0d`, so it predates this patch. It is not included in this task's change.

## Unsupported cases and limitations

- `crust_check` is not a proof and does not run Z3.
- `crust_compile` compiles native target-shaped examples; it is not the `program <name>;` proof command.
- MCP source retrieval does not automatically write a local file or run the CLI. The user must save the returned source and run the local CLI for proof.
- No general-purpose Solana compiler, production audit, live-network behavior, deployment, or security guarantee is claimed.

## Submission state

The implementation, tests, and evidence are included in this signed-off delivery commit. The PR will point to this commit on the contributor's fork; independent review and acceptance remain pending. AI assistance is disclosed in `AI_DISCLOSURE.md`.
