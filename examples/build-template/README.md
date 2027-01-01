# BUILD-* example template — negative tests + pinned replay, by default

**TEMPLATE — not an example.** This directory is a skeleton to copy when
a BUILD-* slot (or any new proved example) needs its evidence package:
a positive program, four deliberately broken variants the prover must
refuse, an independent reference, and a pinned replay. It contains no
results: no program here has been proved or replayed, and nothing in
this directory is evidence for any claim. An instantiated copy becomes
evidence only after it is filled in, run at its pins, and committed
with its own observed outputs.

## Origin

This template is factored out of the BUILD-06 ticket reservation
package in [PR #890](https://github.com/Solizardking/Crust/pull/890)
(issue [#730](https://github.com/Solizardking/Crust/issues/730),
contributor @Jarvis-184), which itself declared its variants in the
standing harness manifest next to the original MB-01 rescue-refund
case (PR #446). Before this template, each new showcase had to
reinvent that layout — the pantry_counter showcase in
[PR #831](https://github.com/Solizardking/Crust/pull/831) is the
motivating consumer: a good example whose delivery predates the
pattern being written down anywhere reusable. New BUILD-* examples
start here instead, so the refusal-variant coverage #890 shipped is
the default, not an extra.

The prover half of the pattern already has a standing home —
`tools/negative_tests.py` + `tools/negative-tests.json`, documented in
[docs/negative-tests.md](../../docs/negative-tests.md). This template
does not replace it; it packages everything *around* it (the variant
slots, the expected-refusal pins, the independent reference, the
pinned replay, the receipt) and generates the manifest entry.

## The pattern

Every instantiated example ships all five pieces:

1. **Positive program** — one `.crust` program whose stated rules pin
   the mechanisms that matter (`always` rules for the invariants,
   per-instruction `ensure` rules for each state transition).
2. **Four broken variants** — each keeps *every stated rule verbatim*
   and breaks exactly one mechanism. A variant that also edits the
   rules, or breaks two things, proves nothing about either. The four
   canonical mechanisms, in order:
   1. `broken_01` — a guard counts only one counter (ignores the
      other), so a capacity-style rule can be exceeded;
   2. `broken_02` — a transfer between counters never releases the
      source, so one unit counts twice;
   3. `broken_03` — a limit change ignores what is already allocated,
      so the limit can shrink below the allocated total;
   4. `broken_04` — an allocation books each unit twice (adds it to
      both counters).
   Adapt the four to your domain — the *slots* are the pattern, not
   the specific flaws. If your program has no second counter, map the
   slots onto your own four load-bearing mechanisms and say so.
3. **Expected refusals** — one `broken/<variant>.expected.json` per
   variant pinning the `flaw` in words and the `first_broken_contains`:
   the first BROKEN rule the prover must report, so a variant refused
   for the wrong reason fails instead of passing by accident.
4. **Independent reference + named cases** — a from-scratch Python
   implementation of the same rules (no Crust import, no Crust source
   read) driven over named synthetic cases chosen to hit every refusal
   reason, plus a bounded exhaustive sweep over a small alphabet.
5. **Pinned replay** — `replay.py` replays cases + sweep against the
   reference and byte-compares the canonical serialization against
   `expected_results.json`. A refused step must leave the state
   byte-identical and the invariants must hold after every step.

## Files in this template

| File | Purpose |
|---|---|
| `README.md` | This file: purpose, pattern, instantiation steps, claim ceiling. |
| `program.crust` | Placeholder positive program: the canonical bounded-ledger skeleton (capacity rule, owner rule, per-instruction `ensure`s). Rename and adapt. |
| `broken/broken_01.crust` … `broken_04.crust` | The four variant slots, each pre-broken in the canonical way against the skeleton. Keep the stated rules verbatim; keep exactly one mechanism broken. |
| `broken/broken_01.expected.json` … `broken_04.expected.json` | Expected-refusal pins: `flaw`, `expect: "refused"`, `first_broken_contains`. |
| `reference/reference.py` | Independent-reference skeleton: the four functions the harness drives (`new_state`, `apply_step`, `snapshot`, `invariants`). |
| `cases.json` | Named-case file skeleton (`build-example-cases/v1`). |
| `expected_results.json` | Template-marked placeholder. Never hand-write: generate with `replay.py --pin`, then read every row. |
| `replay.py` | Stdlib-only harness. Refuses to run (exit 2) while placeholders or the template marker remain; then replays, byte-compares, and structurally checks all four variants. |
| `negative-tests.fragment.json` | The `tools/negative-tests.json` entry for the example, ready to paste in on instantiation. |
| `RECEIPT.md` | Field-by-field documentation of the `receipt.json` the harness writes with `--write-receipt`. |
| `receipt.template.json` | Fill-in receipt skeleton. Marked `"template": true`; it is not a result. |

## How to instantiate for a new example

1. Copy this directory to `examples/<example-slug>/` and move
   `program.crust` to the canonical `examples/programs/<example_name>.crust`;
   set `program_path` in `replay.py`'s CONFIG to
   `"../programs/<example_name>.crust"`. (While drafting you may keep
   the program inside the package as `program.crust` — but the
   committed layout is the canonical one, as in #890.)
2. Rewrite the program in your domain: rename the program, account,
   fields and instructions; keep one `always` rule per invariant and
   one `ensure` per mechanism. Delete every
   `BUILD-TEMPLATE-PLACEHOLDER` marker as you replace each placeholder.
3. Adapt the four variants: same stated rules verbatim, one broken
   mechanism each, mapped onto your program per the canonical slots
   above. Update each `broken/*.expected.json` (`flaw`,
   `first_broken_contains` — the rule text must be a stated rule of
   your positive program, in the prover's `<instruction>: <rule>`
   form).
4. Implement `reference/reference.py` from scratch: same rules, same
   refusal order, refusal codes named `<instruction>:<reason>`.
5. Write `cases.json`: small numbers a reader can check by hand;
   cover the happy path, every refusal reason, refusal-then-success,
   and one mixed sequence. Fill in the sweep in CONFIG (a fresh small
   state, a five-or-fewer-step alphabet, length 3 is the #890 shape).
6. Fill in the CONFIG block at the top of `replay.py` (slot, slug,
   issue, paths, sweep) and set `CONFIG.template` explicitly to
   `False`. No `BUILD-TEMPLATE-PLACEHOLDER` marker may remain anywhere
   in the package — the harness checks.
7. Pin the replay: `python3 replay.py --pin`, then **read every row**
   of the generated `expected_results.json` against your rules before
   treating it as pinned. Then `python3 replay.py --check` must pass,
   and `python3 replay.py --check --write-receipt` writes the receipt.
8. Declare the prover leg: paste the case from
   `negative-tests.fragment.json` into `tools/negative-tests.json`
   (identical paths, flaws and `first_broken_contains` values — the
   two declarations must not drift), then run
   `python3 tools/negative_tests.py --case <example-slug>` and
   `python3 tools/negative_tests.py --case <example-slug> --report-file <receipt path>`.
   All five programs must give the declared verdicts: the positive
   proved, each variant refused for the pinned reason.
9. Prove the positive program itself and record the four-stage status
   (compile/check, prove, runtime replay, deployment) honestly in the
   README, as #890 does — `not run` is a valid entry, an invented one
   is not.
10. Replace this README with the example's own, following #890's
    shape: the question the program answers, files, pinned versions,
    reproduce commands with observed outputs, what is proved, the
    refusal table, the sweep totals, the negative-control table,
    four-stage status, limitations, disclosure. Commit with a DCO
    `Signed-off-by` line.

## Worked illustration — PR #890

The ticket reservation ledger is this template with every placeholder
replaced (paths differ only in that its variants sit directly in the
package, not in `broken/`):

| Template slot | #890 file | Mechanism broken |
|---|---|---|
| positive program | `examples/programs/ticket_reservation.crust` | — (24/24 rules proved, model level) |
| `broken_01` | `broken_hold_ignores_confirmed.crust` | `hold` counts only held seats, not confirmed ones → first broken: `hold: always held + confirmed <= capacity` |
| `broken_02` | `broken_confirm_keeps_hold.crust` | `confirm` never releases the hold → first broken: `confirm: ensure event.held == old(event.held) - count` |
| `broken_03` | `broken_resize_below_sold.crust` | `resize` may shrink below allocated → first broken: `resize: always held + confirmed <= capacity` |
| `broken_04` | `broken_hold_double_books.crust` | `hold` books each seat as held *and* confirmed → first broken: `hold: ensure event.confirmed == old(event.confirmed)` |
| reference + cases + sweep | `reference/ticket_ref.py`, `cases.json` (12 cases), `expected_results.json` | 125-sequence sweep, 375 steps, totals pinned |
| manifest entry | `tools/negative-tests.json`, case `ticket-reservation` | run with `tools/negative_tests.py --case ticket-reservation` |

## Claim ceiling — model-level only

Evidence built from this template is about the **program's stated
rules and a reference model of them**, and nothing else:

- A proof shows the compiled program keeps the rules *as written*;
  a rule nobody wrote is not checked.
- The reference is a second implementation of the same reading of the
  rules. Agreement between reference and pinned results shows the
  cases behave as both expect; it is not an independent proof of the
  rules, and this harness's variant checks are structural — the
  prover's own refusals come from `tools/negative_tests.py`.
- Nothing here is evidence about a deployed program, compiled
  bytecode behaviour at runtime, on-chain state, or any live system,
  unless separately measured and labelled as such.
- CU figures and runtime behaviour are out of scope unless measured
  on a compiled program.

Every instantiated README must carry a Limitations section stating
this ceiling for its specific subject, as the #890 README does.

## Licensing and disclosure

Instantiations are contributed under the Crust repository's existing
terms with a DCO `Signed-off-by` on the commits, and include an
AI-assistance disclosure in the README if AI assistance was used, as
#890 does.
