# IMP-01 documentation and version matrix

Independent catalogue of Imperial public documentation as fetched on 2026-12-26. This page is not affiliated with Imperial and does not claim partnership.  <!-- pragma: allowlist secret -->

Live trading endpoints were not called. The documented OpenAPI URL `https://api.imperial.trade/api/v1/openapi.json` and REST base `https://api.imperial.trade/api/v1` were recorded from the docs and left unprobed.

## Fetch log

| URL | HTTP | Bytes | SHA-256 | Notes |
| --- | ---: | ---: | --- | --- |
| https://docs.imperial.trade/ | 200 | 408312 | f61b414c12ecad3644fa690fe502d82c960021c8fc2657588c0bd3d052055574 | Landing HTML. Visible `Last updated` timestamp `2026-12-04T20:18:22`. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/llms.txt | 200 | 3569 | 05cdb56e82c5f7fd9ab8ea3bc4ec641ad76c9acdf81db9dec38c7803c6e7e996 | Index. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/api.md | 200 | 2524 | d933b8ed1a43867f10f15297723f8f1b011430c1733e09090f4c569243b9ba77 | Available on 2026-12-26. The attached brief said this detail page was unavailable during an earlier review. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/api | 200 | 398514 | (HTML; markdown pin above) | Same API page as HTML. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/llms-full.txt | 200 | 103418 | ebddbc92052505c69bc4000227b91651f52d8c6acefd8e9df350e420803e329a | Full markdown export. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/sitemap.md | 200 | 3569 | 05cdb56e82c5f7fd9ab8ea3bc4ec641ad76c9acdf81db9dec38c7803c6e7e996 | Same bytes as `llms.txt` on this fetch. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/markets.md | 200 | 2686 | d6c53dc2d4f8ca5c6d41b4f382323f5e436397e6d500d163be7daa3d1bad2392 | Current markets page. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/prices.md | 200 | 2075 | c783ae2a69f5b832b7a05f072cf5a4471605e161f3e1b54db20d8d5d4950dbd1 | Three prices. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/imperial/fees.md | 200 | 2705 | 18082b60afa4c4450079dd4071562644553e384fa45287b1e76e3d89347b9bc0 | 1 bp fee. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/funding-rates.md | 200 | 1634 | 194d0f2dd4476acbc87c257b02b18f4f4abf6fb3845fb89c67021be99515b6e0 | Continuous funding. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/halts.md | 200 | 1631 | 176f9e3c4ca73f72f4a2f17105077d6428dfd5462f73140c592b5887620597b1 | Halt endpoint named. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/order-types.md | 200 | 3718 | cebc8b675017dc4159c154855d96da148f540dc7ea5eb1f9a465f5d8ccb1d148 | Order types. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/builder-codes.md | 200 | 1620 | 450da4c7719557baf1f4c7e1143be9745d1fbcf8e215f532cc96d2ff4bb1a9bc | Builder fee preview fields. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/markets.md | 200 | 2139 | a4f5e38008bb68d7ce0154e5ddf0fe979d0b34227504abb03308f6d58857530c | Body is **Page Not Found**. Guessed `/trade/` path is retired or never published. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/prices.md | 200 | 2174 | 2529b2a2692ff0a927218635cedf0e3426665c102bb3c43792ff911d54196b16 | Body is **Page Not Found**. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/order-types.md | 200 | 2162 | a06408fc4c874271f49430c4b2b3974d27183d6bf49d16de9dc7fc6f741dabc4 | Body is **Page Not Found**. |  <!-- pragma: allowlist secret -->
| https://docs.imperial.space/ | 200 after redirect | 408312 | same as landing | Redirected to `https://docs.imperial.trade/`. Terms still mention `docs.imperial.space` and `imperial.space`. |  <!-- pragma: allowlist secret -->

GitBook missing pages returned HTTP 200 with a not-found body. Status alone is not availability.

## Current documented public data interfaces

