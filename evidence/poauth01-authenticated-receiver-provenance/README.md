# PO-AUTH-01 — Authenticated SOL/USD receiver provenance (Pyth Core / Pro)

Scope (issue #1200): review official Pyth Core/Pro public documentation and
the exact pinned receiver ABI/source for authenticated SOL/USD updates,
signer/receiver provenance and freshness semantics; clearly distinguish
verified and missing evidence. No provider credentials, live calls or signing
were used. Accessed 2026-12-30. Source pins are in `manifest.json`; the
machine-readable claim record is `provenance.json`.

## Bottom line

- There are **two different authenticated paths**, and they must not be
  conflated. **Pyth Pro** carries a signed price inside each transaction and
  verifies it on the spot; the Pro contract stores nothing. **Pyth Core**
  verifies a signed update once and **stores** it on-chain in a
  `PriceUpdateV2` account that any program can then read until replaced.
- Since **26 August 2026 16:00 UTC**, supported Core contracts run on the Pro
  backend with the same interface and addresses: five independent Pro routers
  aggregate and sign, Hermes serves the signed material, and Core contracts
  accept an update when at least **3 of 5** router signatures verify. Before
  that date the signer network was the Wormhole guardians (**13/19**) over
  Pythnet. Hermes now requires an API key on every request.
- A stored `PriceUpdateV2` account proves only "a verified price for *some*
  feed at *some* time" (official guide's wording). The consumer must still
  check account **owner**, **feed_id**, **verification_level**, **freshness**
  and **confidence**. The offline checker in this package enforces exactly
  that policy against a synthetic fixture — and proves nothing about any real
  signature (see Limits).

## Feed identity: two namespaces

| Namespace | SOL/USD identifier | Status |
|---|---|---|
| Pyth Core / Hermes (32-byte hex) | `0xef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d` | Verified in the official `pyth-network/pyth-crosschain` receiver SDK README example |
| Pyth Pro (numeric) | `5` (BTC/USD = 1, ETH/USD = 2) | Verified in official `docs.pyth.network/llms-price-feeds-pro.txt` |

These are not interchangeable: a Core consumer checks the hex `feed_id`
inside `price_message`; a Pro subscription selects numeric id `5`. On Solana
each Core feed also has price-feed accounts derived from feed id + a 16-bit
shard id; sponsored updates target shard 0.

## Receiver ABI: `PriceUpdateV2` (pinned layout)

Crate pins, honestly stated: the struct layout below is verified against
docs.rs `pyth-solana-receiver-sdk` **1.1.0** (`PriceUpdateV2`) and
`pythnet-sdk` **2.3.1** (`PriceFeedMessage` source). Official Pyth docs state
the `pro-compatible` feature needs crate **1.2.0 or later** (1.2.0 pairs with
Anchor v0.32.1; **2.0.0** pairs with Anchor v1.0). **Which release is latest
on crates.io was not verified in this run** (the crates.io fetch failed), so
no "latest" claim is made and third-party version claims were not relied on.

Anchor/Borsh layout, little-endian. The discriminator is computed in the
checker, not copied: `sha256("account:PriceUpdateV2")[:8] = 22f123639d7ef4cd`.

| Offset | Field | Type | Provenance / meaning |
|---|---|---|---|
| 0..8 | discriminator | `[u8;8]` | Anchor account tag; identifies the account type, authenticates nothing by itself |
| 8..40 | `write_authority` | `Pubkey` | Who wrote / can close or overwrite the ephemeral account (SDK README: price update accounts can be closed by whoever wrote them). **Not** the price signer |
| 40 | `verification_level` variant | enum `0=Partial, 1=Full` | How thoroughly the update's signatures were verified before storage |
| 41 | `num_signatures` | `u8`, Partial only | Guardian-signature count in legacy wording (docs.rs 1.1.0); see stale-semantics warning below |
| 41 (Full) / 42 (Partial) | `price_message.feed_id` | `[u8;32]` | Core hex feed id; consumer must match SOL/USD exactly |
| +32 | `price_message.price` | `i64` | Aggregate mantissa; value = `price × 10^exponent` |
| +40 | `price_message.conf` | `u64` | Confidence interval mantissa, same exponent; consumer policy bounds its width |
| +48 | `price_message.exponent` | `i32` | Scaling exponent (SOL/USD fixture uses −8; do not hard-code blindly for other feeds) |
| +52 | `price_message.publish_time` | `i64` | Unix seconds when the aggregate was published; the freshness input |
| +60 | `price_message.prev_publish_time` | `i64` | Previous update time; unique-update semantics: for time *t*, the update with `prev_publish_time < t ≤ publish_time` (pythnet-sdk source) |
| +68 | `price_message.ema_price` | `i64` | EMA mantissa, same exponent |
| +76 | `price_message.ema_conf` | `u64` | EMA confidence mantissa |
| 125 (Full) / 126 (Partial) | `posted_slot` | `u64` | Solana slot associated with posting (name/type verified; exact definition not confirmed from SDK source — missing) |

Total size: **133 bytes (Full)** or **134 bytes (Partial)** — the Borsh enum
makes Partial one byte longer and shifts every later field by one. Any
hand-rolled decoder that assumes a fixed message offset is wrong for one of
the two variants. `price_message` itself is 84 bytes.

### Three different "signers" — do not merge them

1. **Update signer(s):** who authenticated the price. Legacy Core: Wormhole
   guardians. Upgraded Core: 5 Pro routers signing a Merkle root of
   aggregates, ECDSA secp256k1 (same scheme as guardians), quorum 3/5.
   Pro direct: Ed25519 signed payload in `solana` format, verified in-tx via
   the built-in ed25519 program plus the Pro program/storage accounts.
2. **`write_authority`:** the account-level writer who can close/overwrite an
   ephemeral price update account and reclaim rent. It says nothing about
   price authenticity; anyone can post a genuine update.
3. **Receiver program (account owner):** the program whose verification
   created the stored account. Consumer-side authenticity rests on checking
   `owner == chosen receiver program` (Anchor `Account<'info, PriceUpdateV2>`
   does this; non-Anchor consumers must do it themselves), because anyone can
   fabricate bytes with the right discriminator under a different owner.

Stale-semantics warning: docs.rs 1.1.0 describes `verification_level` as "how
many Wormhole guardian signatures have been verified" and `Full` as two-thirds
of guardians. That wording predates the router upgrade. Whether `Full` now
maps exactly to the 3/5 router quorum inside the deployed receiver was **not
confirmed from receiver source in this run** and is listed as missing
evidence, not assumed.

## Program IDs: verified vs missing

| Role | ID | Status |
|---|---|---|
| Pyth Pro program (Solana) | `pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt` | Verified, official Solana guide |
| Pyth Pro storage | `3rdJbqfnagQ4yx9HXJViD4zc4xpiSqmFsKpPuSCQVyQL` | Verified, official Solana guide |
| Pyth Pro treasury | `Gx4MBPb1vqZLJajZmsKLg8fGw9ErhoKsR8LeKcCKFyak` | Verified, official Solana guide |
| Original Core receiver (legacy) | `rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ` | Corroborated by solana.com developer docs; **not** extracted from Pyth's contract-address table in this run (table values did not render in the text fetch) |
| Core Compatible receiver / push oracle / wormhole | — | **Missing.** Official guide names the `PRO_COMPATIBLE_*_PROGRAM_ID` constants; values were not extracted from an official source, and third-party values were deliberately not copied as fact |
| Original push oracle / wormhole | — | **Missing** for the same reason |

Also noted from the official contract-addresses page: the Pro signing key
rotates on **7 January 2027**; the rotation notice itself was not read in
full (missing), and no signer set is pinned here.

## Provenance chain

Publishers (permissioned, per-feed) submit over authenticated WebSockets →
relayer validates publisher API keys / optional Ed25519 signatures and
sanity-checks feed ids, timestamps and values → routers aggregate (median
price, interquartile-range confidence, deterministic across routers, stale
publisher data removed) → then either:

- **Core:** routers sign the Merkle root; Hermes (API-key gated since the
  upgrade; `hermes.pyth.network` and `pyth.dourolabs.app/hermes` serve the
  same API) serves signed roots, price messages and Merkle proofs; consumer
  fetches and submits; receiver verifies quorum + proof and writes
  `PriceUpdateV2`; or the sponsored pusher keeps shard-0 price-feed accounts
  updated for listed feeds.
- **Pro direct:** subscription/REST returns a signed payload (`formats:
  ["solana"]` for Ed25519); the transaction carries it; verification happens
  inside that transaction; no price is stored by the Pro contract. Pro
  payload fields differ from Core's message (numeric feed id, `i16`
  exponent, microsecond `feedUpdateTimestamp`, publisher count) — another
  reason the two paths' freshness checks are not copy-pasteable.

