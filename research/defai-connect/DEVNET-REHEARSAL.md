# CONNECT C4 — Staged Devnet Rehearsal Plan & Mainnet Readiness Checklist (Document Only)

> **Status:** Planning document only. No Devnet wallet, credentials, signing, broadcasting, or deployment is performed by this PR.

## Part 1: Local Evidence Gates Required Before Any Devnet Write

- [ ] Exact pinned **Agave 4.5.2** local validator capture and replay on both Linux x86_64 and owner Mac ARM64.
- [ ] Explicit cluster genesis validation (never assume a localhost URL implies a local cluster).
- [ ] Initial and final account byte snapshots with checked balance deltas, fees, and compute units.
- [ ] Independently reviewed program IDs, upgrade authorities, and fee schedules.
- [ ] Deterministic receipt bundle with verified `SHA256SUMS`, Lean 4.36.0 axiom audit, and CI green.
- [ ] Genuine human DCO sign-off on all stacked PRs (#1370, #1371, and this PR).
- [ ] Zero untrusted key material or secret leakage in logs or fixtures.

## Part 2: Staged Devnet Rehearsal Plan (Requires Separate Owner Approval)

1. **Owner Approval & Fresh Wallet:** Owner explicitly approves the rehearsal window and creates/controls a fresh Devnet-only test wallet (agent never sees private keys or seed phrases).
2. **Bounded Test Funding:** Explicit maximum Devnet SOL test funding and maximum transaction fee cap documented before running.
3. **Immutable Preview & Digest:** Generate `crust/defai-connect/v1` unsigned preview against pinned Devnet genesis hash and checkpoint slot; record exact `preview_digest` and `policy_digest`.
4. **Offline Simulation & Signed-Message Equality:** Simulate transaction on Devnet; verify exact byte-for-byte equality between the reviewed message digest and the message presented to the owner's wallet before signing; enforce short expiry.
5. **Owner-Only Signing & Broadcast:** Owner alone signs and broadcasts the single approved transaction (no automatic repeat, no broad delegate permission).
6. **Post-Execution Recheck & Outcome Receipt:** Independently re-read account balances/state at a finalized slot, verify expected deltas, and write an immutable outcome receipt.
7. **Failure & Rollback Drill:** Rehearse an intentionally refused/expired preview and verify zero balance change and clean journal rollback.

## Part 3: Mainnet Readiness Checklist (Hard Stop — Separate Owner Go/No-Go)

- [ ] Independent third-party security audit of smart contracts, adapters, and verifiers.
- [ ] Independent cryptographic audit before upgrading `crust-privacy` from non-ZK reference model to any ZK proof system.
- [ ] Complete asset/liability reconciliation and closure of #777 global position-sum & pool-authenticity gap.
- [ ] Authenticated finality and source provenance (resolving `crustDAS` index-commitment vs consensus-root boundary).
- [ ] Commercial production oracle licensing (e.g., Pyth Pro / Chainlink Data Streams) with written display/redistribution confirmation.
- [ ] Tested upgrade authority (multisig), custody, key recovery, incident response, and rollback procedures.
- [ ] Reviewed policy limits and measured live transaction/RPC/oracle operating costs.
- [ ] Qualified legal, compliance, and privacy-claim regulatory review.
- [ ] Explicit owner go/no-go decision using strictly user-controlled keys.
