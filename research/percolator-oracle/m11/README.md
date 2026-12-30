# M11: offline Pyth Pro candidate gate

Builds on pinned M8 discovery and M9/M10 Pyth qualification research. The previous work does **not** establish a live source or Percolator compatibility. This is an original, pure Python, read-only reference gate, not an actual oracle. The corpus is fictional, uses **invented numeric feed ID 42**, and carries no real prices.

## Reproduce

```sh
cd research/percolator-oracle/m11
python3 -B -m unittest -v test_qualify.py
```

Locally tested before GitHub publication: 3 unittest methods passed, including 16 independently mutated refusal cases. No live API requests, credentials, signing, RPC, submission, deployment, or financial activity.

`evaluate(payload, binding, entitlement, now_us)` accepts only caller-supplied Pyth-shaped parsed data. It checks the **actual** `feedUpdateTimestamp` rather than trusting envelope time, a pinned numeric price-feed ID, a reported entitlement list, freshness, future skew, minimum publisher count, relative confidence, instrument session, bounded exponent and deterministic integer normalization to an illustrative 1e6 display unit. Every receipt includes a stable SHA-256 of the input. Unknown, malformed and unreviewed inputs fail closed.

**Non-negotiable:** `locally_consistent=true` is only a structural preview. The receipt always sets `signature_verified=false`, `percolator_abi_verified=false`, `eligible_for_financial_execution=false`, and `suitable_for_onchain_publication=false`. The `feed_id_independently_reviewed` flag represents an offline fixture policy assertion, NOT verified issuer identity or proof. Do not treat the illustrative rounding rule as the Percolator price convention; it must be independently reconciled against the actual versioned ABI.

## Road to an actual oracle

1. Confirm the exact Percolator core/wrapper version and its authenticated-oracle interface. The engine library by itself does not define an oracle adapter. Specify account owner checks, feed ID, signed source payload, replay protection and authority model.
2. Map one **licensed** Pyth instrument to an independently reviewed numeric feed ID. Keep underlying equity distinct from issuer token and derivative; the 22-owner-reported entitlements in M10 do not automatically cover M8 equities.
3. Use a dedicated server-side-only provider client. For Solana, fetch the `solana` signed payload and verify it with the supported on-chain contract/program; inspecting JSON or a payload digest cannot validate it.
4. Establish exact e6 units, stale/closed-session policy, confidence envelope, price inversion/ratio behavior, bounded movement and fail-closed market handling. Determine how verified Pyth data actually reaches Percolator.
5. Run exact-ELF differential fixtures and independent negative controls against the targeted Percolator ABI on a local validator before any separate release authorization.

Sources: https://docs.pyth.network/pro/payload-reference ; https://docs.pyth.network/api-reference/on-chain-updates/latest-price ; https://github.com/aeyakovenko/percolator

No official endorsement, production oracle, price authentication or payout claim.
