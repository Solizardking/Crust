# PO-GP-02: Market-session and asset-class glossary

Traceable, nonfinancial glossary comparing how four official providers - Alpaca, Massive, Nasdaq and NYSE Arca - use instrument, market-session and asset-class terms in their own public documentation. Every definition below comes from a page fetched on 2026-12-31; exact URLs, page revision/date where the page states one, and short verbatim excerpts are recorded per entry in `glossary.json`, `manifest.json` and `sources/`.

Local path note: this directory is `po-gp-02/` in the working tree and mirrors the eventual repository path `research/po-gp-02-market-session-glossary/`.

## Findings first: what transfers across providers, and what does not

This is the original contribution of this slot: not a citation table of definitions (that is the neighbouring PO-GP-05 shape), but a cross-provider transfer analysis — for each apparent divergence, whether the meaning survives moving between providers once provider role, instrument, venue/service, session, timezone and effective status are separated. After that reclassification (see Divergences D1-D10), **none of the 10 divergences is a genuine conflict**: 2 are naming differences and 8 are scope differences, with specific sub-claims marked unresolved where the excerpt corpus does not carry the reconciling fact.

Meanings that **do transfer** across the four providers (US equities, Eastern Time):

- The three daytime clock windows: 4:00-9:30 a.m., 9:30 a.m.-4:00 p.m., 4:00-8:00 p.m. ET appear in all four providers' documentation. Only the names differ (D2).
- The overnight window ends at 4:00 a.m. ET where stated (Alpaca, Massive, NYSE Arca).
- Sunday-evening overnight activity is attributed to Monday's trading/trade date (Alpaca, Massive, NYSE Arca) — the principle transfers, the boundary hour does not (D5).
- NMS-security eligibility as the overnight/extended-hours scope unit (Alpaca and NYSE Arca both scope by it).
- A halt means trading in a security is stopped; that core transfers, triggers and resumption do not (D8).

Meanings that **do not transfer**:

- Session names: Pre-Market/Regular/After-Hours vs Early/Core/Late vs Post-Market Hours for identical windows (D2). Code keyed on names will not port.
- Overnight start: 8:00 PM ET at Alpaca's ATS-facilitated session vs 9:00 PM ET for the NYSE Arca exchange session and Massive's boundary (D1) — different venue/service, not a disagreement about one session.
- Whether "extended hours" includes overnight (D4), and the 4:15 PM close, which is product-qualified, not the regular equity close (D3).
- Asset-class enumerations: Nasdaq's broad glossary categories, Massive's five-value type enum, Alpaca's asset_class values, and NYSE Arca's NMS-eligibility scope share no common enumeration (D6); the bare word "class" is unsafe (D7).
- Options session boundaries, which differ from equity boundaries (D9), and crypto, which sits outside the equity session model in the two providers that define it here (D10). Alpaca's crypto terms describe Alpaca's offering; they are not generalised to all crypto.

Corpus label: this is a **US-equity-centered corpus** (two US equity venues/rulebooks, one US broker, one US market-data vendor) with selected options and crypto comparisons where those providers document them. It is not a survey of futures, non-US venues, or crypto-native venues, and no finding above should be read as covering them.

### The three categories in plain language

- **Market-session terms** say *when* trading happens. Plainly: a session is a named stretch of the clock with its own rules. Terms stop being interchangeable when the same clock window carries different names, or the same name covers different hours — example: Alpaca's overnight quote "8:00 PM - 4:00 AM ET (technically occurs on the evening before the trade date)" versus NYSE Arca's "overnight trading session from 9:00 p.m. to 4:00 a.m. Eastern Time". Same word, different venue/service, different start.
- **Instrument terms** say *what* is being traded or referenced. Plainly: an instrument is the tradable thing or a contract referencing one. Terms stop being interchangeable when one provider defines by contract structure and another only by platform attributes — example: Nasdaq's underlying asset, "The security or property or loan agreement that an option gives the option holder the right to buy or to sell.", versus Alpaca's attribute wording, "The underlying equity has listed options available on the platform." One is a legal-style definition, the other says what the platform lists.
- **Asset-class terms** say *which bucket* a thing is sorted into. Plainly: an asset class is a sorting category, and each provider sorts differently. Terms stop being interchangeable when the buckets themselves differ — example: Nasdaq's "Categories of assets, such as stocks, bonds, real estate, and foreign securities." versus Massive's closed enum, "Enum values: crypto, fx, indices, options, stocks". Real estate exists in one taxonomy and cannot exist in the other.

## Scope and non-claims

