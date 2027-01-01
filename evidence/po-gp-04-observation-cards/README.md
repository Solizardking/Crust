# PO-GP-04: Offline Observation Evidence Presentation Cards

Original independent community research deliverable for [Solizardking/Crust#1129 (`PO-GP-04`)](https://github.com/Solizardking/Crust/issues/1129) (Wave A / [#1120](https://github.com/Solizardking/Crust/issues/1120), activated in merged [PR #1157](https://github.com/Solizardking/Crust/pull/1157) at `1384c6f3a7b629a55e0e8e78e01ad6c91c559609`).

> **Scope notice**: Offline static presentation using **fictional integer observations only**. Strictly separates **Host Signature Demonstration**, **Compiled Correspondence**, and **Unqualified Provider Status**, surfaces explicit **`UNKNOWN`** and **`NOT RUN`** states, and intentionally omits any combined trust verdict or live market feed.

## Contents

| File | Purpose |
| --- | --- |
| `fixtures/fictional_observations.json` | Six synthetic `SYNTH-* / FICT-UNIT` observation fixtures covering nominal, stale, wide display-spread, future-skew refused, missing-receipt (`UNKNOWN`/`NOT RUN`), and zero-quorum fail-closed boundaries. |
| `build_cards.py` | Pure Python 3 stdlib deterministic generator validating synthetic arithmetic and policy invariants and emitting `cards.html`, `manifest.json`, and `SHA256SUMS`. |
| `cards.html` | Self-contained offline static HTML5 presentation (works directly via `file://` or static HTTP, zero external resource loads, fully functional without JavaScript). |
| `styles.css` | Accessible offline stylesheet supporting light & dark `prefers-color-scheme`, Windows High Contrast (`forced-colors: active`), `prefers-reduced-motion`, container queries (`@container`), non-color tier indicators, and mathematically verified WCAG 2.1 AA+ contrast (`>= 6.25:1` light, `>= 9.68:1` dark). |
| `cards.js` | Optional progressive-enhancement filter & `<details>` disclosure toggle with `aria-live="polite"` status announcements (zero network calls, zero inline handlers). |
| `verify_cards.py` | Independent offline verifier checking two-run byte-for-byte HTML determinism, SHA-256 integrity, 3-tier DOM separation, zero external resource/network leaks, semantic HTML accessibility structure, and exact WCAG 2.1 contrast math. |
| `test_po_gp_04.py` | Positive tests plus 10 planted negative-control mutations proving `verify_cards.py` fails closed on merged tiers, trust-verdict injection, real tickers, CDN/network leaks, heading skips, low-contrast CSS tokens, or unrecorded file edits. |
| `manifest.json`, `SHA256SUMS`, `receipt.json` | Reproducible offline evidence manifest, checksums, and deterministic verification receipt. |
| `SOURCES.md`, `LIMITATIONS.md` | Exact pinned `Solizardking/Crust` revisions/digests and explicit non-claims. |

## Reproduce & Verify Offline

Requires only Python 3 (zero third-party packages, zero network access). From the repository root:

```sh
cd evidence/po-gp-04-observation-cards
python3 -BS build_cards.py
python3 -BS verify_cards.py --write-receipt /tmp/po_gp_04_receipt.json
cmp /tmp/po_gp_04_receipt.json receipt.json
python3 -BS -m unittest -v test_po_gp_04.py
sha256sum -c SHA256SUMS
```

To inspect the static cards locally in any browser (works offline with or without JavaScript):

```sh
python3 -m http.server 8000 --bind 127.0.0.1
# Then open http://127.0.0.1:8000/cards.html (or open cards.html directly via file://)
```

## AI Disclosure & Licensing

- **AI assistance**: AI coding tools assisted with fixture design, accessible HTML/CSS/JS authoring, verifier/test implementation, and documentation. All outputs were locally generated, executed, inspected, and verified offline against pinned repository sources.
- **License & provenance**: Original `Apache-2.0` contribution under `evidence/` (matching `REUSE.toml`), DCO signed (`Signed-off-by`), zero proprietary files touched, zero third-party code or assets bundled.
- **Claims**: Strictly via `https://crust.trade/claim` under published repository terms; no wallet addresses or private data are included.