Quoted from official docs. Integer wire scales are **not** published on these pages.

| Interface | Documented role | Fields / units named in docs | Nullable? |
| --- | --- | --- | --- |
| `GET /api/v1/armada/markets` | Current market list and leverage / `marginTiers` | Live list; docs do not publish field types | unknown |
| `GET /api/v1/armada/orderbook?asset=BTC` | Public book | asset query | unknown |
| `GET /api/v1/armada/fills` | Last-24h fill quality | not fully specified on the API index page | unknown |
| `GET /api/v1/armada/quote` | Estimate, not a firm price | `servedAtMs`, `quote.bookAgeMs`, `quoteId`, `expiresAtMs` (20s) | unknown |
| `GET /api/v1/armada/halt?asset=BTC` | Halt, announcement, failover | halted, since, announced, backup liquidity | `since` implied optional when not halted; not schema-specified |
| `GET /trade-preview?...&builderCode=CODE` | Builder fee preview | `builderFeeUsd`, `builderFeeBps` | unknown |
| Docs MCP | `https://docs.imperial.trade/~gitbook/mcp` | documentation search | n/a |

Trading, account, quote-to-order, and builder payout routes are documented and **out of scope** for this showcase.

## Semantics recorded from current docs

- Imperial describes itself as a Solana perpetuals exchange. Fills use external liquidity; positions are recorded on Solana.
- Liquidity docs name Lighter and Hyperliquid as the combined books. Older venue lists are not assumed current.
- Trading fee: 0.01% (1 bp) of notional on open and on close. No platform fee, maker/taker split, or spread markup on top.
- Builder fee: up to 0.10% of filled notional; liquidations carry none.
- Funding: positive rate means longs pay shorts. Accrues every second. Charged on entry notional in USD. Example: long $20,000, +0.001% per hour, 24 hours → $4.80.
- Prices: fill, mark, verification (Pyth). Verification does not refuse trades.
- Profiles: up to six subaccounts.
- Rate limits: 600 requests/minute, bursts to 120; signed-in is per wallet, otherwise per IP.
- Collateral: USDC. Docs state deposits sit in the Imperial program.

## Units this showcase uses

Because the public narrative docs do not publish integer encodings, IMP-02/03 pin **original Crust fixture units**:

- `usd_micro`: 1 USD = 1_000_000
- `usd_nano`: 1 USD = 1_000_000_000
- `bps`: 1 = 0.01%
- `rate_e9_per_hour`: 10_000 = 0.001% per hour

These are labelled fictional. They are not asserted as current Imperial API integers.

## Historical owner-adapter assumptions (unverified)

The private owner repository `Solizardking/imperial-perps-mcp-server` README describes public marks, funding, routes and market reads plus gated trading tools. Historical wire notes in that README include Phoenix/`underwriter=2`, profiles 0–5, `triggerPrice` ×1e9, `marketPrice` ×1e6, and µUSD sizes. Current official docs fetched here do **not** restate those encodings. Treat them as historical until verified against current official Imperial docs. No adapter source was copied.

## Unavailable or retired

- Guessed paths `/trade/markets.md`, `/trade/prices.md`, `/trade/order-types.md` return not-found bodies.
- Full endpoint field schemas live on the documented API reference/OpenAPI URLs, which this research did not call.
- Terms still cite older `imperial.space` documentation hosts; `docs.imperial.space` redirected to `docs.imperial.trade` on this fetch.

## Independent verification — bebek22-jpg, IMP-01 activation 2026-12-26

Activated for bebek22-jpg in issue #764 (activation comment 8099863454, 2026-12-26T18:10:50Z). This section is an independent re-fetch and re-check of the catalogue above, done after activation. It is independent interface research; no affiliation or partnership with Imperial is claimed. No live Imperial API calls were made: the documented REST base, reference, and OpenAPI URLs were recorded from the docs and left unprobed, exactly as above. No keys, wallets, signing, trading, or deployment were involved.  <!-- pragma: allowlist secret -->

