# IMP-GP-03 — Fictional Imperial catalog glossary (en–id)

Deliverable for bounty slot **IMP-GP-03** (issue #1133, Wave A master
#1120), activated for @imansetiadi27; ledger entry merged in PR #1142
before work started. Deadline: January 6, 2027 (per bounty ledger).

Scope, per the ledger and the maintainer's clarification on PR #1150
(2026-12-29): a bilingual English–Indonesian documentation glossary for
the **existing fictional Imperial catalog product categories**, with
exact pinned public source revisions and links, reproducible offline
evidence/checksums, native review disclosure, and limitations. The
earlier general wallet/UI localization pack has been removed from this
deliverable; it is out of scope for this slot and may be proposed
separately.

Documentation only: no API integration, no trading advice, no live
activity, accounts, signing, deployment, or funds. No affiliation or
partnership with any real Imperial product is claimed.

## Contents

| File | What it is |
| --- | --- |
| [`IMPERIAL-CATALOG-GLOSSARY.en-id.md`](IMPERIAL-CATALOG-GLOSSARY.en-id.md) | The glossary: catalog categories, record/field terms, fee/funding display terms, evidence/process terms, do-not-translate list, false friends |
| [`catalog-glossary.en-id.json`](catalog-glossary.en-id.json) | Machine-readable en/id pairs (categories + terms + do-not-translate) |
| [`SOURCES-AND-PINS.md`](SOURCES-AND-PINS.md) | Exact pinned revisions and public links every category came from |
| [`check_imperial_catalog_glossary.py`](check_imperial_catalog_glossary.py) | Offline checker: JSON validity, category/term counts, glossary↔JSON parity, scope guard |
| [`SHA256SUMS`](SHA256SUMS) | SHA-256 checksums of the files above |

## Reproduce the checks

From the repository root, offline, Python 3.10+ standard library only:

```bash
python3 docs/i18n/id/check_imperial_catalog_glossary.py
cd docs/i18n/id && sha256sum -c SHA256SUMS
```

(On macOS, use `shasum -a 256 -c SHA256SUMS`.)

## Native review disclosure

The contributor (@imansetiadi27) is a native Indonesian speaker and
reviewed every rendering term-by-term against the pinned English
sources. Drafting was AI-assisted (see below). No *independent* native
reviewer has reviewed this glossary yet; maintainer/independent review
is welcomed before it is treated as final, matching the
`machine` → `native-reviewed` convention used for `docs/i18n/`.

## Limitations

- Covers only the fictional Imperial catalog categories present in the
  pinned sources (`SOURCES-AND-PINS.md`); adds no new categories and is
  not a general wallet/chain/trading glossary.
- Category labels are short factual names from the pinned
  ledger/showcase; definitions are original translator working
  definitions, not product, financial, or legal advice.
- Does not add `README.id.md` or register locale `id` in
  `docs/i18n-status.json`; that remains separate proposal scope.
- If the catalog changes after the pinned revision, coverage claims
  stop at that revision until re-pinned.

## AI disclosure

This work is AI-assisted and disclosed as such. No third-party code or
text is included; everything here is original to this PR and licensed
under Apache 2.0 like the rest of the open-source tree (see
`LICENSING.md`). Commits are signed-off (DCO, `git commit -s`).