- Nonfinancial terminology only. No prices, no trading, no market execution, no oracle implementation, no investment, legal or tax advice.
- Definitions are provider-specific. Where providers use the same word differently, the divergence is shown side by side and not smoothed over (see Divergences).
- 'Not defined' means no definition was found in the pages fetched for that provider on 2026-12-31 (listed in `sources/checked-<provider>.md`). It does not claim the provider defines the term nowhere else, and no meaning has been inferred to fill the gap.
- Pages change. Retrieval-date pinning (2026-12-31) plus the page revision/date each page states is the only version guarantee; re-fetch before relying on any entry.
- Session times are as stated by each provider (Eastern Time where stated) and describe that provider's/venue's schedule, not a universal market schedule.
- Corpus is US-equity-centered with selected options/crypto comparisons (see Findings). One provider's crypto terms (Alpaca's, Massive's) describe that provider's offering/taxonomy only and are not generalised to all crypto.
- Evidence level: quotes are verbatim from `sources/` excerpts and are the traceable evidence. Summaries paraphrase the fetched page and can carry context beyond the short quote; where a divergence reclassification depends on a fact the excerpt corpus does not contain, it is marked unresolved rather than asserted.
- Independent review is **pending**: no independent reviewer has replayed this package yet. That status changes only when a reviewer re-runs the offline command under Verification against the final submitted commit and reports the expected counts.
- Short quoted excerpts are reproduced for traceability/fair use; full pages are not reproduced. Link markup from fetched text is stripped, wording unchanged.

## Method

17 bounded terms x 4 providers = 68 entries: 49 defined, 19 not defined in the fetched pages. Each defined entry is labelled by kind: `formal` (explicit definition), `operational` (defined by schedule/attribute/behaviour), `taxonomy` (defined by enumeration/field values), `by-reference` (defined only via another document), or `scope` (term used to scope a document). `check_glossary.py` verifies offline that every quote is a substring of its excerpt file and every excerpt checksum in `manifest.json` matches.

## Glossary

### Market-session terms

