# Indonesian (id) localization — IMP-GP-03

Deliverable for bounty slot **IMP-GP-03** (issue #1133, Wave A master #1120),
activated for @imansetiadi27 after the ledger entry merged in PR #1142.
Deadline: 2027-01-05 23:59 UTC. Documentation only, offline and synthetic:
no live market activity, deployment, signing, broadcast, spending, or funds.

## Contents

| File | What it is |
| --- | --- |
| [`GLOSSARY.en-id.md`](GLOSSARY.en-id.md) | Bilingual English–Indonesian glossary for wallet, chain, bounty, and security terms, with a do-not-translate list |
| [`UI-STRINGS.id.json`](UI-STRINGS.id.json) | Synthetic wallet UI strings (home, receive, send, activity, settings, errors) as `en`/`id` pairs with placeholder parity |
| [`TRANSLATION-AUDIT.md`](TRANSLATION-AUDIT.md) | Audit of the existing translations in `docs/i18n/` against `docs/i18n-status.json` |
| [`STYLE-GUIDE.id.md`](STYLE-GUIDE.id.md) | Indonesian style guide for future Crust localization work |
| [`check_i18n_id.py`](check_i18n_id.py) | Offline checker: JSON validity, key/placeholder parity, glossary coverage |
| [`SHA256SUMS`](SHA256SUMS) | SHA-256 checksums of the files above |

## Pinned baseline

- Repository: `Solizardking/Crust`
- Baseline commit read for this work: `2e68fcc`
  (merge of PR #1147, the `main` head when this slot's work started,
  2026-12-29)
- Existing-translation inventory taken from `docs/i18n/` and
  `docs/i18n-status.json` at that baseline.

## Reproduce the checks

From the repository root, offline, Python 3.10+ standard library only:

```bash
python3 docs/i18n/id/check_i18n_id.py
cd docs/i18n/id && sha256sum -c SHA256SUMS
```

Expected: the checker prints `OK` lines for JSON parity, placeholder parity,
and glossary section counts, and exits 0. `sha256sum -c` prints `OK` for
every listed file. (On macOS, use `shasum -a 256 -c SHA256SUMS`.)

## Limitations

- The UI strings are **synthetic**: they model a generic wallet surface
  (home / receive / send / activity / settings / errors). They are not
  extracted from a shipped Crust product UI, and no product code was changed.
- This slot does **not** add a full Indonesian `README.id.md` /
  `GETTING_STARTED.id.md`. That was the separate proposal #693; this
  deliverable is the glossary, UI-string set, audit, and style guide that a
  future full translation should be built on. Adding locale `id` to
  `docs/i18n-status.json` should happen together with the first translated
  page, so the parity gate (`tools/docs_parity_gate.py`) keeps tracking a
  real file.
- Glossary definitions are short working definitions for translators, not
  legal, financial, or security advice.
- Review status: AI-assisted drafting (see disclosure below). The
  contributor is a native Indonesian speaker; maintainer / independent
  review is still welcomed before this is treated as final, matching the
  `machine` → `native-reviewed` convention in `docs/i18n-status.json`.

## AI disclosure

This work is AI-assisted. The glossary, UI strings, audit, and style guide
were drafted with AI assistance and checked term-by-term against the pinned
English sources and the existing `docs/i18n/` inventory. No third-party code
or text is included; everything here is original to this PR and licensed
under Apache 2.0 like the rest of the open-source tree (see `LICENSING.md`).
