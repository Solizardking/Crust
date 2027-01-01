# CV-GP-03: Qualification dashboard accessibility

Slot: CV-GP-03 (#1123, 0.25 SOL equivalent, deadline 6 January 2027).
Selection: https://github.com/Solizardking/Crust/issues/1123#issuecomment-8196214804
(owner-approved selection for creasylol, 2026-12-29T18:49:25Z).
Activation: ledger PR #1167 merged 2026-12-29T18:52:16Z
(https://github.com/Solizardking/Crust/pull/1167); work started only after
that merge. One active slot total; the mutually exclusive requests CV-GP-04
#1124, CV-GP-05 #1125, PO-GP-01 #1126 and PO-GP-02 #1127 were stood down.
Reward is unpaid and not escrowed; claims only through
https://crust.trade/claim under existing terms.

Pinned source revision (exact, the activation merge commit):
`5b42a35af148e99447217f97f99bf9239982e484`
https://github.com/Solizardking/Crust/commit/5b42a35af148e99447217f97f99bf9239982e484

## What this is

A static, fully offline mock qualification dashboard (`dashboard.html`, one
self-contained file, no external resources) using eight invented status
records — two each of pass, fail, unknown and not-run. It exists to show the
states accessibly, not to qualify anything: no network, no operational
controls, no runtime or consensus claims, and a fictional-records notice in
the title, header and footer.

Accessibility properties, each machine-checked by `check_dashboard.py`:

- Landmarks (`header`, labelled `nav`, `main`, `footer`), a skip link to
  `#main`, `lang="en"`, and a descriptive title/caption.
- Full keyboard path with native links/buttons only, no traps, and a thick
  `:focus-visible` outline; `prefers-reduced-motion` respected.
- Status is text plus a symbol (✓ Pass, ✗ Fail, ? Unknown, — Not run),
  never colour alone. Unknown (no verdict) and not-run (never started) are
  distinct states, explained in the legend, and neither can be read as pass.
- Filter buttons carry `aria-pressed` (exactly one pressed), the group is
  labelled, hidden rows use the `hidden` attribute so they leave the
  accessibility tree, and a polite live region announces the shown count.
  With JavaScript disabled every record simply stays visible.
- Table headers all carry `scope="col"`/`scope="row"`.

## Deliverables

- `dashboard.html` — the mock dashboard.
- `check_dashboard.py` — stdlib-only offline checker (no network imports or
  calls). Fails loudly (exit 1) on external references, network APIs, forms,
  missing landmarks/skip link/focus style/labels, missing or conflated
  unknown/not-run states, unscoped table headers, or a missing
  fictional-records notice.
- `test_dashboard.py` — 9 unit tests: the real dashboard passes, plus
  negative controls (external script, `fetch(`, unknown removed, not-run
  removed, skip link removed, unscoped `th`, fictional framing removed, two
  filters pressed).
- `manifest.json` — deterministic manifest (schema
  `crust-cvgp03-dashboard/1`): pinned source revision and every file in this
  directory except itself and `SHA256SUMS`, sorted by path, with
  `size_bytes` and `sha256` per file.
- `receipt.json` — commands run for this submission and their results.
- `SHA256SUMS` — SHA-256 of every file in this directory except itself.

## Reproduce (offline, Python 3 stdlib only)

```sh
cd research/cvgp03-qualification-dashboard-accessibility
python3 -m unittest test_dashboard -v
python3 check_dashboard.py
sha256sum -c SHA256SUMS
# then open dashboard.html in any browser — no server or network needed
```

## Pass / fail / not-run

- Pass: 9/9 unit tests; checker prints
  `OK dashboard.html: landmarks, skip link, focus, labels, 8 fictional records, pass/fail/unknown/not-run text states, offline (no external refs)`;
  `sha256sum -c SHA256SUMS` all OK.
- Negative controls: each mutation in `test_dashboard.py` makes the checker
  fail for the named reason (see test names).
- Fail: none.
- Not run, stated plainly: no real assistive-technology or disabled-user
  testing (automated markup checks do not replace it — independent review is
  invited on exactly this leg); no browser screenshot (the file is static and
  the checker covers the markup contract); repo-wide test suite (additive
  package only); any network, runtime, signing or deployment.

## Limitations

All records are fictional; nothing here qualifies or disqualifies anything
real. The checker verifies markup properties, not lived accessibility:
contrast in a given user theme, screen-reader verbosity and cognitive load
still need human review. Hashes prove byte identity against the manifest,
not that the dashboard is good. No signatures/attestations are included;
provenance rests on the pinned commit, the selection comment and the
activation ledger above.

AI assistance disclosed: this package was prepared with AI assistance under
the account holder's direction; DCO Signed-off-by is on the delivery commit.