#### Overnight session (`overnight-session`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | 8:00 PM-4:00 AM ET, on the evening before the trade date (ATS-facilitated 24/5 session). | "8:00 PM - 4:00 AM ET (technically occurs on the evening before the trade date)" | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | defined / operational | Overnight 21:00-04:00 ET, Sunday to Thursday nights, from 6 December 2026. | "\| Overnight \| 21:00 to 04:00, Sunday to Thursday nights, from 6 December 2026 \|" | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / by-reference | Rule 4120 does not state night hours itself: 'Night Session' has the meaning in Equity 1, Section 1(a)(19). No hours are given in the fetched excerpt. | "“Night Session” shall have the same meaning as defined in Rule Equity 1, Section 1(a)(19)." | [Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions)](https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/) (retrieved 2026-12-31; Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27) |
| NYSE Arca | defined / formal | Overnight Trading Session 9:00 p.m.-4:00 a.m. ET, from Sunday 6 Dec 2026; one-hour pause 8:00-9:00 p.m. before it. | "overnight trading session from 9:00 p.m. to 4:00 a.m. Eastern Time" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Pre-market / early session (`pre-market-session`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | Pre-Market Session 4:00 AM-9:30 AM ET. | "Pre-Market Session:** 4:00 AM – 9:30 AM ET" | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | defined / operational | Pre-market 04:00-09:30 ET. | "\| Pre-market \| 04:00 to 09:30 \|" | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / formal | Pre-Market Hours: sub-session of the Day Session beginning 4:00 a.m. and continuing until 9:30 a.m. | "begins at 4:00 a.m. and continues until 9:30 a.m." | [Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions)](https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/) (retrieved 2026-12-31; Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27) |
| NYSE Arca | defined / formal | Called the Early Trading Session, 4:00-9:30 a.m. ET (not 'pre-market'). | "the Early Trading Session (4:00 to 9:30 a.m. ET)" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Regular / core session (`regular-session`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | Regular Market Session 9:30 AM-4:00 PM ET. | "Regular Market Session:** 9:30 AM - 4:00 PM ET" | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | defined / operational | Regular hours 09:30-16:00 ET (13:00 end on an early-close day). | "\| Regular hours \| 09:30 to 16:00 \|" | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / formal | Regular Market Hours: sub-session of the Day Session operating 9:30 a.m. until 4:00 p.m. or 4:15 p.m. on Business Days. 'Regular Trading Hours' is separately defined by reference to the Nasdaq UTP Plan. | "from 9:30 a.m. until 4:00 p.m. or4:15 p.m." | [Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions)](https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/) (retrieved 2026-12-31; Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27) |
| NYSE Arca | defined / formal | Called the Core Trading Session, 9:30 a.m.-4:00 p.m. ET (not 'regular'). | "the Core Trading Session (9:30 a.m. to 4:00 p.m. ET)" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### After-hours / late / post-market session (`after-hours-session`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | After-Hours Session 4:00 PM-8:00 PM ET; the same page also uses 'post-market' for this slot. | "After-Hours Session:** 4:00 PM - 8:00 PM ET" | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | defined / operational | After-hours 16:00-20:00 ET (13:00-17:00 on an early-close day). | "\| After-hours \| 16:00 to 20:00 \|" | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / formal | Post-Market Hours (not 'after-hours'): sub-session beginning 4:00 p.m. or 4:15 p.m. and continuing until 8:00 p.m. on Business Days. | "begins at 4:00 p.m. or 4:15 p.m., and continues until 8:00 p.m." | [Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions)](https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/) (retrieved 2026-12-31; Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27) |
| NYSE Arca | defined / formal | Called the Late Trading Session, 4:00-8:00 p.m. ET (not 'after-hours' or 'post-market'). | "the Late Trading Session (4:00 to 8:00 p.m. ET)" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Extended hours (`extended-hours`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | Extended hours covers pre-market, post-market, and overnight if enabled (fractional-order attribute wording). | "extended hours sessions (pre-market, post-market, and overnight if enabled)" | [Get Assets](https://docs.alpaca.markets/us/reference/get-v2-assets-1) (retrieved 2026-12-31; Updated: 2026-12-02T13:38:21.000Z (stated on page)) |
| Massive | defined / operational | Market status distinguishes open/closed from operating in pre-market/after-hours sessions; the overnight flag is separate (9:00 PM-4:00 AM ET). | "operating in pre-market/after-hours sessions" | [Market Status \| Indices REST API](https://massive.com/docs/rest/indices/market-operations/market-status) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nasdaq.md](sources/checked-nasdaq.md) |
| NYSE Arca | defined / formal | Extended Hours Trading is defined as trading during the Overnight, Early and Late Trading Sessions (Core excluded). | "trading during the Overnight Trading Session, the Early Trading Session, and the Late Trading Session" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Trading day / trade date (`trading-day`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | The overnight session marks the beginning of a new trading day; an evening trade is assigned the next trade date. | "The overnight session marks the beginning of a new trading day." | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | defined / operational | From 6 Dec 2026 a trading day is named for the date it ends, so the Sunday 21:00 overnight session belongs to Monday. | "a trading day is named for the date it ends" | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nasdaq.md](sources/checked-nasdaq.md) |
| NYSE Arca | defined / operational | First trading day of the week operates 9 p.m. ET Sunday until 8 p.m. ET Monday; trades 9 p.m.-midnight carry the following calendar day's trade date. | "first trading day of the week will operate from 9 p.m. ET Sunday until 8 p.m. ET Monday" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Trading halt (`trading-halt`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | An overnight-tradable asset can be flagged currently halted/blocked for overnight sessions (risk, corporate action, compliance, or venue constraints). | "currently halted/blocked for overnight sessions" | [Get Assets](https://docs.alpaca.markets/us/reference/get-v2-assets-1) (retrieved 2026-12-31; Updated: 2026-12-02T13:38:21.000Z (stated on page)) |
| Massive | defined / operational | Example halt: a stock with a split taking effect the next morning is halted for the night (corporate-action halt). | "A stock with a split taking effect the next morning is halted for the night." | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / formal | Glossary: trading of a stock, bond, option or futures contract stopped by an exchange while news is being broadcast about the security. | "When trading of a stock, bond, option or futures contract is stopped by an exchange" | [Trading halt Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/t/trading-halt) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | defined / operational | Regulatory Halt: primary listing exchange has authority, but not the obligation, to announce one; a separate Corporate Action Halt covers nine listed categories. Overnight halts do not resume during the overnight session. | "authority, but not the obligation, to announce a Regulatory Halt" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

### Instrument terms

#### Option (`option`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-alpaca.md](sources/checked-alpaca.md) |
| Massive | defined / operational | Options are an asset-class type; options snapshots use early (7:30-9:30 AM ET), regular (9:30 AM-4:00 PM ET, 4:15 PM for some products) and late (to 5:00 PM ET) sessions - different boundaries from equities. | "For options snapshots, the early, regular and late trading changes use these sessions" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / taxonomy | Under 'Class' (derivative sense), options are grouped by type - put or call - with the same underlying security. | "options of the same type-put or call-with the same underlying security" | [Class Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/c/class) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Derivative (`derivative`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-alpaca.md](sources/checked-alpaca.md) |
| Massive | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-massive.md](sources/checked-massive.md) |
| Nasdaq | defined / formal | A financial contract whose value is based on, or derived from, a traditional security, an asset such as a commodity, or a market index. | "A financial contract whose value is based on, or "derived" from," | [Derivative Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/b/derivative) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Underlying asset / underlying equity (`underlying-asset`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | 'Underlying equity' is the equity that has listed options available on the platform (has_options attribute). | "The underlying equity has listed options available on the platform." | [Get Assets](https://docs.alpaca.markets/us/reference/get-v2-assets-1) (retrieved 2026-12-31; Updated: 2026-12-02T13:38:21.000Z (stated on page)) |
| Massive | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-massive.md](sources/checked-massive.md) |
| Nasdaq | defined / formal | The security, property or loan agreement that an option gives the holder the right to buy or sell. | "The security or property or loan agreement that an option gives the option holder the right to buy or to sell." | [Underlying asset Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/u/underlying-asset) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Security (incl. NMS security) (`security`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / operational | All National Market System (NMS) securities are available overnight; OTC securities are stated not to be part of the NMS. Separately, cryptocurrencies are stated not to be securities. | "All National Market System (NMS) securities are available for trading during the overnight session." | [24/5 Trading](https://docs.alpaca.markets/us/docs/245-trading.md) (retrieved 2026-12-31; updatedAt: 2026-11-24T21:44:25.000Z (stated on page)) |
| Massive | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-massive.md](sources/checked-massive.md) |
| Nasdaq | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nasdaq.md](sources/checked-nasdaq.md) |
| NYSE Arca | defined / operational | All NMS securities are eligible to trade in Extended Hours Trading, including common stocks, ADRs and ETPs. | "All National Market System (“NMS”) securities will be eligible to trade" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Exchange-traded product / ETF (`etp-etf`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-alpaca.md](sources/checked-alpaca.md) |
| Massive | defined / taxonomy | Extended-hours coverage is stated for the asset classes US stocks and ETFs. | "Asset classes: US stocks and ETFs." | [Does Massive offer pre-market and after-hours data?](https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / operational | Rule 4120 uses Exchange-Traded Product (ETP) and Derivative Securities Product, the latter defined as a series including Exchange Traded Fund Shares and Index Fund Shares. | "Exchange-Traded Product (“ETP”)" | [Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions)](https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/) (retrieved 2026-12-31; Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27) |
| NYSE Arca | defined / taxonomy | ETPs are listed among eligible NMS securities alongside common stocks and ADRs. | "and exchangetraded products (“ETPs”)" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

### Asset-class terms

#### Asset class (`asset-class`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / taxonomy | Assets are sorted by asset class, exchange and symbol; the default asset_class is us_equity, with values such as us_index and crypto used as filters. | "Assets are sorted by asset class, exchange and symbol." | [Get Assets](https://docs.alpaca.markets/us/reference/get-v2-assets-1) (retrieved 2026-12-31; Updated: 2026-12-02T13:38:21.000Z (stated on page)) |
| Massive | defined / taxonomy | The snapshot 'type' field is the asset class for the ticker, with enum values crypto, fx, indices, options, stocks. | "Enum values: crypto, fx, indices, options, stocks" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / formal | Asset classes are categories of assets, such as stocks, bonds, real estate, and foreign securities. Note Nasdaq's separate 'Class' entry also means, for derivatives, options of the same type with the same underlying security. | "Categories of assets, such as stocks, bonds, real estate, and foreign securities." | [Asset classes Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/a/asset-classes) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Equity / stock (`equity-stock`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / taxonomy | The default /v2/assets list is US equities (asset_class us_equity). | "you’ll receive a list of US equities." | [Working with /assets](https://docs.alpaca.markets/us/docs/working-with-assets.md) (retrieved 2026-12-31; updatedAt: 2026-08-18T22:29:46.000Z (stated on page)) |
| Massive | defined / taxonomy | Stocks are one asset-class type; ticker examples use no prefix for stocks, unlike options/forex/crypto/indices. | "for example NVDA for stocks" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / taxonomy | Domestic equity is given as an example category of assets under 'Class' (general sense), alongside fixed income. | "category of assets such as: domestic equity, fixed income," | [Class Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/c/class) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | defined / scope | Memo scope is equities: all NMS securities eligible, including U.S. exchange-listed common stocks, ADRs and ETPs. | "EXTENDED HOURS TRADING FOR EQUITIES" | [Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities](https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf) (retrieved 2026-12-31; NYSE Arca RM-26-08, November 10, 2026 (stated on document)) |

#### Cryptocurrency / crypto (`cryptocurrency`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / taxonomy | Crypto is an asset class value (class = crypto); crypto trading is offered 24 hours every day, unlike the weekday equity sessions. | "has `class = crypto` and `tradable = true`" | [Crypto Trading](https://docs.alpaca.markets/us/docs/crypto-trading-1.md) (retrieved 2026-12-31; updatedAt: 2026-11-17T21:24:06.000Z (stated on page)) |
| Massive | defined / taxonomy | Crypto is an asset-class type with X: ticker prefix (e.g. X:BTCUSD). | "X:BTCUSD for crypto" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nasdaq.md](sources/checked-nasdaq.md) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Forex / FX (`forex`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-alpaca.md](sources/checked-alpaca.md) |
| Massive | defined / taxonomy | Forex is the 'fx' asset-class type with C: ticker prefix (e.g. C:EURUSD); market status reports fx separately from crypto. | "C:EURUSD for forex" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nasdaq.md](sources/checked-nasdaq.md) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

#### Index / indices (`index`)

| Provider | Status / kind | Summary | Verbatim excerpt | Source |
| --- | --- | --- | --- | --- |
| Alpaca | defined / taxonomy | Index assets use asset_class=us_index and the INDEX exchange filter. | "`INDEX` requires `asset_class=us_index`" | [Get Assets](https://docs.alpaca.markets/us/reference/get-v2-assets-1) (retrieved 2026-12-31; Updated: 2026-12-02T13:38:21.000Z (stated on page)) |
| Massive | defined / taxonomy | Indices are an asset-class type with I: ticker prefix (e.g. I:SPX); indices snapshots use a 'regular_trading' market_status value that stocks do not. | "I:SPX for indices" | [Unified Snapshot \| Crypto REST API](https://massive.com/docs/rest/crypto/snapshots/unified-snapshot) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| Nasdaq | defined / taxonomy | A market index is one of the things a derivative's value can be based on (glossary example, not a standalone index definition). | "an asset (such as a commodity), or a market index" | [Derivative Definition \| Nasdaq Glossary](https://www.nasdaq.com/glossary/b/derivative) (retrieved 2026-12-31; unversioned (no revision/date stated on fetched page)) |
| NYSE Arca | not defined | Not defined in the pages fetched for this provider. | - | [sources/checked-nyse-arca.md](sources/checked-nyse-arca.md) |

## Divergences found, reclassified

Each divergence is separated by provider role, instrument, venue/service, session, timezone and effective status, then labelled **naming difference**, **scope difference**, **genuine conflict**, or **unresolved**. Result: 0 genuine conflicts, 2 naming differences, 8 scope differences. Sub-claims the excerpt corpus cannot support are marked unresolved inside the item; no new quotes were introduced for this reclassification.

### D1. Overnight start time — scope difference

Alpaca (broker, ATS-facilitated 24/5 service, US equities, ET) starts overnight at 8:00 PM; NYSE Arca (exchange, Overnight Trading Session, equities, ET, effective 6 Dec 2026 per RM-26-08) and Massive (data vendor boundary, ET, from 6 December 2026) start at 9:00 PM, after an 8:00-9:00 PM pause. These are different venue/service sessions sharing a name, so the 8 PM vs 9 PM gap is a scope difference, not a blanket disagreement about one session; Alpaca's page is the one that distinguishes its ATS session from exchange sessions. Unresolved at excerpt level: the excerpt corpus does not contain Alpaca's reconciliation wording, and Nasdaq's "Night Session" is by-reference only in the fetched Rule 4120 text (fetched copy crawled 2026-11-27, before the 6 Dec 2026 overnight changes), so Nasdaq's effective overnight hours are unresolved here. Transfer rule: "overnight" transfers as a concept; its start hour does not transfer between an ATS service and an exchange session.

### D2. Session names for the same clock windows — naming difference

Same instrument (US equities), same timezone (ET), same windows (4:00-9:30 AM, 9:30 AM-4:00 PM, 4:00-8:00 PM), different names: Pre-Market/Regular/After-Hours (Alpaca broker docs, Massive vendor), Early/Core/Late Trading Session (NYSE Arca exchange memo), Pre-Market/Regular/Post-Market Hours (Nasdaq rulebook). Effective status: all current as retrieved 2026-12-31; Nasdaq rule text adopted 2006/amended 2020. Transfer rule: clock windows transfer; names do not. Code keyed on names will not port.

### D3. Regular-session end 4:00 vs 4:15 PM — scope difference

The 4:15 PM end is product-qualified, not the regular equity close: Massive's options regular session ends 4:15 PM ET for some products, and Nasdaq's Regular Market Hours text reads "from 9:30 a.m. until 4:00 p.m. or4:15 p.m." — the named option classes behind Nasdaq's 4:15 are not in the excerpt corpus, so that qualifier is unresolved at excerpt level and is not asserted from the quote alone. Alpaca and NYSE Arca state a 4:00 PM regular/core equity close. Roles: exchange rulebook (Nasdaq), vendor options snapshot (Massive), broker/exchange equity schedules. Transfer rule: "regular close" needs an instrument/product qualifier before it transfers.

### D4. Extended-hours scope — scope difference

NYSE Arca (exchange, formal definition) defines Extended Hours Trading as Overnight + Early + Late, Core excluded. Alpaca (broker, attribute wording) lists "extended hours sessions (pre-market, post-market, and overnight if enabled)" — overnight conditional. Massive (vendor API) wording in the excerpt is "operating in pre-market/after-hours sessions"; whether its overnight flag is separate is summary-level context, unresolved at excerpt level. Nasdaq: not defined in reviewed pages. Transfer rule: whether "extended hours" includes overnight is provider-specific; do not transfer.

### D5. Trading-day attribution boundary — scope difference

Alpaca, Massive and NYSE Arca all attribute Sunday-evening overnight activity to Monday (principle transfers), but the boundary follows each venue/service overnight start (8:00 PM Alpaca ATS vs 9:00 PM NYSE Arca/Massive), and NYSE Arca's trade-date split at midnight inside the overnight session is summary-level context, unresolved at excerpt level. Nasdaq: not defined in reviewed pages. Timezone ET throughout; effective from 6 Dec 2026 for the exchange/vendor boundaries. Transfer rule: attribution principle transfers; the boundary timestamp does not.

### D6. Asset-class taxonomies — scope difference

Different provider roles produce different taxonomies, none contradicting another on its own scope: Nasdaq glossary (broad categories incl. real estate, foreign securities), Massive vendor type enum (exactly crypto, fx, indices, options, stocks), Alpaca broker asset_class values (us_equity default, us_index, crypto), NYSE Arca exchange memo (no asset-class term; scopes by NMS-security eligibility). Transfer rule: no enumeration transfers; map explicitly per provider.

### D7. Class polysemy — naming difference

Nasdaq's glossary "Class" carries two senses in the excerpts: a category of assets (domestic equity, fixed income) and, for derivatives, options of the same type (put/call) with the same underlying security. Alpaca's `class` field (e.g. class = crypto) is an asset-class field. Same word, different senses by document scope. Transfer rule: bare "class" never transfers without a qualifier.

### D8. Trading-halt triggers and resumption — scope difference

Nasdaq glossary (generic definition): halt framed around news dissemination. NYSE Arca (exchange memo): discretionary Regulatory Halt authority quoted; Corporate Action Halt categories and overnight non-resumption are summary-level context, unresolved at excerpt level. Alpaca (broker): halt as an asset attribute for overnight sessions. Massive (vendor): corporate-action example, a next-morning split halted for the night. Transfer rule: "trading stopped" transfers; trigger sets and resumption rules are venue/service-specific.

### D9. Options sessions vs equity sessions — scope difference

Instrument scope drives the boundary: Massive's options snapshots use early/regular/late sessions distinct from its equity pre-market/after-hours windows (exact options hours are summary-level context; the excerpt quote establishes the separate session set, not the hours). Transfer rule: session boundaries are instrument-dependent, not market-wide constants; never apply equity boundaries to options.

### D10. Crypto outside the equity session model — scope difference

Alpaca (broker) and Massive (vendor) each place crypto in their own taxonomy (Alpaca class = crypto; Massive X: ticker prefix); Alpaca's 24-hour trading and not-securities statements are summary-level context, unresolved at excerpt level. Nasdaq's reviewed glossary/rulebook pages and NYSE Arca's equities memo do not define crypto (outside documented scope, see gap table). Transfer rule: crypto terms here describe Alpaca's and Massive's offerings only; they are not generalised to all crypto, and equity session terms do not transfer to crypto.

## Not-defined gaps, classified (19)

Every not-defined cell is classified as **used-without-definition** (term appears in reviewed pages but is never defined there), **not-found-in-reviewed-pages** (term and aliases absent from the pages checked), or **outside-documented-scope** (the pages checked are scoped so the term would not be defined there, e.g. an equities-only memo for crypto). Counts: used-without-definition 2, not-found-in-reviewed-pages 8, outside-documented-scope 9. Pages checked are listed in full in `sources/checked-<provider>.md`.

| Term | Provider | Gap class | Pages checked (short) | Aliases checked |
| --- | --- | --- | --- | --- |
| `extended-hours` | Nasdaq | not-found-in-reviewed-pages | glossary asset-classes/class/derivative/underlying-asset/trading-halt; Rule 4120 | extended hours, extended-hours trading |
| `trading-day` | Nasdaq | not-found-in-reviewed-pages | glossary asset-classes/class/derivative/underlying-asset/trading-halt; Rule 4120 | trading day, trade date, business day |
| `asset-class` | NYSE Arca | outside-documented-scope | RM-26-08 memo | asset class, asset-class |
| `option` | Alpaca | used-without-definition | 24/5 Trading; Get Assets; Crypto Trading; Working with /assets | option, options, listed options |
| `option` | NYSE Arca | outside-documented-scope | RM-26-08 memo | option, options |
| `derivative` | Alpaca | not-found-in-reviewed-pages | 24/5 Trading; Get Assets; Crypto Trading; Working with /assets | derivative, derivatives |
| `derivative` | Massive | not-found-in-reviewed-pages | pre/after-hours KB; Market Status; Unified Snapshot | derivative, derivatives |
| `derivative` | NYSE Arca | outside-documented-scope | RM-26-08 memo | derivative, derivatives |
| `underlying-asset` | Massive | not-found-in-reviewed-pages | pre/after-hours KB; Market Status; Unified Snapshot | underlying asset, underlying equity, underlying |
| `underlying-asset` | NYSE Arca | outside-documented-scope | RM-26-08 memo | underlying asset, underlying equity, underlying |
| `security` | Massive | not-found-in-reviewed-pages | pre/after-hours KB; Market Status; Unified Snapshot | security, securities, NMS security |
| `security` | Nasdaq | used-without-definition | glossary asset-classes/class/derivative/underlying-asset/trading-halt; Rule 4120 | security, securities, NMS security |
| `etp-etf` | Alpaca | not-found-in-reviewed-pages | 24/5 Trading; Get Assets; Crypto Trading; Working with /assets | ETP, ETF, exchange-traded product, exchange-traded fund |
| `cryptocurrency` | Nasdaq | outside-documented-scope | glossary asset-classes/class/derivative/underlying-asset/trading-halt; Rule 4120 | cryptocurrency, crypto |
| `cryptocurrency` | NYSE Arca | outside-documented-scope | RM-26-08 memo | cryptocurrency, crypto |
| `forex` | Alpaca | outside-documented-scope | 24/5 Trading; Get Assets; Crypto Trading; Working with /assets | forex, FX, foreign exchange |
| `forex` | Nasdaq | outside-documented-scope | glossary asset-classes/class/derivative/underlying-asset/trading-halt; Rule 4120 | forex, FX, foreign exchange |
| `forex` | NYSE Arca | outside-documented-scope | RM-26-08 memo | forex, FX, foreign exchange |
| `index` | NYSE Arca | not-found-in-reviewed-pages | RM-26-08 memo | index, indices |

## Sources fetched (2026-12-31)

| Provider | Page | URL | Page revision/date | Excerpt file |
| --- | --- | --- | --- | --- |
| Alpaca | 24/5 Trading | https://docs.alpaca.markets/us/docs/245-trading.md | updatedAt: 2026-11-24T21:44:25.000Z (stated on page) | [sources/alpaca-245.md](sources/alpaca-245.md) |
| Alpaca | Crypto Trading | https://docs.alpaca.markets/us/docs/crypto-trading-1.md | updatedAt: 2026-11-17T21:24:06.000Z (stated on page) | [sources/alpaca-crypto.md](sources/alpaca-crypto.md) |
| Alpaca | Get Assets | https://docs.alpaca.markets/us/reference/get-v2-assets-1 | Updated: 2026-12-02T13:38:21.000Z (stated on page) | [sources/alpaca-assets.md](sources/alpaca-assets.md) |
| Alpaca | Working with /assets | https://docs.alpaca.markets/us/docs/working-with-assets.md | updatedAt: 2026-08-18T22:29:46.000Z (stated on page) | [sources/alpaca-working-assets.md](sources/alpaca-working-assets.md) |
| Massive | Does Massive offer pre-market and after-hours data? | https://massive.com/knowledge-base/article/does-massive-offer-pre-market-and-after-hours-data | unversioned (no revision/date stated on fetched page) | [sources/massive-kb-sessions.md](sources/massive-kb-sessions.md) |
| Massive | Market Status \| Indices REST API | https://massive.com/docs/rest/indices/market-operations/market-status | unversioned (no revision/date stated on fetched page) | [sources/massive-market-status.md](sources/massive-market-status.md) |
| Massive | Unified Snapshot \| Crypto REST API | https://massive.com/docs/rest/crypto/snapshots/unified-snapshot | unversioned (no revision/date stated on fetched page) | [sources/massive-unified.md](sources/massive-unified.md) |
| NYSE Arca | Regulatory Memo NYSE Arca RM-26-08: Extended Hours Trading for Equities | https://www.nyse.com/publicdocs/nyse/markets/nyse-arca/rule-interpretations/2026/Extended_Hours_Trading_(Arca_Equities)_(11.10.2026).pdf | NYSE Arca RM-26-08, November 10, 2026 (stated on document) | [sources/nyse-arca-memo.md](sources/nyse-arca-memo.md) |
| Nasdaq | Asset classes Definition \| Nasdaq Glossary | https://www.nasdaq.com/glossary/a/asset-classes | unversioned (no revision/date stated on fetched page) | [sources/nasdaq-asset-classes.md](sources/nasdaq-asset-classes.md) |
| Nasdaq | Class Definition \| Nasdaq Glossary | https://www.nasdaq.com/glossary/c/class | unversioned (no revision/date stated on fetched page) | [sources/nasdaq-class.md](sources/nasdaq-class.md) |
| Nasdaq | Derivative Definition \| Nasdaq Glossary | https://www.nasdaq.com/glossary/b/derivative | unversioned (no revision/date stated on fetched page) | [sources/nasdaq-derivative.md](sources/nasdaq-derivative.md) |
| Nasdaq | Nasdaq Equity 4 Equity Trading Rules (Rule 4120 definitions) | https://listingcenter.nasdaq.com/rulebook/Nasdaq/rules/Nasdaq%20Equity%204/block/EQUALS/ | Rule 4120 heading states: Adopted Jan. 13, 2006; amended Nov. 23, 2020 (SR-NASDAQ-2020-079); fetched copy crawled 2026-11-27 | [sources/nasdaq-equity4.md](sources/nasdaq-equity4.md) |
| Nasdaq | Trading halt Definition \| Nasdaq Glossary | https://www.nasdaq.com/glossary/t/trading-halt | unversioned (no revision/date stated on fetched page) | [sources/nasdaq-halt.md](sources/nasdaq-halt.md) |
| Nasdaq | Underlying asset Definition \| Nasdaq Glossary | https://www.nasdaq.com/glossary/u/underlying-asset | unversioned (no revision/date stated on fetched page) | [sources/nasdaq-underlying.md](sources/nasdaq-underlying.md) |

## Files

- `README.md` - this glossary (table form).
- `glossary.json` - machine-readable entries (one per term/provider).
- `manifest.json` - one entry per term/provider with source URL, retrieval date, excerpt file and SHA-256 of the excerpt file (stable field order).
- `sources/` - short excerpt file per fetched page, plus `checked-<provider>.md` listing pages checked for not-defined entries.
- `inventory.json` - separately declared expected inventory (17 terms x 4 providers, expected counts, divergence classifications/references, source trail data) that the checker reconciles everything against.
- `SOURCE-TRAIL.md` - per-page locator, revision/unversioned status, retrieval date, excerpt SHA-256, and what the hash does and does not prove.
- `check_glossary.py` - stdlib-only offline checker; `test_check_glossary.py` - tests incl. negative controls.
- `RESULTS.md` - counts and findings. `VERIFICATION.md` - checker/test output.

## Verification

One offline command (stdlib only, no network; run from any directory, paths resolve relative to the script):

```sh
python3 check_glossary.py && python3 -m unittest test_check_glossary -v
```

Expected: checker prints `OK: 17 terms, 4 providers, 68 entries (49 defined, 19 not defined)` with inventory, README-table, divergence-reference, gap-class and source-trail reconciliation passing; the test suite passes in full, including negative controls (deleted negative cell, duplicated pair, swapped provider, changed source URL, README-only edit, tampered quote/excerpt, missing excerpt) each failing as designed. Independent review is pending until a reviewer replays this against the final submitted commit.

## Disclosure

Prepared with AI assistance for miretti67, with human review before submission. The eventual commit will carry the DCO sign-off used on the contributor's prior accepted Crust PR: `Signed-off-by: miretti67 <319890584+miretti67@users.noreply.github.com>`.
