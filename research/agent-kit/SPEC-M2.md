# M2 trustworthy local runtime, durable journal, and stdio MCP

**Status:** Local qualification milestone (M2). Offline and read-only by default. Not deployed, no hosted auth changes, no wallet/signing in LLM environment, mainnet no-go.

## Architecture (CLAWD lifecycle)

1. **SENSE:** Read-only snapshot of durable SQLite WAL journal, trusted host slot/clock, manifest SHA-256, and constitution source/ELF SHA-256.
2. **THINK:** Untrusted proposal intake; rejects unknown fields, oversized payloads (> 8 KiB), dynamic code/URLs, and caller-supplied identity or clock.
3. **PROVE:** Verifies manifest self-digest, compiled ELF digest match, and manifest-bound intent digest (`crust.agent-kit.bound-intent/v2`).
4. **AUTHORIZE:** Transactional SQLite `BEGIN IMMEDIATE` compare-and-swap (CAS) reserving budget and advancing nonce atomically; consequential tools fail closed without an unconsumed, non-expired owner approval bound to exact `(bound_intent_sha256, amount, max_fee, accounts, expires_slot)`.
5. **EXECUTE:** Compiled `LocalVm` constitution gate + pinned offline fixture handler; execution faults trigger `reconcile_release` so budget is never leaked.
6. **ATTEST:** Reconciles reservation (`reconcile_commit`), runs independent journal integrity readback, and appends canonical versioned receipt (`crust.agent-kit.receipt/v2`). Hash chains provide tamper-evidence only (`hash_chain_is_signature: false`), not cryptographic signatures.
7. **LEARN:** Records read-only latency/status telemetry; strictly zero self-modification of scopes, manifest, constitution, or wallet permissions.

## Explicit further gates before hosted MCP, Devnet, or production

- **Hosted MCP & Auth (`docs/mcp-portal-design.md`, `studio/mcp_oauth.py`):** Existing `crust.trade/mcp` and Clerk OAuth config are untouched. Any hosted deployment requires explicit owner approval of Clerk application/scopes, least-privilege tokens, rate limits, and independent review.
- **Signing & Keys:** Zero signing capability or secrets in the LLM environment. Secrets stay in an owner-controlled vault outside prompts, logs, receipts, and git.
- **Devnet / Mainnet:** `crust agent prepare --devnet` outputs unsigned artifacts only. Devnet deployment requires explicit owner approval and human signing; mainnet remains no-go pending independent audit.
