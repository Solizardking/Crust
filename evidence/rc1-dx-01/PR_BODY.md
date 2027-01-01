## Summary

- Extend the read-only MCP `crust_example` tool to retrieve either a native target example (`target`) or a Studio starter program (`program`), with the six valid starter IDs advertised in the MCP schema.
- Preserve the existing native-target behavior and reject missing, ambiguous, or unknown selections.
- Document the local MCP endpoint and clearly separate source checking from the local Z3 proof workflow.

## Finding

Studio and `crust new solana-program` expose `agent_budget` as the first-program starter, but MCP `crust_example` previously accepted only native target names. A request for `agent_budget` failed as an unknown target, while `crust_targets` listed only the 15 native compiler targets. The MCP onboarding path therefore could not retrieve the starter used by the five-minute guide.

## Verification

- 98 scoped regression tests passed.
- 34 conformance tests passed.
- All six Studio starter sources were retrieved through MCP and matched the Studio registry byte-for-byte.
- Existing `sbpf-counter` target example retrieval remained functional.
- MCP `crust_check` returned `ok=true`, `kind=program`, and explicitly stated that no proof was run.
- The MCP-retrieved `agent_budget` source passed local CLI proof: 9/9 rules, 1744 bytes.
- Removing the budget guard produced a counterexample, 8/9 rules, `NOT PROVED`, exit code 1, and no ELF output.
- Python compile check and `git diff --check` passed.

## Scope

Synthetic/local fixtures only. No production credentials, wallet operations, RPC calls, signing, deployment, funds movement, or public-site probing. This change does not claim general-purpose Solana compilation or production security assurance.

## AI-use disclosure

AI assistance is disclosed in [`evidence/rc1-dx-01/AI_DISCLOSURE.md`](evidence/rc1-dx-01/AI_DISCLOSURE.md). Detailed reproduction and test evidence is in [`evidence/rc1-dx-01/REPORT.md`](evidence/rc1-dx-01/REPORT.md) and [`evidence/rc1-dx-01/COMMANDS_AND_RESULTS.md`](evidence/rc1-dx-01/COMMANDS_AND_RESULTS.md).

This delivery commit includes the DCO sign-off using the contributor name and verified email on the authenticated GitHub profile.