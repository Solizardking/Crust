# Independent instrument and provider documentation review

Exact reviewed head: 7bd5e4feaa940f19624bd13a67e734e67b6e74a6 (2026-12-29).

All six issuer pages in M8 were reviewed and corroborate the named underlying security:
- NVDA: NVIDIA, Nasdaq.
- AAPL: Apple, Nasdaq.
- META: Meta Platforms, Nasdaq.
- BLK: BlackRock, NYSE.
- MSTR: Strategy Inc., Nasdaq.
- IONQ: IonQ, NYSE.

These are issuer attestations of instrument identity, not independent reserve, redemption, legal-rights or liquidity assurance. See the individual issuer publication URLs in M8's issuer-identity-seed.json. The tokenized representation, underlying equity and any derivative are distinct instruments.

The official [Pyth Terminal documentation](https://docs.pyth.network/pro/pyth-terminal) names underlying AAPL, NVDA and META (three of six); specific BLK, MSTR and IONQ feed coverage was not established in the reviewed documentation. This is documentary coverage only, not current feed availability, token price matching, or on-chain verification. [Pyth reference data](https://docs.pyth.network/pro/symbology-reference) describes market classes and schedules; [feed identifiers](https://docs.pyth.network/pro/price-feed-ids) distinguishes reference IDs and data products. [Contract version documentation](https://docs.pyth.network/pro/contract-addresses) distinguishes Core and Pro. The announced January 7, 2027 signing-key rotation is an additional reason to require current provider-version review before release.

No feed IDs mapped to execution, no live data capture, no compiled authentication, no Percolator ABI qualification or risk integration. Production use remains NO-GO. 