## Freshness semantics

- `publish_time` is the aggregate's publication time (seconds, Core). Age is
  `clock − publish_time`; `get_price_no_older_than(clock, maximum_age,
  feed_id)` is the SDK's combined feed + Full-verification + age check
  (official example uses `maximum_age = 30`). The exact boundary inequality
  was not confirmed from SDK source; the checker treats `age ≤ maximum_age`
  as fresh and labels that as consumer policy.
- `prev_publish_time < publish_time` must hold; the pair identifies the
  unique update covering an instant, which is what makes
  first-update-at-or-after-*t* settlement rules expressible.
- `posted_slot` is a Solana-slot stamp, not a wall clock: slot cadence varies,
  so it cannot substitute for `publish_time` age checks. A fresh
  `posted_slot` carrying an old `publish_time` is still a stale price.
- Sponsored Solana SOL/USD (shard 0) is listed at **1-minute heartbeat /
  0.5% deviation**, but the official page disclaims delays (chain halts, gas
  estimation) and advises running your own price-pusher for reliability.
  Heartbeat is a target, **not a freshness guarantee**; staleness tolerance
  (`maximum_age`, confidence width) remains application policy. The checker
  defaults (30 s, conf ≤ 1% of price, future-dated rejected) are policy
  choices, stricter in places than the SDK, and are labelled as such in code.

