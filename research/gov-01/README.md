# GOV-01 — independent offline Lean replay of the Percolator governance advisory model

Read-only, offline, fictional research for the GOV-01 slot (#822). A fresh
replay of the isolated advisory model in Percolator × Crust PR #41, pinned at
`b52ebca693586ebba8f1c7ddb6f96cde0b59176f`, with the six named theorem
statements, the 162 fictional fixture outcomes, and the stated model boundaries.

No affiliation, no safety endorsement, no live protocol inspection, no wallets,
transactions, signatures or authority changes.

## Source pin

- Repository: `Solizardking/percolator-crust`, PR #41, head commit
  `b52ebca693586ebba8f1c7ddb6f96cde0b59176f`, path `research/governance-lean/`.
- `Governance.lean` — sha256 `35a0458538a1c00762b6b141ce6e737b3bf3de92da8f49ac9487da9ccd50c764`
- `Review.lean` — sha256 `5d6650ee97a2a3e54375901dd6d15fe7fd4d38e0ffa8257715c2c10548628f6a`
- `README.md` — sha256 `4c3c9955492aebfbf7ff208bc0d2e8f5b2f6820c9ce8a5fef0225d73cfa53eaa`
- `REPLAY.md` — sha256 `a587e125f6792fd7aa40303bd69166d0cb0753b3c33f0d08aa67ae88a353a54f`

The PR's `REPLAY.md` cites an earlier commit `728dcc59…`; the PR head
`b52ebca…` carries a `Governance.lean` with the same SHA-256, and this replay
confirms the same results on that pinned head.

## Toolchain

- Lean 4.36.0, x86_64-unknown-linux-gnu, commit `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` (Release), installed with elan.
- Python 3.12.3 (stdlib only), Linux x86_64.
- Replay date: 2026-12-27 (UTC).

## What the replay does

`replay.py` downloads the four pinned files into a fresh temporary directory,
verifies each SHA-256 against the pin above (refuses to continue reporting ok
if any differs), then runs, in that directory:

```sh
lean -o Governance.olean Governance.lean
LEAN_PATH=. lean -o Review.olean Review.lean
LEAN_PATH=. leanchecker Review
```

It then checks every `#print axioms` line of the six named theorems, checks that
`Review.lean` prints `162` (case count), `14` (ready-for-human-review cases) and
`true` (all 162 agree with the separate pairwise reference and display status),
and records exit codes, timings, SHA-256s and the full logs.

```sh
python3 research/gov-01/replay.py --logs research/gov-01/logs --json research/gov-01/results.json
python3 research/gov-01/replay.py --self-test
```

The two self-test negative controls are passing: tampered files fail the pin
check, and a missing axiom line is reported as a failed check.

## Result (this replay)

All three commands exited 0 (governance 1.29 s, review 1.10 s, leanchecker
0.86 s). No differences were found in the six named theorem statements or in
the 162 fictional fixture outcomes.

| Named theorem | Axioms reported | Matches PR #41 README |
| --- | --- | --- |
| `CrustGovernance.yesCount_bounded` | none | yes |
| `CrustGovernance.ready_requires_endorsement` | `propext` | yes |
| `CrustGovernance.ready_requires_review_window` | `propext` | yes |
| `CrustGovernance.withdrawn_not_ready` | `propext` | yes |
| `CrustGovernance.single_yes_not_endorsed` | `propext, Quot.sound` | yes |
| `CrustGovernance.ready_iff_display` | `propext, Quot.sound` | yes |

- Fictional fixtures: 162 cases (3 seats × 3 votes × withdrawn false/true × `now` 9/10/11, `reviewAfter = 10`).
- `reviewReady` true for 14 of 162; `allAgree = true`; display status agrees with the four-state model.
- Kernel replay: `leanchecker Review` exit 0, no output (`logs/leanchecker.log` holds the single newline).
- Complete logs: `logs/governance.log` (5 axiom lines), `logs/review.log` (the three `#eval` outputs and the sixth axiom line), `logs/leanchecker.log`. `results.json` records the checks, hashes, versions and timings.

## Model boundaries review (reading of the pinned README)

The pinned `README.md` keeps the advisory model and the human-managed multisig
layer separate, in my reading:

- It states community proposals are **non-binding recommendations** with three
  fictional seats and a two-seat advisory endorsement plus review window, and
  that **a community vote is never sufficient authority for a real treasury
  operation**.
- It names Squads as the proposed independently operated, human-controlled
  multisig layer, confirms the 2-of-3 threshold is illustrative only, and says
  actual membership, threshold and permissions are neither established nor
  changed by the model.
- It scopes the artifact explicitly as "not a voting escrow replacement yet, a
  Squads integration, a financial authorization primitive, or deployed
  software", and keeps an explicit next-review gate before any test-module
  replacement.

Official Squads documentation (public pages, accessed 2026-12-27):

- `https://docs.squads.so/main/additional-resources/advanced-security-best-practices`
  now redirects to `https://docs.squads.xyz/introduction`, which describes a
  multisig as an account controlled by multiple keys with configurable
  permissions and **approval thresholds**: "With a threshold of 2 or more, no
  single key can approve an action alone".
- `https://docs.squads.xyz/getting-started/how-squads-works` describes the
  proposal lifecycle (create, review, approve or reject, execute), roles
  (Proposer, Voter, Executor), onchain-enforced thresholds, and programmable
  policies: **spending limits** that skip approval up to a limit and **time
  locks** that add a mandatory delay between approval and execution.

The model's two-seat endorsement and `reviewAfter` window are an advisory
display rule only: no execution stage, no roles, no spending limits, no
onchain enforcement, and no real Squad is read or changed. The README's wording
is clear about this separation; a minor ambiguity is that "review window"
could be read next to Squads "time locks", though the model's `reviewReady`
returns a Bool display status and no transaction.

## Limitations

- One fresh replay on one machine and one toolchain version (Lean 4.36.0);
  this is not an independent third-party audit and not a new proof of Lean's
  kernel. `leanchecker` exit 0 is the kernel replay; the axiom check reads the
  printed axiom lines and source text.
- The replay confirms the stated statements and printed fixture outcomes; it
  does not re-derive new theorems and does not test compiled bytes or any
  deployed program.
- Squads documentation is a public web page read on 2026-12-27; its wording may
  change later. No Squads account, program or authority was inspected.
- No TVL, yield or safety endorsement is stated or implied.

## Files and SHA-256

| File | SHA-256 |
| --- | --- |
| `README.md` | (this file) |
| `replay.py` | `7f8652d1cb02c121190a12281a2c035d286fb37ccc30a3a1df57f5fa7d5ad6e1` |
| `results.json` | `fb394996f3df72ef53410c535e435d49437d2f180a8a88d5229ccbe380bcc309` |
| `logs/governance.log` | `d93fb01a9929a4d1e430ae0db1e20a8aec0b2f914e90b55340c98a8ea466b6ea` |
| `logs/review.log` | `0024f31e3b916fe622893b5c7335a32339d6139d12db8b358d15ae3899f51a43` |
| `logs/leanchecker.log` | `01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |

## Licence, DCO, AI disclosure

Licence: Apache-2.0, as the rest of the repository. Drafted with an AI agent
(FreeMilk); the contributor re-ran the replay, read the cited pages and
re-checked the pins. Each commit carries a `Signed-off-by` line. Refs #822.
