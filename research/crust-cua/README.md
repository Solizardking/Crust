# Crust CUA — M0 research foundation

Crust-native policy and evidence for a future computer-use experience in
[Crustium](../crustium/README.md), tracking [#459](https://github.com/Solizardking/Crust/issues/459).

## What exists now

A pure Crust function model evaluates **fictional** tasks, with explicit fixture,
consent and step-budget parameters. The model accepts simulated observation and
a simulated fixture-only edit, refuses unknown task IDs, and never underflows
the remaining step count. This is a teaching model, not an authorization
mechanism or a computer-use driver. No inputs confer actual access.

Run from the repository root:

    python3 research/crust-cua/replay.py

The script compares an independent finite reference table with the Crust
interpreter and compiler-generated Python. Results include source/compiler/
fixture hashes and explicit not-run fields. The checked-in receipt records one
local run; it is not a formal proof, external reproduction, or production result.

## Proposed architecture

- Crustium: user-facing browser shell and offline evidence viewer. Retain the
  browser's maintained rendering engine and security sandbox.
- Crust-native policy: model task intent, finite budget, consent, lifecycle and
  evidence; independently review semantics before any real authority is granted.
- CUA reference: study [trycua/cua](https://github.com/trycua/cua), particularly
  [Cua Driver](https://github.com/trycua/cua/tree/main/libs/cua-driver) and
  [licensing](https://github.com/trycua/cua/blob/main/legal/LICENSING.md).
  Upstream distinguishes its MIT components from separately licensed products
  and optional extensions. No upstream code or model has been copied, installed
  or integrated here. Pin and review a specific release plus dependencies and
  preserve notices before reuse; do not presume every component is MIT.
- Crust Studio: local developer-facing replay receipt view, clearly separated
  from the existing compile/prove tools and any hosted execution.
- E2B: candidate for a separately reviewed, isolated synthetic-task sandbox;
  no provisioning, credentials or cloud access in this milestone.
- Future agent adapters: first exercise user-owned synthetic fixtures. Keep
  the existing read-only hosted MCP unchanged until a distinct review of
  boundaries and approval flow.

## Milestones

1. M0: pure fictional model, deterministic replay, provenance receipt.
2. M1: simulated observations and static task benchmarks; record success rate,
   step count, elapsed time and screenshot fidelity only where measured.
   Compare against a pinned trycua benchmark in an equivalent inert fixture
   environment if terms and runner are reviewed.
3. M2: Crustium UI for reviewing proposed tasks and replay evidence; distinguish
   model decisions from actual tool actions; verify accessibility, pause,
   cancel, privacy and retention with ordinary mock workflows.
4. M3: independently reviewed adapter feasibility, license inventory, consent
   UX and isolation review. Any actual desktop or browser control needs a
   separate approved implementation and threat model; avoid broad access,
   credential/session collection, security bypass or autonomous third-party
   testing. Do not expose real accounts, wallets or arbitrary command access.
5. M4: independent reproducibility and public documentation. No production
   security or cross-platform capability claims until separately verified.

Crust CUA is an independent research effort, not an official trycua product.
No funds, live websites, accounts, desktop actions, or real browser automation
are involved in M0.

## M1 static task and evidence concept

See [M1 replay](m1/README.md) and the [static Studio-inspired evidence page](m1/evidence.html). A local finite replay compared 243 fictional sequences across both backends with 1,944 comparisons and no mismatches. Screenshot fidelity and actual browser control remain unmeasured.
