# Audit terjemahan yang sudah ada / Existing-translation audit

IMP-GP-03 (#1133). Inventory read at baseline `2e68fcc` (2026-12-29):
`docs/i18n/` file listing plus the manifest of record
`docs/i18n-status.json` (schema `crust.docs.i18n/1`, checked by
`tools/docs_parity_gate.py`). This audit is documentation-only and offline;
it changes no existing translation.

## 1. Coverage matrix

| Source page | Locales present | Count |
| --- | --- | --- |
| `README.md` | de, es, fr, ja, ko, zh-CN, vi, hi, ms | 9 |
| `GETTING_STARTED.md` | ja, vi, de, zh-CN, hi, ms | 6 |
| `docs/FIVE-MINUTES.md` | ja, zh-CN | 2 |

Files on disk in `docs/i18n/` (17): `README.{de,es,fr,hi,ja,ko,ms,vi,zh-CN}.md`,
`GETTING_STARTED.{de,hi,ja,ms,vi,zh-CN}.md`, `FIVE-MINUTES.{ja,zh-CN}.md`.
The manifest and the directory agree: every manifest entry has a file, and
every file has a manifest entry.

**Indonesian (`id`) is absent** from all three pages. That is the gap this
slot prepares for: glossary, UI strings, and style guide first, so a future
`README.id.md` / `GETTING_STARTED.id.md` (proposal #693) is written against
fixed terminology instead of ad-hoc choices.

## 2. Review status

Every one of the 17 translations is recorded as `"status": "machine"` in
`docs/i18n-status.json` — machine-written, no native-speaker review recorded.
None is `native-reviewed` yet. The manifest is explicit that only a native
speaker's review moves a file to `native-reviewed`, and that review status
is reported as tracked debt, not gated.

Implication for `id`: a first Indonesian page should enter the manifest as
`machine` (AI-assisted) and only move to `native-reviewed` after a recorded
native-speaker review pass, same as every other locale. This deliverable
does not claim that status for itself.

## 3. Consistency findings

1. **Naming convention is consistent.** All files are
   `<SOURCE>.<locale>.md` inside `docs/i18n/`, with BCP-47-style locale tags
   (`zh-CN`, not `cn`). Indonesian should follow suit: `README.id.md`,
   `GETTING_STARTED.id.md`, `FIVE-MINUTES.id.md`.
2. **Malay (`ms`) is not Indonesian (`id`).** The existing `README.ms.md`
   uses Malaysian vocabulary that is wrong or misleading in Indonesian,
   e.g. *akaun* (id: **akun**), *fail* (id: **berkas/file**; *fail* means
   "failed"), *pelayar* (id: **peramban/browser**), *cuba* (id: **coba**),
   *laman web* (id: **situs web**). Copying `ms` as a starting point for
   `id` would import systematic false friends; the glossary's false-friend
   table lists the ones to watch.
3. **Re-sync dates cluster.** Most locales were re-synced to the current
   English README section set on 2026-12-25; `ja` dates from PR #443
   (2026-12-24) and `vi` from DOCS-VI-01 (#494) with a pinned revision note.
   The `vi` note is the best provenance model: it records the pinned English
   revision the translation was written from. Future locales, including
   `id`, should record the same.
4. **Heading-structure parity is the gate**, per the manifest's `about`
   text: existence and heading parity are gated, review status is not.
   A new `id` page must therefore mirror the English heading structure
   exactly, even before its wording is final.
5. **Coverage is uneven by page.** `FIVE-MINUTES.md` has only 2 locales
   while `README.md` has 9. For a new locale, README-first is the
   established order, then GETTING_STARTED, then FIVE-MINUTES.

## 4. Recommendations for adding `id`

1. Land terminology first (this slot): glossary + style guide + UI strings.
2. Add `README.id.md` mirroring the English heading structure, written
   against the glossary, with the pinned English revision recorded in the
   manifest note (the `vi` model).
3. Register locale `id` in `docs/i18n-status.json` in the same PR as the
   first page, status `machine`, so `tools/docs_parity_gate.py` tracks a
   real file.
4. Record a native-speaker review pass before claiming `native-reviewed`.
5. Do not derive `id` from `ms`; translate from the English source.

## 5. Limitations

- Audit scope is the manifest plus directory inventory and a spot read of
  `README.ms.md`; it is not a line-by-line quality review of all 17 files,
  and it makes no claim about translation accuracy in locales the author
  does not read.
- Baseline is `2e68fcc` (2026-12-29). Translations added after that commit
  are not covered.
