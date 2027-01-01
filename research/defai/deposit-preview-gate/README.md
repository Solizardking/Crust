# Devnet deposit-preview readiness gate

This is an offline planning contract, not a fund movement or transaction builder. The Crust-native staking and elastic-unit prototypes are not yet deployed custody programs. The gate always returns blocked_pending_verified_deployment: amount in exact integer lamports, test SOL only, program ID, fee and unsigned transaction absent.

## Required next milestones
- Independent review of #817, #865, #925 and #944; distinguish the existing synthetic models from actual staking custody.
- Specify a reviewed test-only lifecycle and exact compiled artifact; independent local replay, authority and custody review, documented limitations.
- Human-controlled Devnet deployment with a verified test program ID and binary receipt. Separate approval and human signature required for any deposit or withdrawal.
- Only after those gates, design a human-reviewed deposit preview against the verified test program; no autonomous execution and no mainnet default.
- Keep third-party public read-only discovery distinct from Crust's program and safety claims.

## Public data availability check, 2026-12-28 15:35 UTC
- Raydium API v3 public pool list (one result, farm filter): HTTP 200, JSON, success true, data envelope includes count/data/hasNextPage. The legacy list route is deprecated; use documented current API v3 for future integration. Source: https://docs.raydium.io/sdk-api/rest-api
- Orca API v2 public pool list (size=1): HTTP 200, JSON, data list/meta envelope. Source: https://docs.orca.so/api-reference/overview
- reBase public home/docs: HTTP 200 HTML, but no verified public JSON farm endpoint identified. Documentation/surface availability only. Source: https://rebase.ag/docs
These are single public read-only checks of endpoint availability, not an independent verification of yields, assets, security, or any on-chain state.

Run offline: python -m unittest -v test_preview.py