### Method, tool versions, exact commands

- Fetched 2026-12-26T18:23:45Z–18:26Z (UTC) with curl 8.5.0; hashes with sha256sum (GNU coreutils); text checks with grep; Python 3.12.3 / git 2.43.0; the repository replay/test commands were executed afterwards and passed (see pass/fail/not-run).  <!-- pragma: allowlist secret -->
- Per URL: `curl -sL -o <file> -w "%{http_code} %{size_download} %{url_effective}" --max-time 60 <url>`, then `sha256sum <file>` and `grep -c "Page Not Found" <file>`.  <!-- pragma: allowlist secret -->

### Re-fetch log: the 17 URLs pinned above

Every byte count and SHA-256 below is identical to the 2026-12-26 pin in the fetch log above. The catalogue above therefore still describes the docs as published at re-fetch time; no row needed correction.  <!-- pragma: allowlist secret -->

| URL | HTTP | Bytes | SHA-256 | Match vs pin above |
| --- | ---: | ---: | --- | --- |
| https://docs.imperial.trade/ | 200 | 408312 | f61b414c12ecad3644fa690fe502d82c960021c8fc2657588c0bd3d052055574 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/llms.txt | 200 | 3569 | 05cdb56e82c5f7fd9ab8ea3bc4ec641ad76c9acdf81db9dec38c7803c6e7e996 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/api.md | 200 | 2524 | d933b8ed1a43867f10f15297723f8f1b011430c1733e09090f4c569243b9ba77 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/api | 200 | 398514 | 74a91d964a77e6136543cf4a8f768515467ab2e427727338f7504b6df59f13d9 | bytes identical; HTML hash now recorded |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/llms-full.txt | 200 | 103418 | ebddbc92052505c69bc4000227b91651f52d8c6acefd8e9df350e420803e329a | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/sitemap.md | 200 | 3569 | 05cdb56e82c5f7fd9ab8ea3bc4ec641ad76c9acdf81db9dec38c7803c6e7e996 | identical, same bytes as llms.txt |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/markets.md | 200 | 2686 | d6c53dc2d4f8ca5c6d41b4f382323f5e436397e6d500d163be7daa3d1bad2392 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/prices.md | 200 | 2075 | c783ae2a69f5b832b7a05f072cf5a4471605e161f3e1b54db20d8d5d4950dbd1 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/imperial/fees.md | 200 | 2705 | 18082b60afa4c4450079dd4071562644553e384fa45287b1e76e3d89347b9bc0 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/funding-rates.md | 200 | 1634 | 194d0f2dd4476acbc87c257b02b18f4f4abf6fb3845fb89c67021be99515b6e0 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/halts.md | 200 | 1631 | 176f9e3c4ca73f72f4a2f17105077d6428dfd5462f73140c592b5887620597b1 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/order-types.md | 200 | 3718 | cebc8b675017dc4159c154855d96da148f540dc7ea5eb1f9a465f5d8ccb1d148 | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/developers/builder-codes.md | 200 | 1620 | 450da4c7719557baf1f4c7e1143be9745d1fbcf8e215f532cc96d2ff4bb1a9bc | identical |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/markets.md | 200 | 2139 | a4f5e38008bb68d7ce0154e5ddf0fe979d0b34227504abb03308f6d58857530c | identical, body Page Not Found |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/prices.md | 200 | 2174 | 2529b2a2692ff0a927218635cedf0e3426665c102bb3c43792ff911d54196b16 | identical, body Page Not Found |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trade/order-types.md | 200 | 2162 | a06408fc4c874271f49430c4b2b3974d27183d6bf49d16de9dc7fc6f741dabc4 | identical, body Page Not Found |  <!-- pragma: allowlist secret -->
| https://docs.imperial.space/ | 200 after redirect to https://docs.imperial.trade/ | 408312 | f61b414c12ecad3644fa690fe502d82c960021c8fc2657588c0bd3d052055574 | identical to landing |  <!-- pragma: allowlist secret -->

