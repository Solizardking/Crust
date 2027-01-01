# Phoenix × Crust — M0 portability scope

Independent research; no affiliation with Ellipsis Labs, Phoenix, Imperial or Solana.

## Source and license inventory

- Public developer SDK: https://github.com/Ellipsis-Labs/rise-public/tree/e181622f568c444ada2d2db217fa0ef49baddb6c
- MIT license at that revision: Git blob `bbfde9ad08e5b6b3b090f709b16dda74a8366545`. Preserve copyright and license notices for any later adapted code. Nothing upstream is copied in this M0.
- Pinned tree inventory: 1,424 Git tree entries, non-truncated. The public tree contains `ts`, `rust/sdk`, `programs/example-program`, `programs/trader-onboarder` and `programs/close-position-and-withdraw`. These are SDKs and integration examples, not evidence of access to the deployed exchange's complete source or a full protocol port.
- Phoenix documented read-only configuration: https://docs.phoenix.trade/api/exchange/get-exchange. The documentation states that the exchange snapshot is configuration, not live mark prices.
- Imperial router catalog: 124 distinct Phoenix symbols from a read-only directory inspection on Dec 29, 2026. No price authentication, orders, on-chain validation or market authorization inferred.
- See also https://github.com/Solizardking/Crust/pull/1137 and #1138 for the separate oracle research and evidence workspace.

## First scope

Start with independent fictional metadata records, identity and unit labels, and display-only conversion helpers. Keep an SDK/source inventory distinct from code translation; record exact input hashes, reference revisions and license per artifact. Inventory entries must label whether a public source is SDK, example, test, or complete implementation. Do not treat a public CPI example as a copy of the exchange runtime.

Proposed evidence sequence: establish the ordinary offline reference; compile small original Crust metadata examples; compare ordinary fictional results; add independently reviewed Lean statements with precise scope; attach source/artifact receipt identities to a Proof Passport. The passport records evidence, not correctness or launch authority by itself.

No wallets, quote/order routes, account mutation, real financial calculations, CPI execution, deployment, signing, or asset movement. Full Phoenix program source, protocol compatibility and safety remain unqualified. A distinct scope must be owner-approved before bounty registration.