## Claim-by-claim: verified / missing

| # | Claim | Verdict |
|---|---|---|
| 1 | Core stores verified prices on-chain; Pro verifies signed price in-tx, stores none | Verified (official docs) |
| 2 | Core upgraded 2026-08-26 16:00 UTC to Pro backend, same interface/addresses | Verified (official docs) |
| 3 | Upgraded Core quorum 3/5 routers, ECDSA, Merkle root; legacy 13/19 guardians | Verified (official docs) |
| 4 | Hermes requires API key since upgrade | Verified (official docs) |
| 5 | SOL/USD Core hex id and Pro numeric id 5, distinct namespaces | Verified (official SDK README; official llms txt) |
| 6 | `PriceUpdateV2` / `PriceFeedMessage` field order, types, offsets, 133/134-byte sizes | Verified (docs.rs 1.1.0 + pythnet-sdk 2.3.1 + local discriminator computation) |
| 7 | `pro-compatible` needs crate ≥1.2.0; 1.2.0↔Anchor 0.32.1, 2.0.0↔Anchor 1.0 | Verified (official docs) |
| 8 | Latest crate version on crates.io | **Missing** (fetch failed; no claim made) |
| 9 | Pro program/storage/treasury IDs | Verified (official Solana guide) |
| 10 | Legacy receiver ID `rec5EKM…LtFJ` | Corroborated (solana.com), not primary-extracted |
| 11 | Core Compatible / push-oracle / wormhole ID values | **Missing** (constants named officially; values not extracted) |
| 12 | `Full` post-upgrade = exactly 3/5 router quorum in deployed receiver | **Missing** (legacy guardian wording is stale; source not read) |
| 13 | Sponsored SOL/USD 1-min heartbeat is a guarantee | **False as stated**: target with official delay disclaimer |
| 14 | Any real signature, Hermes/Pro response, or on-chain account | **Not run** (no credentials, per scope) |
| 15 | Signer/guardian/router key sets; 2027-01-07 rotation details | **Missing / not pinned** |
| 16 | `posted_slot` exact definition; SDK age-boundary inequality | **Missing** (checker policy labelled) |

## Offline reproduction (clean, no network)

```bash
cd evidence/poauth01-authenticated-receiver-provenance
python3 check_receiver_provenance.py
python3 -m unittest -v
sha256sum -c SHA256SUMS
```

Stdlib only. The checker builds a synthetic Full `PriceUpdateV2` fixture
(price 200.00 ± 0.10 at exponent −8, fixed timestamps/slot — **not** a real
price or signed update), validates discriminator, offsets, SOL/USD feed id,
Full verification, freshness window, `prev < publish`, exponent/confidence
sanity, `posted_slot`, and owner string; then proves eight negative controls
fail closed: wrong discriminator, wrong feed, Partial when Full is required,
stale, future-dated, truncated, `prev ≥ publish`, over-wide confidence. Unit
tests additionally cover the Partial one-byte shift, boundary age, padding,
unknown variant and wrong owner.

## Limits

- No live Hermes/Pro call, no on-chain read, no real payload, no signature
  verification of any kind was performed; the fixture is synthetic and a
  passing fixture proves layout/policy conformance only, never authenticity.
- Program-ID values listed as missing must be taken from Pyth's contract
  addresses / SDK constants before any real integration; do not fill them
  from third-party posts.
- Docs are a moving target (signing-key rotation 2027-01-07; sponsored list
  "subject to change"); re-pin before relying on this after those dates.
- Freshness/confidence thresholds here are illustrative consumer policy, not
  Pyth guarantees and not financial advice.

## Disclosure

AI-assisted research and code (Muse), prepared for creasylol's PO-AUTH-01
slot. All factual claims are sourced above or explicitly marked missing/not
run. DCO sign-off applied on the delivery commit.
