# Percolator performance challenge — replay receipt template + checker

Companion to [`challenge.md`](challenge.md) (PR #888). The challenge demands
"a portable JSON receipt" with exact provenance for every independent
replay submission. This directory now carries the standard shape for that
receipt and a checker that enforces it.

## Files

| File | What it is |
| --- | --- |
| `receipt-template.json` | The template. Replace every `<placeholder>` with observed values. It is **not** a result, and the checker rejects it as-is. |
| `check_receipt.py` | Stdlib-only, fail-closed validator. `python3 check_receipt.py <receipt.json>` exits 0 on accept, 2 on reject, and names the offending field on every rejection. |
| `fixtures/valid-format-fixture.json` | A filled receipt that passes. **Format fixture only**: its pins and ELF hashes are the real values published in `challenge.md`, but its CU figures are invented to exercise the checker. It is not a measurement of anything, and says so in its own `measurement.setup_exclusions` and `proof.scope` fields (`receipt_kind: "format-fixture"`). |
| `fixtures/broken-missing-vm-pin.json` | Rejected: `environment.litesvm_version` missing — a receipt without the exact VM pin is not reproducible. |
| `fixtures/broken-static-cu-as-measured.json` | Rejected: `measurement.method` is `static_instruction_count`. The challenge is explicit: do not substitute static instruction counts for measured CU. |
| `fixtures/broken-aggregate-mismatch.json` | Rejected: `aggregates.plain.success.total_cu` does not recompute from the per-case rows. |

## What the checker enforces

- **Closed schema** (`crust/percolator-performance-replay/v1`): every
  required field present, no unknown top-level fields. (Remove the
  template's `_about` documentation key when instantiating — the checker
  rejects it, by design.)
- **Exact pins**: fixture commit (40-hex), fixture source SHA-256 and
  compiler SHA-256 (64-hex), and `environment.compiler_sha256` must equal
  the pinned compiler hash.
- **Environment recorded**: OS, architecture, and the exact LiteSVM
  version are mandatory; Z3 version is a string or explicit null.
- **Measured CU only**: `measurement.method` must be `litesvm_measured`.
- **Per-case rows**: every case names a declared build, a
  success/rejection outcome and its expected outcome, and a non-negative
  integer CU. An outcome that differs from the expected outcome is
  permitted **only** with a non-empty `mismatch_note` accounting for it —
  mismatches are accounted, never silently dropped.
- **Aggregates recompute**: for every `<build>.<outcome>` group present in
  the cases — and no others — `count`, `total_cu` and `max_cu` must match
  the recomputation exactly, and `mean_cu` / `median_cu` / `p90_cu` within
  rounding (0.51). Median is the standard middle value; p90 is
  nearest-rank.
- **Verified twice**: `verification.runs >= 2` and
  `verification.runs_identical == true`, per the challenge's "verify the
  result twice with the same pinned corpus".
- **Honesty fields**: `proof.status` is one of `not_run`,
  `scoped_model_only`, `run`, with a stated scope; `not_tested` is a
  non-empty list — the explicit "what was not tested" section the
  challenge requires of every summary.

## Claim ceiling

The checker validates a receipt's **shape and internal consistency only**.
An ACCEPT means the receipt is complete, pinned, and arithmetically
consistent — it does not establish that the submitter's measurements are
true. That is established by independent replay of the pinned fixture,
which is the challenge's Phase 1. CU figures are evidence only where they
were actually measured in a local VM on a compiled program; this package
contains no measurements of its own.

## Provenance

Stacked on PR #888 (`research/percolator-performance-challenge`), which it
implements the receipt deliverable for; the fixture pins and ELF hashes
follow the neutral fixture in percolator-crust PR #42 as pinned in
`challenge.md`. DCO sign-off on commits; AI assistance disclosed in the
stacked PR body.
