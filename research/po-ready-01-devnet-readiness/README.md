# PO-READY-01 · Independent Devnet readiness dossier (offline)

Slot PO-READY-01 (#1203), owner-approved sole next slot, activation ledger merged
2026-12-31T00:54:00Z. 0.25 SOL equivalent, unpaid, not escrowed, deadline 2027-01-06.
Pinned commit: `cbdb1c9cf36d051d00bddeafb47f3a57ec149231`.
**Overall: NO-GO for Devnet / live / production. This is a dossier, not a readiness claim.**
No implementation, deployment, live operations, signing, or funds.

## Problem → Solution → Impact
Problem: M14/M15 evidence mixes fixture, reported, and reproduced claims; a reader can
easily over-read local success as Devnet readiness. Solution: a claim-by-claim gate
matrix over exact pins (path, bytes, SHA-256 in `manifest.json`) with a fail-closed
checker. Impact: any gate marked ready without pinned evidence, or with open blockers,
is flagged mechanically instead of by opinion.

## Gate matrix
| Gate | Verdict | Basis (pinned) | Blockers |
|---|---|---|---|
| Local fixture persistence | PARTIAL | M14 genesis verified; owner ARM64 receipt `simulated_update_persisted=false`, fresh ledger per launch | restart/recovery receipt |
| Source authentication | NO-GO | M15: no price source authenticated by a compiled program; M14 timestamps rebased fixture | unmodified authenticated update + binding proof |
| Independent runtime replay | NOT_RUN | owner run reported; artifact-hash inspection ≠ fresh execution | independent replay, second host |
| CI | NOT_RUN | M15: hosted checks not started (billing lock); local offline pass ≠ hosted CI | hosted CI green on pinned commit |
| Devnet readiness | NO-GO | M15 release NO-GO; no Devnet evidence in pinned set | all above + owner approval + independent review |

## Independent offline reproduction (this run)
- `python3 research/percolator-oracle/m15/manifest.py` →
  `61 files and 25 claims hold: failed=2 missing=3 not_run=2 reported=6 reproduced=12`
- `python3 -m unittest discover -s research/percolator-oracle/m15` → 5 tests OK
- `python3 research/po-ready-01-devnet-readiness/checker.py` → 10 pins, 5 gates OK
- `python3 -m unittest discover -s research/po-ready-01-devnet-readiness` → 13 tests OK,
  incl. negative controls: ready-without-evidence, tampered pin, unpinned evidence,
  overall GO with blocked gates, duplicate/missing gate identities, unknown verdict,
  changed pinned commit, ready on irrelevant pinned evidence only, relabeling all frozen
gates READY while clearing blockers, substituted pin identities.

## Limits
Pins prove the files are the ones reviewed, not that their claims are true. M16 has no
directory in the pinned tree; nothing here relies on it. Runtime, CI, and Devnet gates
remain open exactly as recorded above.

AI disclosure: prepared with AI assistance; DCO sign-off on the commit.
