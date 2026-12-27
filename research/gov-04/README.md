# GOV-04 — fictional decision-table comparison across local research tools

Read-only, offline, fictional research for the GOV-04 slot (#826). It compares the
decision table of the isolated governance model in Percolator × Crust PR #41 with
independent arithmetic/table evaluations in Python, in the Crust reference
interpreter, and in the checked-u64 Lean translation of that Crust module.

No affiliation with Percolator, Squads or any live system. No live inspection,
no keys, wallets, transactions, deployment or authority changes. This is agreement
between local models on a synthetic grid — not a proof about deployed bytecode,
not a refinement theorem, and not evidence about any real governance system.

## Pinned sources

- Percolator × Crust PR #41, head `b52ebca693586ebba8f1c7ddb6f96cde0b59176f`
  (branch `research/crust-governance-lean-v0`), files under `research/governance-lean/`:
  - `Governance.lean` — sha256 `35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764`
    (same hash as the `728dcc59` replay commit cited in its `REPLAY.md`)
  - `Review.lean` — sha256 `5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a`
  - `README.md` — sha256 `4c3c9955492aebfbf7ff208bc0d2e8f5b2f6820c9ce8a5fef0225d73cfa53eaa`
  - `REPLAY.md` — sha256 `a587e125f6792fd7aa40303bd69166d0cb0753b3c33f0d08aa67ae88a353a54f`
- Crust repository at `e2af294a9165f9ce19658b58afbaa452c26664f0` (base of this PR):
  - `compiler/interp.py` — sha256 `a42ce49179a7a81ef879bfea64c7433eaa81a22ed8efebe58ec311521d1a9d56`
  - `compiler/codegen_lean.py` — sha256 `9321f13a6a6fa2c5fe3afcecb23ceb8a4d9ea503712b8968e0136867f4079c96`
- Lean toolchain: Lean 4.36.0, x86_64-unknown-linux-gnu, commit
  `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` (Release), installed with elan.
- Local Python 3.12.3, stdlib only.

## What was run (local replay, 2026-12-27)

From a directory holding the four pinned PR #41 files:

```sh
lean -o Governance.olean Governance.lean                  # exit 0
LEAN_PATH=. lean -o Review.olean Review.lean              # exit 0
LEAN_PATH=. leanchecker Review                            # exit 0
LEAN_PATH=. lean emit_lean_cases.lean > governance_cases.csv
```

The first two commands print the same axiom lines as the pinned `README.md`
(`yesCount_bounded`: no axioms; `ready_requires_endorsement`,
`ready_requires_review_window`, `withdrawn_not_ready`: `propext`;
`single_yes_not_endorsed`: `propext, Quot.sound`; `ready_iff_display`:
`propext, Quot.sound`) and the three `#eval` lines of `Review.lean` print
`162`, `14`, `true`.

`emit_lean_cases.lean` (included here) prints the 162 fictional cases of
`Review.lean` as CSV: `governance_cases.csv` (163 lines with the header).
Then, from the repository root:

```sh
CRUST_LEAN=/path/to/lean python3 research/gov-04/table.py \
    --governance-dir /path/to/pinned/pr41/files --json research/gov-04/results.json
python3 research/gov-04/table.py --self-test
```

`table.py` hashes the pinned `Governance.lean`/`Review.lean`, re-derives every
case in Python (sum model, pairwise model, four-state display status), loads
`decision.crust` in `compiler/interp.py`, generates the checked-u64 Lean module
with `compiler/codegen_lean.py`, runs it with Lean, and compares every row.

## Matched and unmatched cases

Grid: 3 seats × 3 votes (abstain/yes/no) = 27 ballots × withdrawn false/true ×
`now` in {9, 10, 11} with `reviewAfter = 10` → **162 fictional cases** (the same
`cases` list as `Review.lean`).

| Comparison | matched | unmatched |
| --- | ---: | ---: |
| Python sum model vs Lean `reviewReady` | 162 | 0 |
| Python pairwise model vs Lean `oracle` | 162 | 0 |
| Python four-state status vs Lean `status` | 162 | 0 |
| Crust reference interpreter (`decision.crust`) vs Lean `reviewReady` | 162 | 0 |
| Checked-u64 Lean translation of `decision.crust` vs the expected column | 162 | 0 |
| AnTT | not run locally | n/a |

`readyForHumanReview` is `true` for **14** of 162 cases in every tool that ran
(Lean model, Python, Crust interpreter, generated Lean). No Crust trap occurred
(`traps = 0`); all comparisons are in `results.json`.

AnTT was not run: no AnTT binary is installed here and the pinned Crust tree has
no AnTT dependency (`docs/crust-toolchain.md`: "not Rattle/AnTT — there is no
AnTT dependency"). It is recorded as not run, not as a match or a mismatch.

## Recorded scope differences (not mismatches)

- `Review.lean` `status` is four-state (withdrawn, pendingEndorsement,
pendingReviewWindow, readyForHumanReview). `decision.crust` returns a single
Bool ready/not-ready; the four-state display is therefore compared against the
Lean `status` column only in Python. The other three states are not separately
represented in the Crust module.
- The Lean model takes `Vote` values, a Bool `withdrawn` and arbitrary `Nat`
times. The Crust module takes three 0/1 yes flags (abstain and no both map to
0), a 0/1 `withdrawn`, and a precomputed 0/1 `window_open` for
`now ≥ reviewAfter`. The 162-row comparison is over this mapping, on this grid
only; it is not a theorem about all inputs.
- The checked-u64 translation returns `Option` (none = trap). On this grid no
trap was hit; the generated Lean module was evaluated with `#eval` and is
agreement between models, not a kernel-checked equivalence proof and not a
statement about compiled bytes.
- `reviewReady` (Lean) and the Crust Bool agree on all 162 rows; `Review.lean`
already proves `status … = readyForHumanReview ↔ reviewReady … = true` for all
inputs inside the Lean model. Nothing here extends that theorem to the other
tools.

## Limitations

- Fictional single-threshold (2 of 3) advisory model; no Squads, no real seats,
no identities, no authority.
- Fixed `reference = 42`, `reviewAfter = 10`, `now ∈ {9, 10, 11}`; only small
u64 inputs, so no overflow path was exercised in Crust.
- One machine, one Lean version (4.36.0), public PR #41 files fetched at the
pinned commit; `table.py` refuses to run if the pinned Lean file hashes differ.
- The earlier `Review.lean` oracle/agree theorem belongs to PR #41; this
deliverable only re-runs and compares, and does not claim independent audit.
- No TVL, yield or safety endorsement is stated or implied.

## Files and SHA-256

| File | SHA-256 |
| --- | --- |
| `README.md` | (this file) |
| `decision.crust` | `4ae5f2a72e66552cf28b01f6038268c845937923db754c04d2b57af1ebe3666e` |
| `emit_lean_cases.lean` | `7c58d5a61a823a2c88d16c47ada8ae6d7613d566392619d94ce12fb55d96201f` |
| `governance_cases.csv` | `a33b26c78e3dd97c319816d74b2998a56a2d5af412b12854be9e2a43df34ad48` |
| `table.py` | `d2baf43c41c8879758b08a5c8135156409a4907d79e18d4a7a287d4cbac8c3b8` |
| `results.json` | `c72af5023a2580e3e79537ccaa3bda459f89b5168e9686ca1d8018531776c98d` |

`--self-test` runs two negative controls: a flipped `reviewReady` row is
detected (row 0), and a stricter unanimous 3-of-3 model differs on 12 rows.

## AI disclosure, licence, DCO

Drafted with an AI agent (FreeMilk); the contributor re-ran every command and
re-checked the pins. Licence: Apache-2.0, as the rest of the repository. Each
commit carries a `Signed-off-by` line. Refs #826.
