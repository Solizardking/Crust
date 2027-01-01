# Fictional Imperial catalog — English–Indonesian glossary (IMP-GP-03)

Bilingual documentation glossary for the **existing fictional Imperial
catalog product categories** in the Imperial × Crust research showcase,
as scoped in the bounty ledger for IMP-GP-03 (#1133) and clarified by the
maintainer on PR #1150 (2026-12-29). This replaces the earlier general
wallet/UI localization pack, which is **out of scope** for this slot and
has been removed from this deliverable.

Documentation only. No API integration, no trading advice, no live
activity, no accounts, signing, deployment, or funds. "Imperial" here is
the fictional/paper-only catalog used in the showcase; this glossary
claims no affiliation or partnership with any real Imperial product, and
no term below describes a live product, price, or recommendation.

Source pins for every category are in
[`SOURCES-AND-PINS.md`](SOURCES-AND-PINS.md). Machine-readable pairs are
in [`catalog-glossary.en-id.json`](catalog-glossary.en-id.json).

## How to read this glossary

- **EN** = English term as used in the pinned catalog sources.
- **ID (preferred)** = the one Indonesian rendering to use consistently.
- **ID note** = why that rendering, and what to avoid.
- Keep proper names, slot IDs (`IMP-01` … `IMP-GP-03`), schema names, and
  file paths untranslated.

## 1. Catalog product categories (the existing fictional lanes)

| EN category | ID (preferred) | ID note |
| --- | --- | --- |
| documentation and version matrix | matriks dokumentasi dan versi | "matriks" is standard; do not use "tabel versi" alone, the matrix compares versions side by side |
| fictional market-record normalization | normalisasi catatan pasar fiktif | keep "fiktif" — records are synthetic, never live market data |
| fictional fee and funding display | tampilan biaya dan pendanaan fiktif | "funding" in this catalog is a display field, rendered "pendanaan"; do not imply a real funding payment |
| read-only mock catalog | katalog contoh hanya-baca | "mock" = "contoh/tiruan"; preferred "katalog contoh" with "hanya-baca" for read-only |
| schema and evidence lookup | pencarian skema dan bukti | "lookup" = "pencarian/penelusuran"; preferred "pencarian" |
| static paper-only evidence view | tampilan bukti statis di atas kertas | "paper-only" idiom: keep "di atas kertas" and explain once; never "kertas saja" |
| catalog usability documentation | dokumentasi kegunaan katalog | "usability" = "kegunaan/kemudahan penggunaan"; preferred "kegunaan" |
| evidence export format | format ekspor bukti | straightforward; keep "ekspor" |
| localization and glossary | lokalisasi dan glosarium | this slot (IMP-GP-03) itself |
| research showcase | etalase riset | "showcase" = "etalase/pameran"; preferred "etalase riset" |

## 2. Catalog records and fields

| EN term | ID (preferred) | ID note |
| --- | --- | --- |
| catalog | katalog | — |
| product category | kategori produk | — |
| fictional record | catatan fiktif | always keep "fiktif" |
| market record | catatan pasar | in this catalog always fictional; see above |
| record normalization | normalisasi catatan | — |
| schema | skema | — |
| fixture schema | skema fixture | keep "fixture" untranslated (test-data term) |
| freshness | kesegaran data | how recent the bundled fixture is; not live freshness |
| field | kolom / field | "kolom" in prose, keep `field` in code/schema names |
| nullable field | kolom yang boleh kosong | avoid literal "nullable" in Indonesian prose |
| unit | satuan | — |
| source date | tanggal sumber | — |
| unavailable route | rute yang tidak tersedia | documented route that cannot be used |
| retired route | rute yang sudah dihentikan | "retired" ≠ "pensiun" for routes |
| evidence label | label bukti | — |
| source citation | kutipan sumber | — |
| pinned revision | revisi terpaku | exact commit/revision a claim is tied to |
| checksum | checksum | keep untranslated; gloss once as "sidik jari berkas" if needed |
| deterministic export | ekspor deterministik | same input, same output, byte for byte |
| offline evidence | bukti luring | "offline" = "luring" in formal Indonesian |
| replay | putar ulang / replay | "putar ulang" in prose, keep `replay` for command names |

## 3. Fee, funding, and display terms (fictional display only)

| EN term | ID (preferred) | ID note |
| --- | --- | --- |
| fee display | tampilan biaya | display only; no real fee is charged |
| funding display | tampilan pendanaan | display only; see category note |
| rounding | pembulatan | — |
| reconciliation | rekonsiliasi | checking two fictional totals agree |
| arithmetic comparison | perbandingan aritmetika | — |
| cost fixture | fixture biaya | keep "fixture" |
| market fixture | fixture pasar | fictional by construction |

## 4. Evidence, review, and process terms

| EN term | ID (preferred) | ID note |
| --- | --- | --- |
| paper-only | di atas kertas | no live system is touched |
| read-only | hanya-baca | — |
| static view | tampilan statis | — |
| independent review | tinjauan independen | — |
| native review | tinjauan penutur asli | see disclosure in README |
| limitations | keterbatasan | required section in every deliverable |
| non-claim | hal yang tidak diklaim | what the evidence does not show |
| acceptance | penerimaan | maintainer acceptance; not payment |
| payout pending | pembayaran tertunda | accepted ≠ paid |
| activation | aktivasi | explicit maintainer activation before work starts |
| one active slot | satu slot aktif | per contributor |
| signed-off commit | commit dengan sign-off | keep "sign-off" (DCO term) |
| AI disclosure | pengungkapan penggunaan AI | required in the PR |
| onboarding | pengenalan awal | catalog onboarding guide context |
| navigation guide | panduan navigasi | — |
| accessible | aksesibel | keep loanword; "mudah diakses" in explanatory prose |

## 5. Do not translate

`Imperial`, `Crust`, slot IDs (`IMP-01` … `IMP-05`, `IMP-GP-01` …
`IMP-GP-03`), schema names (e.g. `crust-perps-accounting-record/v1`),
tool names (`crust_imp_schema`, `crust_imp_evidence`), file paths,
`fixture`, `checksum`, `sign-off`, and command names.

## 6. False friends and traps

| Trap | Why |
| --- | --- |
| "funding" → "dana" alone | loses the display-field meaning; use "pendanaan" with "tampilan" |
| "paper-only" → "hanya kertas" | unnatural; use "di atas kertas" |
| "retired route" → "rute pensiun" | "pensiun" is for people; use "sudah dihentikan" |
| "freshness" → "kebugaran" | wrong sense; use "kesegaran data" |
| Malay (`ms`) reuse as Indonesian | close but not identical (e.g. "percuma" = free in Malay, "useless" in Indonesian); do not copy `ms` strings as `id` |
| dropping "fiktif" | every catalog record here is fictional; dropping the word overclaims |

## Limitations of this glossary

- Covers the catalog categories and terms present in the pinned sources
  listed in `SOURCES-AND-PINS.md`; it is not a general wallet, chain, or
  trading glossary, and adds no new catalog categories.
- Definitions are short translator working definitions, not product,
  financial, or legal advice.
- If the catalog gains categories after the pinned revision, this
  glossary needs a new pinned revision before it can claim coverage.