Source date re-confirmed in the landing HTML: `Last updated` value `2026-12-04T20:18:22.460Z`.  <!-- pragma: allowlist secret -->

### Completeness: remaining pages in the llms.txt index

The index lists 22 documentation pages. The 14 not pinned above were also fetched (2026-12-26T18:25:59Z); all returned HTTP 200 with no Page Not Found body, so no further unavailable-but-200 pages were found in the index.  <!-- pragma: allowlist secret -->

| URL | HTTP | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| https://docs.imperial.trade/welcome.md | 200 | 2366 | aa04e4f9e9284c886dfbc700fc673d6376cdfc61a2ec2d9efb72c6381503cf21 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/imperial/liquidity.md | 200 | 2759 | ded820082e4ce6b9f48b8fcec477ddac0cd6f4542213a9198f150c54c84a99e8 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/imperial/security-of-funds.md | 200 | 2554 | ea1f622767d6d088957d082217e7bf6aa2ab8e1d27ceaa40f99a89622e0e7697 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/imperial/points-and-referrals.md | 200 | 6080 | 2b6c23bd8783d5b74288878096566f146c97eb0cf6fdea5b8398f847f6d77a8d |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/your-first-trade.md | 200 | 2192 | 70ea7a0994cd2df21f63e7b6b5a4aced411df99fd34ab98e9a4af6908426e3a2 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/deposits-and-withdrawals.md | 200 | 2024 | bde8b3fe62f7f077bb101c4d344b50efbcb40c9851726fac212d58f499295415 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/trading/slippage-and-price-protection.md | 200 | 2845 | 5ea519ad5955007aa8877adc3de070eea5c09ec1b92fd7c761761b0a57cd69b2 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/margin-and-leverage.md | 200 | 4611 | fd51bfa80830dfda6b30f8fc303178bf4b5d3c86eddba12e0ad6456fe188c8ef |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/portfolio-margin.md | 200 | 3506 | 8d6527fda1bc2cdd6e24e0b13c067adff1f4544d0413b645349a11833d62cbe3 |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/margin-and-risk/liquidation.md | 200 | 12915 | da1cdce8a2dfe598b59643ff76eef86ddb1e87639a6e4c563967864dd7f7296d |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/legal/common-questions.md | 200 | 3515 | 14beec3544118a106f055baf01a75ddca304eade90b6cfb253cebe04f164a78d |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/legal/glossary.md | 200 | 6984 | 9c7a330d7a055c346f99a4129443584b75006a3c76763d14a6f6a958a4d0ca7e |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/legal/terms-of-service.md | 200 | 31787 | b7a0019a32b08247f42c09b90becb2e9d3ef4bc01ef23e90889848b2c59aa81b |  <!-- pragma: allowlist secret -->
| https://docs.imperial.trade/legal/privacy-policy.md | 200 | 9407 | 9c882c49aa439ecb46c4d2650e83bc3fafec15ba0fe32bc7962a4fd201adaefd |  <!-- pragma: allowlist secret -->

### Matrix re-check against the fetched text

