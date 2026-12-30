# M9: price-feed qualification (documentation review)

Status: source qualification incomplete. M8 independent byte review matched two owner-supplied RPC captures (seven initialized mint accounts, six Token-2022 issuer equity mints, six decimals). This is asset identity evidence, not a price feed or authenticated live data.

Candidate provider: Pyth. Official references reviewed 2026-12-29:
- [Feed IDs](https://docs.pyth.network/pro/price-feed-ids) distinguish feed identifier, asset class, exponent, status and channel.
- [Symbology and reference data](https://docs.pyth.network/pro/symbology-reference) distinguishes reference metadata from current price payloads.
- [Understanding price data](https://docs.pyth.network/pro/understanding-price-data) describes confidence, sessions and corporate actions.
- [Contract addresses](https://docs.pyth.network/pro/contract-addresses) distinguishes Core and Pro verification; these must not be conflated.
- [Solana guide](https://docs.pyth.network/pro/use-prices-on-blockchain/solana) provides supported provider verification references.

No provider contract version or feed has yet been approved for Crust. Any future qualification requires independent review of exactly which provider/version and instrument a feed represents, availability and licensing, documented semantics, freshness/source confidence and corporate-action behavior, and a separate audited compiled implementation. Underlying equity quotes are not necessarily the value of tokenized issuer representations. A Raydium pool observation or Backpack market listing is not an authenticated oracle price.

Acceptance evidence matrix: provider documentation reviewed; public catalog identity subset corroborated; live provider quote not captured or cryptographically verified; issuer/underlying mapping and market listing coverage incomplete; compiled source authentication not implemented; Percolator compatibility not established. No pricing, trading, settlement, funding, transaction generation or deployment authorized. Production market use NO-GO.
