# IMP-02 Synthetic market record normalization (draft)

**Status:** proposed candidate. **0.25 SOL only if the owner explicitly funds it.** Not funded. No award yet.

## Scope

Pin an original fixture schema, compile native Crust checked numeric conversions, and verify parity against an independent decimal/integer reference for stated units and missing/nullable fields.

## Acceptance criteria

- Original schema, not a copied third-party OpenAPI file.
- Absent, null, and present zero stay distinct.
- Crust checked conversions compile and match the independent reference on the pinned fixtures.
- Overflow and non-canonical decimals fail closed.
- Pass/fail/not-run table, commands, versions, hashes, limitations, AI disclosure, DCO.

## Out of scope

Live markets, live quotes, and unverified historical wire scales presented as current fact.
