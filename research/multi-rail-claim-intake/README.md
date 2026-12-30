# Multi-rail claim intake — proposal (offline validation only)

**Status: proposal. Not deployed. Not connected to the claim portal, the ledger, or any payout path.**

This directory adds a standalone, standard-library Python validator and tests for a proposed
claim intake that records, **per award (`slot_id`)**, an explicit **chain + asset + address type**.
It does not change `bounty-site/`, `bounties/ledger.json`, `BOUNTIES.md`, payout scripts or any
existing claim record. Draft #1169 (offline Base USDC preview) is separate and also not deployed.

## Proposed rails (`rails.json`)

| rail_id | chain / chain_id | asset | token (mint / contract) | address type | enabled in proposal |
| --- | --- | --- | --- | --- | --- |
| `solana-mainnet:SOL` | solana-mainnet / `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` | SOL | native | `solana-base58-32` | yes (existing published terms) |
| `solana-mainnet:USDC` | solana-mainnet / `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` | USDC | `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v` | `solana-base58-32` | yes (existing published terms) |
| `base-mainnet:USDC` | base-mainnet / `eip155:8453` | USDC | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` | `evm-eip55` | **no** — contributor request (#1128), owner decision required |

The token identifiers are recorded for exact matching and must be re-confirmed by the owner against
the issuer's official list before any rail is enabled. No other chain, token or rail is accepted.

## What a claim request must state

`slot_id`, `github_id` (numeric), `rail_id`, `chain`, `chain_id`, `asset`, `token_id` (null for native SOL),
`address`, `address_type`, `idempotency_key`, and `ledger_sha256` (the ledger snapshot the award was read from).

## Validation rules implemented offline

1. **Award binding.** `slot_id` must exist and be `accepted`; paid slots are refused. The request's
   `ledger_sha256` must equal the ledger file hash, so a claim cannot be replayed against a stale ledger.
2. **Identity / access control.** Only the awarded account may submit: the actor's numeric GitHub ID and the
   request's `github_id` must both equal the slot's `contributor_id`. A portal list of contributors is not an
   award authorization list; authorization is per `slot_id`.
3. **Explicit rail.** `rail_id` must be allowlisted and enabled, and `chain`, `chain_id`, `asset`, `token_id`
   and `address_type` must all match that rail exactly (EVM token comparison is case-insensitive hex).
4. **Local address validation.** Solana: base58, exactly 32 bytes, not the default public key; off-curve
   addresses are accepted but flagged for owner review. EVM: `0x` + 40 hex, not the zero address, EIP-55
   checksum verified when mixed case; an all-lower/all-upper address is flagged for owner review.
5. **Duplicate / idempotency.** The same idempotency key with the same claim returns `duplicate_ignored`;
   the same key with a different claim is refused. The claim digest excludes the idempotency key, so a
   replay of the same claim under a new key is also `duplicate_ignored`.
6. **Change approval.** A different claim for a slot that already has one becomes
   `change_pending_owner_approval` and never overwrites the existing claim. Only the owner role can apply
   it, and only against the exact pending digest. An owner-approved (locked) claim refuses changes until
   the owner reopens it.
7. **Original star/fork terms.** The result reports `star_fork_required_by_original_terms` from the slot's
   `claim_require_star_and_fork`; where the ledger records `false`, the requirement is not imposed.
8. **No automatic payout.** Every outcome carries `paid: false` where relevant; approval is
   `claim_approved_not_paid`. Nothing here signs, sends, bridges, funds or marks a slot paid.

## Amount / rate snapshot policy (proposal)

- Each award stays **0.25 SOL equivalent** under its original terms. The intake records the chosen rail; it
  does not change the amount.
- For a USDC payout, the SOL→USDC rate, its source and the snapshot time would be recorded by the owner at
  approval time in the private payout record, per award, and shown to the contributor before approval.
  No rate is computed or fetched here.
- A rail change after approval requires the owner to reopen the claim.

## Payout execution stays separate

Any payout remains an owner-controlled, manually executed step (existing Squads / authorized payout plan),
prepared as an unsigned plan and executed by the owner. This proposal grants no token, chain or spending
permission. x402 / agentic payment exploration is a separate test-only lane and is out of scope here.

## Run

```
python3 research/multi-rail-claim-intake/test_validate_claim.py
python3 research/multi-rail-claim-intake/validate_claim.py --ledger bounties/ledger.json \
    --rails research/multi-rail-claim-intake/rails.json \
    --requests research/multi-rail-claim-intake/examples/requests.json
```

All addresses in tests and examples are synthetic public program/mint or EIP-55 specification addresses,
not contributor payout addresses.

## Not covered

No deployment, UI, storage, encryption, authentication integration, rate source, sanctions/compliance
screening, or independent security review. Enabling Base USDC or any new rail needs an explicit owner
decision and a separate reviewed change.
