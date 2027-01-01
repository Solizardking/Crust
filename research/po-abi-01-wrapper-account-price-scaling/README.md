# PO-ABI-01: Exact wrapper account and price-scaling review

Slot `PO-ABI-01` (Solizardking/Crust#1201), Road to Persistent Markets (#1197).
Activated for @beeholde; ledger PR #1206 merged before this work started.
Offline only: no live account queries, no market reconfiguration, no signing,
deployment, spending or payment.

## Pins

| Source | Pin |
|---|---|
| Solizardking/Crust | `8a46e63` (merge of ledger PR #1206) |
| aeyakovenko/percolator-prog `src/v16_program.rs` | `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`, sha256 `d3ba9220c0fd45f9a56209abb022a46706bfc4a5d35aaf1482c4c166b60c0877` |
| aeyakovenko/percolator-match `README.md` | `2b47512e961ee6c4eefae0f5d6f26431e21ca1e8`, sha256 `568be65c6a33f858aaf9da99dcd69df424d58c66d93c497785709784985313cf` |
| Published receipt | Crust #1195 (M14): SOL/USD target 59.615628 → 59.493092 |

## Wrapper account layout (market account)

From `v16_program.rs` layout constants, recomputed field by field in
`verify_po_abi_01.py` (repr(C) offsets in `layout.json`):

- Header: 16 bytes (`MAGIC = 0x5045524356313600` "PERCV16\0", `VERSION = 16`,
  kind byte: market 1, portfolio 2, backing-domain ledger 3, insurance
  ledger 4, closed market 5).
- `WrapperConfigV16`: 448 bytes at offset 16. Authority/mint keys first
  (3×32), then fee/slot u64/u128 lanes, oracle mode/leg flags, and the
  price lanes `mark_ewma_e6`, `oracle_target_price_e6` (u64),
  `oracle_target_publish_time` (i64), 3 oracle leg feeds (3×32),
  `oracle_leg_prices_e6` (3×u64), `oracle_leg_publish_times` (3×i64).
- Market group starts at offset 464 (`HEADER_LEN + WRAPPER_CONFIG_LEN`).
- Per-asset oracle wrapper: 512 bytes = `AssetOracleProfileV16` (424) +
  `AssetControlSequencesV16` (88 = 11×u64 watermarks). The profile mirrors
  the wrapper oracle lanes per asset (mode/legs/invert, `unit_scale`,
  authorities, `max_staleness_secs`, `mark_ewma_e6`,
  `oracle_target_price_e6`, `oracle_target_publish_time`, leg feeds/prices/
  publish times, `asset_admin`, funding marks).
- Both structs recompute to exactly their declared lengths (448 / 424);
  a one-field size shift breaks the total (negative control in the checker).

## Asset index

- Asset 0 is the base asset; assets 1..N are isolated source domains.
- The wrapper bounds `asset_index` by both `config.max_market_slots` and the
  account's dynamic slot capacity; out-of-range indexes are refused before
  any slot bytes are read (`asset_oracle_profile_range`,
  `read_asset_lifecycle`).
- Slot offset is dynamic: `MARKET_GROUP_OFF + dynamic_asset_slot_offset(i)`,
  with the 512-byte oracle wrapper preceding the engine asset slot.
- Matcher ABI cross-check (percolator-match): `asset_index` is u16 in the
  Tag 0 request (bytes 9–11) and each Tag 3 leg (bytes 0–2), echoed as u64
  in the 64-byte response (bytes 56–64). Request/response widths differ;
  the value must round-trip unchanged.

## Integer price scaling

- Stored prices are u64 at 6 decimals (`price_e6`): 1.0 = 1,000,000.
  Admissible range `1..=MAX_ORACLE_PRICE` (10^12 e6 = $1,000,000).
- Feed `(mantissa, exponent)` converts by flooring:
  `price_e6 = floor(mantissa × 10^(exponent+6))`; non-positive mantissa is
  refused. Composites use `price_e12` (12 decimals, floored the same way);
  invariant `price_e12 / 1e6 == price_e6` always holds, and for
  `exponent >= -6`, `price_e12 == price_e6 × 1,000,000` exactly.
- Sub-e6 example from the source comments, recomputed: 0.00041 is 410 at
  e6 (one unit ≈ 24 bps of the leg) and 410,990,000 at e12 for the
  0.00041099 feed value; the e6 floor drops the tail, e12 keeps it.
- Published-receipt cross-check (#1195): 59.615628 → 59,615,628 e6 and
  59.493092 → 59,493,092 e6, both inside the admissible range; e12 values
  are exactly ×1,000,000. A one-exponent shift does not reproduce these
  (negative control).

## Timestamp units

- Publish times are i64 unix **seconds** (`oracle_target_publish_time`,
  `oracle_leg_publish_times`), compared against `now_unix_ts` (i64 seconds).
- Freshness: `0 <= now - publish_time <= max_staleness_secs`; future publish
  times and stale observations are both refused. Slot-based lanes
  (`last_good_oracle_slot`, `mark_ewma_last_slot`, halflife in slots) are
  separate u64 slot counters and must not be mixed with the second-based
  publish times.

## Checker coverage (revision)

`verify_po_abi_01.py` reads the stored `layout.json` and compares every
wrapper-config and asset-oracle-profile field (offset and size) against the
recomputed repr(C) layout; mutating or deleting a stored field fails the
run (negative controls included, and verified against a mutated file).
Source inputs are pinned exactly in the checker (`SOURCE_PINS`,
`SOURCE_SHA256`) and must match `layout.json`. The checker reads the
actual pinned inputs: it fetches `percolator-prog/src/v16_program.rs` and
`percolator-match/README.md` at the exact pinned commits, verifies their
SHA-256, and parses the `WrapperConfigV16` / `AssetOracleProfileV16`
field lists, `HEADER_LEN`, `WRAPPER_CONFIG_LEN`,
`ASSET_ORACLE_PROFILE_LEN`, `ORACLE_LEG_CAP`, `MAX_EXPO_ABS` and the
matcher byte ranges out of those files (a tampered copy fails the hash
check). Set `PO_ABI_01_PROG_SRC` / `PO_ABI_01_MATCH_README` to local
paths to run offline against already-fetched copies. Price admission boundaries
are exercised: zero after flooring refused, 1 e6 and `MAX_ORACLE_PRICE`
admitted, above-max refused, exponents outside `[-18, 18]`
(`MAX_EXPO_ABS`) refused. Matcher ABI values round-trip through actual
packed bytes (`struct.pack_into`/`unpack_from` at the documented offsets),
not offset arithmetic.

## Limits

- Source-level layout/scaling review of the pinned public ABI plus the
  published #1195 receipt values; no account bytes from any live or local
  market were read, and engine-internal slot sizes
  (`MarketGroupV16HeaderAccount`, engine asset slot) are taken as opaque
  `size_of` values from the pinned source, not re-derived here.
- The Crust local fixture itself was not redistributed or re-run; values
  that only exist inside it are reported as not shown rather than inferred.

## Reproduce

```sh
python3 verify_po_abi_01.py   # 67 checks, exits non-zero on any mismatch
sha256sum -c SHA256SUMS
```

AI assistance disclosed: prepared with AI assistance for @beeholde, reviewed
before submission. DCO sign-off on the commit.
