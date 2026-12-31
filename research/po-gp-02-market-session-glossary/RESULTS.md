# PO-GP-02 results

Retrieval date for all sources: 2026-12-31 (retrieval time of day not recorded). Providers: Alpaca, Massive, Nasdaq, NYSE Arca. Corpus is US-equity-centered with selected options/crypto comparisons; one provider's crypto terms are not generalised to all crypto.

## Counts (recomputed from glossary.json, reconciled against inventory.json)

- Terms: 17
- Providers: 4
- Entries (term x provider): 68
- Defined: 49
- Not defined in fetched pages: 19

| Provider | Defined | Not defined | Total |
| --- | --- | --- | --- |
| Alpaca | 13 | 4 | 17 |
| Massive | 14 | 3 | 17 |
| Nasdaq | 12 | 5 | 17 |
| NYSE Arca | 10 | 7 | 17 |

| Category | Terms | Defined entries |
| --- | --- | --- |
| market-session | 7 | 26 |
| instrument | 5 | 10 |
| asset-class | 5 | 13 |

Definition kinds among defined entries: by-reference 1, formal 12, operational 21, scope 1, taxonomy 14.

Not-defined gaps classified: used-without-definition 2, not-found-in-reviewed-pages 8, outside-documented-scope 9 (per-cell table with pages and aliases checked in README).

Source pages fetched and excerpted: 14 (see README source table and SOURCE-TRAIL.md). Excerpt files: 18 including 4 checked-sources files.

## Divergences, reclassified

10 divergences reclassified by provider role, instrument, venue/service, session, timezone and effective status: **0 genuine conflicts, 2 naming differences (D2 session names, D7 class polysemy), 8 scope differences (D1 overnight start, D3 4:15 close, D4 extended-hours scope, D5 trading-day boundary, D6 asset-class taxonomies, D8 halt triggers/resumption, D9 options vs equity sessions, D10 crypto scope)**. Sub-claims the excerpt corpus does not contain are marked unresolved inside D1, D3, D4, D5, D8, D9 and D10 rather than asserted. Headline collapses: the 8 PM vs 9 PM overnight gap is an ATS-service vs exchange-session scope difference, not a disagreement about one session; the 4:15 PM close is product-qualified, not the regular equity close.

What transfers: the three daytime ET clock windows, the 4:00 a.m. overnight end, Sunday-evening-to-Monday attribution principle, NMS-eligibility scoping, and the core halt meaning. What does not: session names, overnight start, extended-hours inclusion of overnight, asset-class enumerations, bare "class", halt triggers/resumption, options boundaries, crypto session assumptions.

## Limitations

- Nonfinancial glossary only: no prices, trading, market execution or oracle implementation; not legal/financial advice.
- US-equity-centered corpus with selected options/crypto comparisons; not a survey of futures, non-US or crypto-native venues.
- 'Not defined' is bounded to the pages fetched on 2026-12-31 for each provider, classified per cell in README; it is not a claim about the provider's whole documentation.
- Provider pages change; several are unversioned. Entries are pinned by retrieval date and stated page revision/date only; retrieval time of day was not recorded.
- Excerpt SHA-256 proves quote == excerpt file in this package, not excerpt == live page (see SOURCE-TRAIL.md).
- Independent review is pending until a reviewer replays the offline command against the final submitted commit.
