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

## Maintainer-requested revision (PR #1212 review, 2026-12-30)

Pinned source revision for every source/ABI claim below:
`pyth-network/pyth-crosschain` commit
[`22d153271b63d1fd78a5d25ed8f29487ec7bc62b`](https://github.com/pyth-network/pyth-crosschain/commit/22d153271b63d1fd78a5d25ed8f29487ec7bc62b)
(main HEAD when read, committer date 2026-12-23). Exact references:

| Item | Pinned reference |
|---|---|
| Original receiver program | `target_chains/solana/programs/pyth-solana-receiver/src/lib.rs` L42 `declare_id!(pyth_solana_receiver_sdk::ID)`; ID resolves in SDK `target_chains/solana/pyth_solana_receiver_sdk/src/lib.rs` L17–25: without `pro-compatible`, `rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ` (original Core receiver) + push oracle `pythWSnswVUd12oZpeFP8e9CVaEqJg25g1Vtc2biRsT`; with `pro-compatible`, `rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp` (Core Compatible receiver) + push oracle `pyt2F414BA6dPttK6RddPZUdHfapoBN24GL5wbrPCou` |
| JS address constants (same commit) | `target_chains/solana/sdk/js/pyth_solana_receiver/src/address.ts` L10–35: same receiver/push-oracle IDs, plus wormhole `HDwcJBJXjL9FpJ7UBsYBtaDjsBUhuLCUYoz3zr8SWWaQ` (original) and `HDw2E7P8X1SkCyjvoGsfBGAVUutKcj874bXjHrpVYrVL` (pro-compatible) |
| `PriceUpdateV2` / `VerificationLevel` | `target_chains/solana/pyth_solana_receiver_sdk/src/price_update.rs` L18–25 (enum `Partial{num_signatures}` / `Full`), L43–60 (struct + `LEN`) |
| `PriceFeedMessage` | `pythnet/pythnet_sdk/src/messages.rs` L91–114 (field order/types; uniqueness semantics L99–101) |
| SDK age formula | `price_update.rs` L235–255: `publish_time.saturating_add(maximum_age) >= clock.unix_timestamp`, else `PriceTooOld`; `get_price_no_older_than` L279–291 additionally requires `Full`. **Inclusive boundary: age exactly `maximum_age` is fresh** (equivalently `clock - publish_time <= maximum_age` for non-future prices; note the SDK formula alone also admits future-dated prices, which this package's stricter policy rejects separately) |
| `posted_slot` definition/assignment | Defined `price_update.rs` L48: "The slot at which this price update was posted." Assigned in receiver `lib.rs` L467: `price_update_account.posted_slot = Clock::get()?.slot;` — i.e. the Solana Clock sysvar slot of the posting transaction, set by the receiver program at write time (same write sets `write_authority` L464, `verification_level` L465, `price_message` L466), not a publisher/aggregate timestamp |
| `Full` in receiver source | Receiver `lib.rs` L143–156: `Full` iff VAA `signature_count >= quorum(guardian_keys.len())`, else `Partial{num_signatures: signature_count}`; minimum signatures from on-chain config (L145–149) |

### Source/ABI evidence vs deployed signer-path verification (separate)

- **Source/ABI evidence (this package):** the pinned commit proves what the
  receiver/SDK *source* declares — account layout, program IDs in
  `declare_id!`/constants, age formula, `posted_slot` assignment, and the
  quorum rule as coded. It does **not** prove the deployed programs at those
  addresses run this exact bytecode, nor what their on-chain config contains.
- **Deployed signer-path verification (not done, no live calls):** would
  require reading the deployed program/upgrade authority and config accounts
  (data sources, `minimum_signatures`, guardian/router set account contents)
  and verifying a real signed update end-to-end. None of that was performed;
  no signature of any kind was verified here.

### Current Core vs Pro receiver/signer provenance gaps

- **Core (original + Core Compatible receivers):** source pins above close the
  program-ID and layout gaps. Remaining gaps: (a) deployed bytecode/config
  unverified (above); (b) how the coded `quorum(guardian_keys.len())` rule
  maps to the documented post-upgrade 3-of-5 router quorum depends on the
  deployed guardian-set account contents, which were not read — so
  "`Full` = exactly 3/5 routers in the deployed receiver" remains
  **unconfirmed**, not assumed; (c) router/guardian signer key sets not pinned.
- **Pro (direct signed payloads):** signer is a single Pro signing key per
  scheme (Ed25519 for `solana` format), rotating 7 January 2027 (below).
  Remaining gaps: the deployed Pro program/storage trusted-signer set was not
  read on-chain, and no Pro payload signature was verified; key provenance
  rests on the official notice, not on deployed-state verification.

### Signing-key rotation notice (7 January 2027)

Official notice: "Pyth Pro price update signing key rotation - Jan 7, 2027",
Pyth Developer Forum, 18 December 2026 —
<https://dev-forum.pyth.network/t/pyth-pro-price-update-signing-key-rotation-jan-7-2027/964>
(linked from <https://docs.pyth.network/pro/contract-addresses>, which states
"The key that signs Pyth Pro price updates rotates on January 7, 2027").
What the notice itself states:

- Affected: consumers getting live/historical updates from
  `pyth-lazer-{0,1,2}.dourolabs.app` in `Evm`, `Solana`, `LeEcdsa` or
  `PackedEvmEcdsa` format **and** verifying signatures outside the official
  contracts. Explicitly **not** affected: Pyth Core APIs (Hermes) users.
- Keys — Ed25519: current `9gKEEcFzSd1PDYBKWAKZi4Sq4ZCUaVX5oTr8kEjdwsfR` →
  new `8W7MwR5vzbNqPzZ3ez41XXJ9ShUskRpTfZQkbXNBvPc6`;
  ECDSA: current `0x26fb61a864c758ae9fba027a96010480658385b9` →
  new `0x35B21bBbeadd1DFf080eDa65335aBE20e35d343b`.
- Timeline: accept both keys until **7 January 2027 15:00 UTC**; at that time
  Pro APIs start signing with the new key; after that, stop accepting the
  current key.

So this rotation is a **Pro direct-signer** event; per the notice it does not
change Core/Hermes consumption, and it says nothing about Core router/guardian
sets. Consumers verifying Pro signatures outside official contracts must
dual-accept before the switchover or they will reject valid updates after it.

### Strict consumer policy: owner now required

`validate()` (strict synthetic consumer policy) now **requires owner
metadata**: `owner=None`/absent/empty/whitespace is rejected before any byte
is trusted, with a regression test
(`test_missing_owner_rejected_regression`). The layout-only parser is retained
as the explicitly separate `parse_layout_only()` (alias `parse`): it decodes
bytes only — no owner, feed, freshness or authenticity check — and its success
must never be read as validation (`test_layout_only_parser_is_explicitly_separate`).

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
| 125 (Full) / 126 (Partial) | `posted_slot` | `u64` | "The slot at which this price update was posted" (SDK L48); assigned `Clock::get()?.slot` by receiver at write time (receiver L467) — see revision section |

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

Stale-semantics warning: docs.rs 1.1.0 and the pinned SDK source still describe
`verification_level` in Wormhole-guardian wording. The pinned receiver source
codes `Full` as `signature_count >= quorum(guardian_keys.len())` (L150–156);
whether that equals the documented 3/5 router quorum in the *deployed*
receiver depends on deployed guardian-set contents, not read here — unconfirmed,
not assumed (see revision section).

## Program IDs: verified vs missing

| Role | ID | Status |
|---|---|---|
| Pyth Pro program (Solana) | `pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt` | Verified, official Solana guide |
| Pyth Pro storage | `3rdJbqfnagQ4yx9HXJViD4zc4xpiSqmFsKpPuSCQVyQL` | Verified, official Solana guide |
| Pyth Pro treasury | `Gx4MBPb1vqZLJajZmsKLg8fGw9ErhoKsR8LeKcCKFyak` | Verified, official Solana guide |
| Original Core receiver | `rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ` | Verified in pinned source: SDK `lib.rs` L22 (non-`pro-compatible` `declare_id!`), JS `address.ts` L10–12; also corroborated by solana.com |
| Core Compatible receiver | `rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp` | Verified in pinned source: SDK `lib.rs` L19, JS `address.ts` L25–27 |
| Original push oracle / wormhole | `pythWSnswVUd12oZpeFP8e9CVaEqJg25g1Vtc2biRsT` / `HDwcJBJXjL9FpJ7UBsYBtaDjsBUhuLCUYoz3zr8SWWaQ` | Verified in pinned source: SDK `lib.rs` L23; JS `address.ts` L17–23 |
| Core Compatible push oracle / wormhole | `pyt2F414BA6dPttK6RddPZUdHfapoBN24GL5wbrPCou` / `HDw2E7P8X1SkCyjvoGsfBGAVUutKcj874bXjHrpVYrVL` | Verified in pinned source: SDK `lib.rs` L20; JS `address.ts` L29–35 |

Source-declared IDs are source/ABI evidence, not deployed-state verification
(see revision section). The Pro signing-key rotation notice for
**7 January 2027 15:00 UTC** is cited in full in the revision section.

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

- `publish_time` is the aggregate's publication time (seconds, Core).
  `get_price_no_older_than(clock, maximum_age, feed_id)` is the SDK's combined
  feed + Full-verification + age check (official example uses
  `maximum_age = 30`). Pinned SDK formula (`price_update.rs` L247–253):
  `publish_time.saturating_add(maximum_age) >= clock.unix_timestamp` —
  **inclusive**: age exactly `maximum_age` is fresh. The checker implements
  that boundary and additionally rejects future-dated prices as stricter
  consumer policy (the SDK formula alone would admit them).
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
| 10 | Original receiver ID `rec5EKM…LtFJ` | Verified in pinned source (SDK `lib.rs` L22; JS `address.ts` L10–12) + solana.com corroboration |
| 11 | Core Compatible receiver/push-oracle/wormhole + original push-oracle/wormhole ID values | Verified in pinned source (SDK `lib.rs` L17–25; JS `address.ts` L10–35); deployed state not verified |
| 12 | `Full` post-upgrade = exactly 3/5 router quorum in deployed receiver | **Unconfirmed**: pinned source codes `signature_count >= quorum(guardian_keys.len())`; deployed guardian-set contents not read |
| 13 | Sponsored SOL/USD 1-min heartbeat is a guarantee | **False as stated**: target with official delay disclaimer |
| 14 | Any real signature, Hermes/Pro response, or on-chain account | **Not run** (no credentials, per scope) |
| 15 | Signer/guardian/router key sets; 2027-01-07 rotation details | Rotation notice verified + cited (Pro direct signer only; Hermes/Core not affected; old/new Ed25519+ECDSA keys, 15:00 UTC switchover). Deployed Core router/guardian set and Pro trusted-signer set **not read** |
| 16 | `posted_slot` exact definition; SDK age-boundary inequality | Verified in pinned source: `posted_slot = Clock::get()?.slot` at posting (receiver L467; SDK L48); age inclusive `publish_time + maximum_age >= clock` (SDK L247–253) |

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
sanity, `posted_slot`, and required owner metadata; then proves nine negative
controls fail closed: wrong discriminator, wrong feed, Partial when Full is
required, stale, future-dated, truncated, `prev ≥ publish`, over-wide
confidence, and missing owner. 17 unit tests additionally cover the Partial
one-byte shift, inclusive boundary age, padding, unknown variant, wrong
owner, missing-owner regression, and layout-only parser separation.

## Limits

- No live Hermes/Pro call, no on-chain read, no real payload, no signature
  verification of any kind was performed; the fixture is synthetic and a
  passing fixture proves layout/policy conformance only, never authenticity.
- Program IDs are pinned from source at the commit above, not verified
  against deployed state; re-check deployed program/config accounts before
  any real integration.
- Docs are a moving target (signing-key rotation 2027-01-07; sponsored list
  "subject to change"); re-pin before relying on this after those dates.
- Freshness/confidence thresholds here are illustrative consumer policy, not
  Pyth guarantees and not financial advice.

## Disclosure

AI-assisted research and code (Muse), prepared for creasylol's PO-AUTH-01
slot. All factual claims are sourced above or explicitly marked missing/not
run. DCO sign-off applied on the delivery commit.
