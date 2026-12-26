# IMP-04 Read-only MCP catalog interoperability

**Status:** funded in `bounties/ledger.json`. **0.25 SOL.** Open for activation. Unpaid and not escrowed.

## Scope

Mock public responses, status/error handling, and explicit data freshness for schema/evidence lookup. Crust MCP exposure is strictly read-only schema/evidence lookup.

## Acceptance criteria

- Tools never expose account, credential, wallet, routing execution, or order operations.
- Clerk OAuth and Axiom telemetry stay unchanged.
- Unknown schema/lane and forbidden tool names fail closed.
- Freshness states bundled snapshot, not live fetch.
- No private data or secrets.
- Commands, versions, pass/fail/not-run, limitations, AI disclosure, DCO.

## Slot rules

One active slot per account. Prospective star/fork requirement on `Solizardking/Crust` when this lane is published. Claims only through https://crust.trade/claim. Read-only. No live Imperial API calls.
