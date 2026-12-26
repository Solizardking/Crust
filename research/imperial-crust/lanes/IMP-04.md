# IMP-04 Read-only MCP catalog interoperability (draft)

**Status:** proposed candidate. **0.25 SOL only if the owner explicitly funds it.** Not funded. No award yet.

## Scope

Mock public responses, status/error handling, and explicit data freshness for schema/evidence lookup. Crust MCP exposure is strictly read-only schema/evidence lookup.

## Acceptance criteria

- Tools never expose account, credential, wallet, routing execution, or order operations.
- Clerk OAuth and Axiom telemetry stay unchanged.
- Unknown schema/lane and forbidden tool names fail closed.
- Freshness states bundled snapshot, not live fetch.
- No private data or secrets.
- Commands, versions, pass/fail/not-run, limitations, AI disclosure, DCO.
