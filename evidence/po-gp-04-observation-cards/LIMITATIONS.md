# Scope Boundaries, Limitations & Non-Claims (`PO-GP-04`)

This deliverable is strictly an **offline, static presentation layer** for fictional oracle observation records.

## What This Deliverable Establishes

1. **Deterministic offline presentation**: `build_cards.py` regenerates `cards.html` byte-for-byte identically across independent runs from `fixtures/fictional_observations.json` with zero external network requests or third-party dependencies.
2. **Strict three-tier separation**: Every rendered `<article class="evidence-card">` and the accessible summary `<table>` separate:
   - **Tier 1 — Host Signature Demonstration** (`data-tier="host-signature-demo"`),
   - **Tier 2 — Compiled Correspondence** (`data-tier="compiled-correspondence"`), and
   - **Tier 3 — Unqualified Provider Status** (`data-tier="unqualified-provider-status"`),
   using distinct DOM regions, headings, geometric markers (`■`, `◆`, `▲`), border styles (solid vs. dashed), and explicit text badges — never color alone.
3. **Explicit `UNKNOWN` and `NOT RUN` visibility**: Missing receipts, unpinned feed mappings, unverified display entitlements, and unexecuted checks are surfaced prominently rather than hidden or coerced to pass.
4. **Automated static & contrast verification**: `verify_cards.py` and `test_po_gp_04.py` verify fixture arithmetic, SHA-256 digests, two-run HTML determinism, zero network/script leaks, semantic HTML landmark/heading/table rules, Forced Colors Mode rules, and WCAG 2.1 AA contrast ratios (`>= 4.5:1` across all 17 foreground/background pairs in both light and dark color schemes).

## What This Deliverable Does NOT Establish (Explicit Not-Run & Non-Claims)

- **No trust decision**: No overall pass/fail verdict, trust score, or execution readiness signal is computed or displayed.
- **No live market feed or real assets**: Zero real tickers, mint addresses, live RPC calls, price feeds, API keys, or commercial provider integrations are included. All six cards use synthetic `SYNTH-* / FICT-UNIT` integers.
- **No cryptographic verification executed**: No Ed25519 signature verification, publisher key validation, or on-chain attestation was executed.
- **No compiler, Lean, sBPF, or validator replay**: No `.crust` source compilation, Lean proof check, sBPF ELF verification, or Solana/Agave validator run was executed inside `PO-GP-04`.
- **No independent human/screen-reader accessibility certification**: Automated DOM, keyboard-focus, Forced Colors Mode, and WCAG 2.1 contrast math checks do not replace testing with disabled users and calibrated screen readers (NVDA, JAWS, VoiceOver, TalkBack).
- **No independent security audit**: Passing `verify_cards.py` and `test_po_gp_04.py` confirms presentation invariants only and does not constitute a security audit of Crust or Percolator.
