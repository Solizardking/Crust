# I4 — Live Shadow Ingestion Architecture (Design Only)

**Status:** Design specification only. No production RPC changes, paid quota spend, credentials, or live ingestion are enabled without explicit owner approval.

## 1. Authorized Read-Only Sources (No Hosted Helius Required)
- Primary: Owner-authorized Crust Observer / local Agave validator read-only RPC or Geyser stream.
- Pin exact RPC endpoint allowlist and genesis hash at startup; refuse redirects, untrusted hosts, or genesis mismatches.
- Never embed credentials in URLs, logs, or receipts.

## 2. Bounded Ingestion, Backfill & Resource Controls
- Single-writer SQLite WAL (local/pilot) with bounded batch size (e.g., max 64 slots/commit), strict per-request timeout (5s), max response size cap, exponential backoff with jitter, and token-bucket rate limiter.
- PostgreSQL migration only if multi-reader hosted deployment is explicitly approved and budgeted in P3.

## 3. Slot Gaps, Checkpoints & Source Disagreement
- Distinguish empty/skipped slots from unreachable/missing parent slots.
- Durable monotonic checkpoints persist `(max_slot, block_count, tx_count, dataset_root)` after atomic commit; crash recovery resumes from `max_slot + 1` with idempotent re-check.
- When two read-only sources disagree on a blockhash for the same `(genesis, slot)`, halt advancement, record a `source_disagreement` alert, and refuse to overwrite committed state.

## 4. Separation of Evidence Layers
- **Finality observation**: RPC `finalized` / `confirmed` commitment reported by upstream node (never treated as cryptographic consensus proof).
- **Independent replay**: Separate local Agave/Crust Bank execution check comparing modeled account/bank outputs.
- **Rollout path**: Bounded Devnet pilot first -> independent review -> owner-approved read-only mainnet shadow ingestion. No mainnet voting, transaction submission, or custody.
