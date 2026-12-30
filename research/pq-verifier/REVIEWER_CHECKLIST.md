# Independent Reviewer Checklist — Trusted Registry, Clock & Durable Nonce (Stage D)

**Scope:** Off-chain / local research integration only. No mainnet authorization, no live funds, no production custody.

## 1. Registry Provenance & Account Authenticity
- [ ] Verify that `RegistryRecord::from_account_data` / `validate_record_120` is NEVER treated as proof of account origin.
- [ ] Verify PDA derivation `["pq-key-registry", authority]` against the pinned registry program ID (`4Qsunqiug2kSojoMWPPtnfShe7U3M3KiWmnBWPBrDkig` on mainnet, source `9eeb6f0`).
- [ ] Confirm account `owner == configured_registry_program`, commitment level is `finalized`, and slot/context is recorded across at least two independent RPC endpoints (separating RPC observation from consensus-authenticated data).
- [ ] Audit deployed program upgrade authority / immutability policy before relying on any live account.

## 2. Trusted Context & Clock Isolation
- [ ] Confirm `genesis`, `registry_program`, `verifier_program`, `authority`, `action_digest`, `current_slot`, and `policy_version` come strictly from trusted runtime state — never from caller-supplied signed envelope flags.
- [ ] Verify `record_finalized_slot <= current_slot` and `current_slot <= intent.expires_slot`.
- [ ] Confirm scheme policy cannot silently downgrade (hybrid quorum requires every listed scheme; unknown/unavailable providers return `Unsupported`, never `ok`).

## 3. Durable Authority-Scoped Nonce Invariants
- [ ] Nonce is keyed by `authority` (NOT by commitment hash) so key rotation never resets the counter.
- [ ] Nonce advances by exactly `+1` atomically with the approved transition and NEVER wraps past `U64_MAX` (`NonceExhausted`).
- [ ] Every failure path (`BindingMismatch`, `Expired`, `NonceMismatch`, `NonceExhausted`, `PolicyMismatch`, `UnregisteredKey`, `Unsupported`, `Signature`) leaves the durable nonce unchanged.
- [ ] Process crash / restart recovery preserves the exact committed nonce and rejects replays of previously approved intents.
- [ ] Concurrent submissions for the same authority/nonce are serialized via atomic compare-and-swap (`BEGIN IMMEDIATE` + `WHERE next_nonce = ?`).

## 4. Separation of Attestation & Execution
- [ ] `permits_live_authorization` remains `false` for all verdicts.
- [ ] Stale-record cutover, key revocation, and emergency lockout/exit rules are reviewed as a separate owner-controlled governance design, not inherited from local test harnesses.
- [ ] Hash-chained local receipts are clearly labeled as audit logs, not cryptographic signatures or consensus proofs.
