# Panduan gaya bahasa Indonesia / Indonesian style guide

For Crust localization into Indonesian (`id`), IMP-GP-03 (#1133). Pair with
[`GLOSSARY.en-id.md`](GLOSSARY.en-id.md): the glossary fixes *which word*,
this guide fixes *how sentences are built*.

## 1. Register / Ragam bahasa

- Use standard Indonesian (bahasa baku) with a friendly second person:
  **kamu** in UI strings, impersonal constructions in documentation.
  Avoid *Anda* in product UI (too formal) and avoid slang (*nggak*,
  *banget*) everywhere in shipped text.
- Buttons and menu items are bare verbs, title case only on the first word:
  `Kirim`, `Terima`, `Salin alamat`, `Cadangkan dompet`.
- Warnings are direct and complete sentences, never fragments:
  "Jangan pernah bagikan frasa pemulihanmu."

## 2. Terminology / Istilah

- One term, one rendering. If the glossary says **dompet**, never alternate
  with *walet* or *wallet* in the same document.
- Keep the do-not-translate list intact (`mainnet`, `lamport`, `fork`,
  `pull request`, file names, code, commands).
- First mention of a kept English term gets a short Indonesian gloss:
  "bounty (program hadiah)", "receipt (tanda terima bukti)".
- Indonesian, not Malaysian: **akun** (not *akaun*), **berkas/file** (not
  *fail*), **peramban** (not *pelayar*), **coba** (not *cuba*),
  **situs web** (not *laman web*), **gratis** is fine in both.

## 3. Numbers, dates, units / Angka, tanggal, satuan

- Decimal comma, thousand dots: `0,25 SOL`, `1.000 lamport`,
  `10.000.000`. Never `0.25 SOL` in Indonesian prose. (Code and JSON values
  keep their machine format.)
- Dates: `5 Januari 2027`, times with zone: `23.59 UTC` (dot as the time
  separator in Indonesian style).
- Currency/unit after the number with a space: `0,25 SOL`, `5 USDC`.
- Percentages attached: `25%`.

## 4. Placeholders and UI mechanics / Placeholder

- Placeholders (`{amount}`, `{symbol}`, `{network}`) are never translated,
  renamed, or reordered in a way that breaks grammar. Indonesian word order
  usually keeps them in place: "Tersedia: {amount} {symbol}".
- Indonesian has no plural inflection: `1 transaksi`, `5 transaksi` — one
  string serves both; do not add plural variants.
- Ellipsis for in-progress states: `Mengirim…`.
- Keep strings short enough for mobile buttons; prefer `Maks` over
  `Jumlah maksimum` on a button, spell it out in body text.

## 5. Security wording / Redaksi keamanan

Security strings must survive translation at full strength:

| Intent | Indonesian |
| --- | --- |
| Never share your seed phrase | Jangan pernah bagikan frasa pemulihanmu. |
| Anyone with it can take your funds | Siapa pun yang memilikinya bisa mengambil danamu. |
| Only use the official portal | Hanya gunakan portal resmi. |
| Nobody will ask for a fee or deposit | Tidak ada pihak yang akan meminta biaya atau deposit. |
| Accepted is not paid | Diterima belum berarti dibayar. |
| Check the address before sending | Periksa alamatnya sebelum mengirim. |

Never soften "never" to "sebaiknya tidak" (preferably not) in warnings.

## 6. Documentation mechanics / Mekanik dokumentasi

- Mirror the English heading structure exactly — heading parity is gated by
  `tools/docs_parity_gate.py` via `docs/i18n-status.json`.
- File naming: `README.id.md`, `GETTING_STARTED.id.md` in `docs/i18n/`.
- Record the pinned English revision in the manifest note when adding a
  page (the `vi` entry is the model).
- Status honesty: AI-assisted text enters as `machine`; only a recorded
  native-speaker review makes it `native-reviewed`.
- Links: keep URLs and relative paths unchanged; translate link text only.

## 7. Checklist before submitting / Daftar periksa

- [ ] Every glossary term uses its preferred rendering
- [ ] No Malaysian false friends (*akaun, fail, pelayar, cuba, laman*)
- [ ] Decimal commas in prose, machine format untouched in code/JSON
- [ ] Placeholders identical between `en` and `id`
- [ ] Warnings at full strength, complete sentences
- [ ] Heading structure mirrors the English source
- [ ] AI assistance disclosed; review status stated honestly
