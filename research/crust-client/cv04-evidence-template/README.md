# CV-04 evidence template — pre-registered native-replay harness requirements

**TEMPLATE — not a delivery, not evidence.** This directory pre-registers the
evidence shape that the CV-04 delivery (issue
[#955](https://github.com/Solizardking/Crust/issues/955), "Crust-native
state-journal integration", contributor
[@webski101](https://github.com/webski101)) must satisfy. It contains no
CV-04 results: nothing here has been run against a CV-04 implementation, and
nothing here is evidence for any claim about one. A filled-in copy becomes
evidence only after the delivery's own harness has run twice, independently
replayed, and been committed with its observed receipt.

## Origin — the CV-02 pattern

This template is factored out of the accepted CV-02 evidence package at
[`research/crust-client/host-interface/`](../host-interface/) (delivery
[PR #874](https://github.com/Solizardking/Crust/pull/874), independent
acceptance replay [PR #954](https://github.com/Solizardking/Crust/pull/954)):
a fictional record-processing module in genuine `.crust` source, compiled
through Crust's built-in Python and checked Rust backends into native
`x86_64` executables, checked for exact parity across five backends, with
malformed-input controls, source-mutation controls, and a deterministic
receipt. The acceptance replay re-ran the harness independently at the exact
head: **31,404 comparisons, run twice, zero mismatches**.

CV-04 integrates the CV-01 state-storage lane
([`research/crust-client/state-storage/`](../state-storage/)) and the CV-02
record-processing lane into one state-journal client, so its evidence must
meet the same bar, in the same shape, rather than inventing a new one.

## What a conforming CV-04 evidence package must contain

1. **A replay harness** in the CV-02 shape (`replay_host.py` is the worked
   example): one offline command, no network, that compiles the delivery's
   `.crust` source through the Python and checked Rust backends, builds the
   native host CLI at `O0` and `O3`, and checks parity of the integrated
   journal behaviour (state storage **and** record processing, including
   their interaction) against an independent reference implementation across
   all backends.
2. **The pinned toolchain of [`PINS.md`](PINS.md)**, verified before
   building anything, failing closed on any mismatch.
3. **Two independent runs** of the harness producing byte-identical
   receipts (wall-clock timings excluded from the receipt, exactly as in
   CV-02), with **zero mismatches** in every parity section. The two runs
   and their receipt SHA-256 are recorded in the receipt's `runs` section.
4. **Negative controls**, as in CV-02: malformed CLI inputs rejected, and
   single-token source mutations of the journal module caught.
5. **A receipt** at `receipt.json` in the delivery's directory, following
   [`receipt.template.json`](receipt.template.json) in this directory —
   same field names and structure as CV-02's receipt, so CV-series receipts
   stay comparable.

## No standalone checker ships with this template

CV-02's lane has **no standalone receipt-checker pattern**: `replay_host.py`
embeds its assertions in the harness itself (it regenerates the receipt and
fails on any mismatch during the run) and offers no after-the-fact receipt
validation mode. Following that pattern, this package ships the template and
the toolchain declaration only. Acceptance of a real CV-04 receipt is by
maintainer-run independent replay at the exact head — the procedure that
accepted CV-02 in PR #954 — not by a checker script in this directory.

## Fixtures

[`fixtures/receipt.fixture.json`](fixtures/receipt.fixture.json) is a
**labelled fixture**: a structurally complete instance of the receipt
template with invented, clearly-marked values, present only so reviewers can
see the filled shape. Its numbers are **not measurements** and must never be
quoted as CV-04 results.

## Claim ceiling — model-level only

- The subject is a fictional, local state-journal model. Evidence in this
  shape speaks only about that model on the pinned toolchain.
- It is **not** evidence about any deployed program, compiled sBPF
  bytecode, on-chain state, validator runtime, consensus, networking,
  signing, or wallet material.
- Native `x86_64` binary sizes include the Rust standard library and are
  **not** comparable to sBPF object sizes or Solana compute units.
- All SHA-256 values are consistency/integrity digests only, **not**
  cryptographic authentication.
- No Z3/Crust formal proof or Lean 4 kernel proof is implied by a receipt
  in this shape; CV-02's evidence was differential testing across backends
  plus controls, and CV-04's bar is the same unless a proof is separately
  run and separately recorded.
