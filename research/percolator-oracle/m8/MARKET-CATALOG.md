# M8: read-only market catalog qualification

Status: discovery and review only; no market pricing, quote routing, signing, settlement, funding or execution. The M7 receipt remains fictional local correspondence, not source authentication.

## Source roles

- Sunrise: canonical Solana asset identity and issuer/listing evidence. See the [Solana Sunrise overview](https://solana.com/ja/news/how-external-assets-start-trading-on-solana-from-day-one). The provider API documentation at https://docs.sunrise.xyz was not retrievable in this review; do not assume endpoint schemas or completeness.
- Backpack: public market metadata, instrument classification and market-session evidence; see [official API docs](https://docs.backpack.exchange/). Keep exchange instruments, tokenized securities and perps distinct. Venue quotes are not authenticated chain oracle inputs.
- Raydium: index all supported pool families (AMM v4, CPMM and CLMM) through the public [V3 advanced pool listing](https://docs.raydium.io/api-reference/api-v3-endpoints/pools/list-pools-with-advanced-filters-v2), including stocks/ETFs where issuer provenance establishes their classification. The [Dec 21 API migration notice](https://docs.raydium.io/reference/changelog/2026-12-21-legacy-api-v1-sunset-and-v2-ui-shutdown) prefers cursor pagination. No completeness claim until a full bounded snapshot with page counts and reconciliation exists.
- Imperial: previously observed 124 distinct Phoenix-facing symbols; not a verified mapping to Percolator instruments or authenticated prices.

## Catalog evidence

Use distinct canonical asset identity, issuer identity, instrument class, venue identifier, pool family, source documentation revision, observation timestamp and review disposition. Distinguish missing/unverified from confirmed data. Never join solely by a display ticker. Retain distinct tokenized versions of the same security and the underlying instrument as distinct records. Record market-session and issuer eligibility metadata where verified; treat unknown as unknown.

Read-only catalog acceptance: exact public metadata provenance, duplicate-free inventory by venue identity, explicit coverage denominator and missing pages, independently reviewed issuer/mint correspondence. No automatic publication as an oracle feed. A separate review must assess liquidity, hours, corporate actions, redemption, data licensing and applicable restrictions before financial use.

All money-facing state remains disabled. No price source has been qualified for compiled-program authentication or Percolator execution. Independent M7 reproduction: 32 ordinary fictional correspondences and byte-identical SHA-256 db43e6279c413e10ccfb26a4512b6e3fe3b44004f469d6b6f4bcefa113afb5e1 at head 10f45eec06d3044f90414815d76671c4b7d66e7d.