- Interfaces: the API page names the REST base, reference, and OpenAPI URLs and describes `GET /armada/quote` (estimate, not firm; `servedAtMs`, `quote.bookAgeMs`, `quoteId`, `expiresAtMs`, 20-second expiry) and rate limits (600/minute, bursts to 120, per wallet signed-in else per IP). Markets, halts, and builder pages name `GET /api/v1/armada/markets` (live list with leverage/`marginTiers`), `GET /api/v1/armada/halt?asset=BTC`, and `GET /trade-preview?...&builderCode=CODE` (`builderFeeUsd`, `builderFeeBps`) as catalogued above. `GET /api/v1/armada/orderbook?asset=BTC` and `GET /api/v1/armada/fills` (last-24h fill quality) appear in the full-text export, consistent with the matrix. No field types, integer wire scales, or nullable-field schemas are published on these pages; a grep for null/nullable over the full-text export returns nothing, so nullable stays unknown except the implied-optional halt `since`.  <!-- pragma: allowlist secret -->
- Semantics: 1 bp (0.01%) trading fee on open and close, no platform fee/maker-taker split/spread markup; builder fee up to 0.10% (10 bps) per fill, never on liquidations; funding positive = longs pay shorts, accrues every second, charged on entry notional in USD, worked example $20,000 at +0.001%/hour for 24 hours = $4.80; three prices (fill, mark, Pyth verification, verification never refuses a trade). All match the semantics section above.  <!-- pragma: allowlist secret -->
- Unavailable despite HTTP 200: the three guessed `/trade/*.md` paths still return Page Not Found bodies at HTTP 200, byte-identical to the pins above. Status alone is still not availability.  <!-- pragma: allowlist secret -->
- Historical adapter encodings: still unverified. In the current full-text export, `triggerPrice` and `underwriter` do not appear at all; `marketPrice` appears only as a named field in the slippage page ("never worse than your slippage limit from `marketPrice`"), with no ×1e6 (or any) integer encoding restated; Phoenix appears only as a compared venue in the liquidity page, not as an adapter encoding. The historical notes above therefore remain marked unverified.  <!-- pragma: allowlist secret -->

### Pass / fail / not-run

| Check | Result |
| --- | --- |
| Re-fetch of the 17 pinned URLs, byte count + SHA-256 vs pins above | pass — 17/17 identical (HTML API page: bytes identical, hash now recorded) |  <!-- pragma: allowlist secret -->
| Fetch of the remaining 14 index pages, availability incl. Page Not Found body check | pass — 14/14 HTTP 200, none not-found |  <!-- pragma: allowlist secret -->
| Unavailable-but-200 pages recorded | pass — three `/trade/*.md` paths, re-confirmed |  <!-- pragma: allowlist secret -->
| Historical encodings marked unverified unless restated | pass — none restated; `marketPrice` named without encoding |  <!-- pragma: allowlist secret -->
| `python3 research/imperial-crust/python/replay.py` | pass — exit 0, `mcp_evidence_status ok`, `evidence_sha256 137359aa8fb597812c6cec1612c8f05b52a65b4a92607fc80bd33d8a5d576ba2` (run 2026-12-26T18:35Z, Python 3.12.3, git 2.43.0) |
| `python3 research/imperial-crust/python/replay.py --check` | pass — exit 0, `replay check ok`, same `evidence_sha256` |
| `python3 research/imperial-crust/tests/test_imp.py -v` | pass — exit 0, 5 tests ran, `OK` |
| Live Imperial API / OpenAPI / reference probing | not-run — prohibited by the lane; URLs recorded only |

### Limitations

- This verifies the published documentation as fetched at the timestamps above, from one network vantage point. GitBook HTML can vary by client; the markdown pins are the stable reference, and the one HTML hash recorded here may differ for other clients.  <!-- pragma: allowlist secret -->
- Endpoint field schemas, types, units on the wire, and nullability are not published on the narrative docs pages and were not probed; the matrix records them as unknown rather than inferred.
- The replay/test commands from the issue were run after the initial submission (2026-12-26T18:35Z, Python 3.12.3) and all passed; see the pass/fail/not-run table. The regenerated `showcase/evidence.json` differed only in `latency_ns` timing values, so it was not committed.
- Docs can change after the fetch timestamps; hashes pin the fetched bytes, not future content.

### AI disclosure

Prepared with AI assistance (Muse). The AI drafted this section and ran the documented fetch/hash/grep commands; the fetched bytes, hashes, and quoted semantics were checked against the official docs text itself, and every hash above is reproducible with the commands given. No live API, keys, wallets, signing, or trading were used.

Signed-off-by: bebek22-jpg
