# Crust Perps × Imperial: evidence index

**Snapshot: 2026-12-27.** Independent research, not an Imperial partnership, integration announcement, trading service or deployed-code proof. All current execution evidence concerns fictional offline fixtures. The objective is to help Solana perpetuals users benefit from less compute, lower execution overhead, faster transactions and, above all, hardened, formally verifiable software. Actual user fee or latency savings are not yet measured.

This document is the machine-checked evidence index for the ten Perps × Imperial bounty lanes. It succeeds the 2026-12-27 progress snapshot (PR #889) and differs from it in one way that matters: every lane row below is generated from, and continuously checked against, the canonical ledger and the artifacts actually present in this repository. A lane whose replay evidence is not in this tree is marked **evidence-missing** — never given a plausible-looking path.

## How to verify this index

Run the stdlib-only checker (Python 3, no dependencies beyond `git`):

```
python3 scripts/check_perps_evidence_index.py
```

The checker fails closed. It exits non-zero and names the lane if:

- any lane's `status`, `stage` or `contributor` differs from `bounties/ledger.json`;
- a lane marked `present` names an artifact path that does not exist in this tree;
- a recorded commit SHA does not resolve to a commit in this repository, or is not the most recent commit touching the recorded artifact (stale pin);
- a lane marked `evidence-missing` claims any artifact path or SHA;
- the index does not cover exactly the ten ledger lanes PERPS-01…05 and IMP-01…05.

The ledger is authoritative and is not edited by this index. Acceptance does not mean payment or escrow; claims only through [crust.trade/claim](https://crust.trade/claim) under the original published terms; no DMs.

## Shared foundation evidence

The merged foundations [#723](https://github.com/Solizardking/Crust/pull/723), [#724](https://github.com/Solizardking/Crust/pull/724) and [#769](https://github.com/Solizardking/Crust/pull/769) provide a common fixed-point accounting record schema, explicit units and provenance, checked numeric arithmetic, ABI exports, deterministic replay and read-only schema/evidence discovery in Crust MCP. The shared local LiteSVM receipt below is foundation evidence for the three arithmetic kernels; it is **not** per-lane delivery evidence and is not attributed to any single lane.

| Kernel | ELF bytes | Observed CU |
| --- | ---: | ---: |
| Imperial wide fee | 1,544 | 31–36 |
| Crust Perps fee floor | 1,560 | 37–70 |
| Crust Perps funding floor | 1,656 | 48–81 |

Ten cases across three kernels matched their interpreter checks; full multi-function accounting/event models are not yet supported by this sBPF lowering path. No production fees, network latency, venue performance or full-program proof are established by these observations. (Receipt: `research/crust-perps/receipts/litesvm.json`, pinned in the machine-readable index below.)

## Lane evidence index

Statuses are quoted **exactly** as `bounties/ledger.json` records them (`status` / `stage`). "Artifact commit" is the most recent commit in this repository that touched the artifact — the pin the checker re-derives on every run.

| Lane | Issue | Ledger status | Stage | Contributor | Evidence | Artifact | Artifact commit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PERPS-01 | #759 | active | activated_pr_pending | Mamco1ntrg | evidence-missing | — | — |
| PERPS-02 | #760 | active | activated_pr_pending | gkoike-mainu | evidence-missing | — | — |
| PERPS-03 | #761 | accepted | accepted_awaiting_address | GalleylaCryptoCurrancy | present | `research/crust-perps/perps-03-replay-receipts/results.json` | `d103a7c6` |
| PERPS-04 | #762 | open | open_for_activation | — | evidence-missing | — | — |
| PERPS-05 | #763 | accepted | accepted_awaiting_address | webski101 | evidence-missing | — | — |
| IMP-01 | #764 | active | activated_pr_pending | bebek22-jpg | evidence-missing | — | — |
| IMP-02 | #765 | open | open_for_activation | — | evidence-missing | — | — |
| IMP-03 | #766 | accepted | accepted_awaiting_address | eliviafiaa-ai | evidence-missing | — | — |
| IMP-04 | #767 | accepted | accepted_awaiting_address | deveshreddyp | present | `research/imperial-crust/IMP-04-results.md` | `581aa8ab` |
| IMP-05 | #768 | accepted | accepted_awaiting_address | franklin52448-max | present | `research/imperial-crust/IMP-05-results.md` | `635f8f32` |

Why the seven evidence-missing lanes are missing — stated plainly, per lane:

- **PERPS-01** — delivery is in unmerged PR [#839](https://github.com/Solizardking/Crust/pull/839); no replay artifact from that delivery exists in this tree.
- **PERPS-02** — synthetic accounting parity submission still pending; nothing delivered to this tree.
- **PERPS-04** — lane is open with no contributor selected; no delivery exists.
- **PERPS-05** — acceptance evidence was recorded in an [issue #763 comment](https://github.com/Solizardking/Crust/issues/763#issuecomment-8099851558); the underlying replay artifacts were not landed in this tree.
- **IMP-01** — delivery is in unmerged PR [#785](https://github.com/Solizardking/Crust/pull/785); the in-tree `research/imperial-crust/receipts/docs-pins.json` is foundation-pack material and is not attributed to this lane.
- **IMP-02** — lane is open with no contributor selected; the in-tree `normalize.*` files are foundation-pack material, not a lane delivery.
- **IMP-03** — delivery is in unmerged PR [#789](https://github.com/Solizardking/Crust/pull/789); the in-tree `costs.*` files are foundation-pack material and are not attributed to this lane.

Totals, from the ledger: ten slots at 0.25 SOL each (2.50 SOL); five accepted (1.25 SOL), three active (0.75 SOL), two open (0.50 SOL), zero paid. Deadline: January 6, 2027, under original published terms.

## Machine-readable index

The block below is the source the checker verifies. Edit the table above and this block together; the checker treats any divergence from the ledger or the tree as a failure.

<!-- perps-evidence-index:v1 -->
```json
{
  "schema": "perps-evidence-index/v1",
  "ledger": "bounties/ledger.json",
  "lanes": [
    {"lane": "PERPS-01", "issue": 759, "status": "active", "stage": "activated_pr_pending", "contributor": "Mamco1ntrg", "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "PERPS-02", "issue": 760, "status": "active", "stage": "activated_pr_pending", "contributor": "gkoike-mainu", "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "PERPS-03", "issue": 761, "status": "accepted", "stage": "accepted_awaiting_address", "contributor": "GalleylaCryptoCurrancy", "evidence": "present", "artifact_path": "research/crust-perps/perps-03-replay-receipts/results.json", "artifact_commit": "d103a7c62c6fd1b54cd391646e0097e35c086c6c"},
    {"lane": "PERPS-04", "issue": 762, "status": "open", "stage": "open_for_activation", "contributor": null, "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "PERPS-05", "issue": 763, "status": "accepted", "stage": "accepted_awaiting_address", "contributor": "webski101", "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "IMP-01", "issue": 764, "status": "active", "stage": "activated_pr_pending", "contributor": "bebek22-jpg", "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "IMP-02", "issue": 765, "status": "open", "stage": "open_for_activation", "contributor": null, "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "IMP-03", "issue": 766, "status": "accepted", "stage": "accepted_awaiting_address", "contributor": "eliviafiaa-ai", "evidence": "evidence-missing", "artifact_path": null, "artifact_commit": null},
    {"lane": "IMP-04", "issue": 767, "status": "accepted", "stage": "accepted_awaiting_address", "contributor": "deveshreddyp", "evidence": "present", "artifact_path": "research/imperial-crust/IMP-04-results.md", "artifact_commit": "581aa8abbf34d6057b8bcc16281f98332d2ee982"},
    {"lane": "IMP-05", "issue": 768, "status": "accepted", "stage": "accepted_awaiting_address", "contributor": "franklin52448-max", "evidence": "present", "artifact_path": "research/imperial-crust/IMP-05-results.md", "artifact_commit": "635f8f32593287a315fe20611277cc0105471fa3"}
  ],
  "shared": [
    {"name": "litesvm-kernel-receipt", "artifact_path": "research/crust-perps/receipts/litesvm.json", "artifact_commit": "3dd218b552053b51c348f6dbcf7812ae57c57c1e"}
  ]
}
```

## Next engineering milestones (proposed, not funded or assigned)

1. Land the missing lane evidence in-tree: on merge of #839, #785 and #789, add each delivery's replay artifact under its lane's research directory and flip that lane to `present` with its pin — the checker will refuse the flip until the artifact and pin are real. For PERPS-05, land the accepted delivery's artifacts the same way.
2. Resolve the existing review queue: exact-head review of #785 and #839, preserve all existing manifest pins, and reconcile #789's already accepted scoped evidence with its unmerged change through a clean contributor refresh. Hosted CI failures remain distinct from local checks.
3. Complete PERPS-02, select one eligible developer per open lane, and keep original eligibility and reward terms. PERPS-04 should compare identical synthetic workload and outcomes with separate cold load, parse, arithmetic, replay and serialization measurements. IMP-02 should preserve absent, null and explicit zero as distinct states and document units.
4. Extend reviewed Crust accounting models into compiler-produced, locally replayable native programs. Publish independently reproducible CU, ELF size, toolchain, input/output hashes, and checked scope. Compare an equivalent pinned baseline before making any speedup or cost claim.
5. Develop scoped mathematical specifications for conservation, rounding, authorization boundaries and state-transition correctness using independent references and formal checking. Keep proof assumptions, source and emitted-byte correspondence, and unproved portions explicit. A passing fixture or model proof is not a proof of an entire deployed protocol.
6. Prepare an independent review package and read-only demo in Studio/MCP using fictional records only. Collaborate with interested ecosystem teams on public documentation, reproducible evidence and a separately scoped, authorized evaluation before any deployment or live integration is considered.

No live APIs, order execution, signing, wallets, funds, exploitation or production changes are in this update. No automatic bounty activations, accepted-slot changes, or payouts. Public research discovery: [crust.trade](https://crust.trade). AI-assisted documentation; the only new computation in this update is the index checker run recorded in the pull request.
