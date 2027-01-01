# Percolator × Crust — Rootbit performance challenge

**Developer handoff · Dec 27, 2026**
**Status:** independent research challenge; no funded bounty or assignment is authorized by this file.

Goal: produce independently reproducible native Crust measurements on identical benign workloads, preserving all expected outcomes. Beat the reference with evidence, not with smaller or easier input sets.

## Start here

- Crust candidate research: https://github.com/Solizardking/percolator-crust/pull/42
- Rootbit reference: https://github.com/SrMessiSOL/percolator-rootbit/blob/16bd9ce6a71fe35dffa620a9dc89e2e1394b1f0c/lean_core/README.md
- Crust compiler: https://github.com/Solizardking/Crust
- Existing local comparison method: https://github.com/Solizardking/percolator-crust/pull/32

The pinned Rootbit report describes 869 local transactions, 830 strict matches (386 successes and 444 rejections); 39 are nonmatches. It has 17 fully covered selectors and one partial selector of 23. The benchmark is not a full protocol equivalence proof. The reference concerns the active Lean Core port, not the frozen Rust V16 port.

| Cohort | Rootbit reported CU | Lean reported CU | Rootbit reduction |
| --- | ---: | ---: | ---: |
| Matched successes (386) | 1,143,744 | 1,691,898 | 32.40% |
| Matched rejections (444) | 419,165 | 641,341 | 34.64% |

The owner's stretch targets are greater than 35.5% savings on successes and 38.2% on rejections, ideally at least 40% in both. Those percentages are goals, not attributed measurements from this revision. Hypothetical whole-cohort ceilings at 40% are 1,015,138 and 384,804 CU respectively. Do not report these targets as actual results.

## Phase 1: qualified independent LiteSVM replay

First finish the exact neutral, fictional inventory fixture in PR #42. It is not a Percolator implementation or a matched Rootbit candidate.

Pin the reviewed original fixture at commit 0611d7013d755a952b0c61f9e16afe4d0a45bec5:
- research/rootbit-lean-core-benchmark/neutral-fixture/units.crust
- research/rootbit-lean-core-benchmark/neutral-fixture/replay.py
- research/rootbit-lean-core-benchmark/neutral-fixture/receipt.json

Source SHA-256: 20726577fb0a5cf9f1d6f71d52d4edcabb59667d9ef924fda727ff4266e2d5d7
Compiler SHA-256: b1eef74c507092b239e5efc691868be360a9d2f5381a7f3ec807530655e41583

| Existing local evidence | Plain | Optimized |
| --- | ---: | ---: |
| ELF bytes | 1,008 | 920 |
| Instructions | 107 | 96 |
| Longest static path | 54 | 49 |
| Written Z3 rules | 6/6 | 6/6 |

ELF SHA-256:
- Plain: d35057504cbe4b060bb1000e7663286961347298e9f81d4e7e1f88b4c3625672
- Optimized: ae703e313f507e341abbbf1da9fa661daaed7bfcd8ffc2aabde34b9233e43d51

A separate independent compiler/model review reported 10,104/10,104 modeled execution matches (5,052 per build) and 12/12 written rules, using Z3 5.5.0, 84 symbolic paths and 970 queries. This establishes scoped modeled evidence only. Actual VM CU was not measured.

Use an isolated Linux or macOS environment with the Crust compiler, Z3 and a supported pinned LiteSVM runtime. Prefer the versions already used by the project; record the actual versions, source revision, architecture, and package hashes. Use no real keys or wallets. Inspect source and scripts before execution. The published compile-only replay command is:

    python3 research/rootbit-lean-core-benchmark/neutral-fixture/replay.py /path/to/Crust

Rebuild both configurations. Confirm the exact prior hashes or explicitly report a changed compiler/artifact as a new result. Run the same ordinary fictional inventory allocations, releases and standard stock-limit refusals through both ELF builds in local LiteSVM. Compare against an independent integer oracle, preserve the same inputs and expected outcomes for both, and require identical resulting state. Capture real VM-reported CU for each case and aggregate successful and ordinary rejected workloads separately. No real transactions, deployments, RPC, private keys or funds.

Provide a standalone replay harness for this neutral fixture and a portable JSON receipt. Verify the result twice with the same pinned corpus. If a dependency or CI is blocked, report what ran and what did not; do not substitute static instruction counts for measured CU.

## Phase 2: same-workload comparison

The neutral fixture cannot beat Rootbit's Percolator results by itself. Define a rights-cleared common subset of non-security-sensitive, synthetic arithmetic and ordinary bookkeeping operations, with a public independent reference and identical semantics for Crust and the comparator. Get the maintainer's scope review before implementing any protocol-specific port. This phase must not use live challenge transactions, existing deployed financial accounts, vulnerability reproduction, real trading, privileged actions or security-bypass logic.

Freeze the chosen benign workload and exact source/runtime/measurement pins before measuring. For any comparison report:
- Exact total cases for each implementation and the full eligible common-workload denominator.
- Success/rejection classifications, equivalent outputs and ordinary refusal outcomes; account for every mismatch, unsupported case, and not-run case.
- Actual VM CU per case with totals, mean, median, p90 and worst case, separated by outcome. Use identical VM, compute limit, instrumentation and setup exclusion rules. Report binary bytes separately; only compare equivalent coverage.
- No dropped checks, hard-coded benchmark answers, cherry-picked successes or relabeled failures.
- Reproducible builds, source/ELF/fixture hashes, compiler and VM pins, scoped proof receipt and independent replay.

A candidate clears this phase only if the matched benign common subset has complete expected-outcome agreement and actual lower aggregate CU. Report its own denominator and measured savings. It cannot be extrapolated to the 830 strict matches or 869 transactions without a separately reviewed and demonstrably equivalent full corpus.

## Deliverables

1. A scoped draft PR to https://github.com/Solizardking/Crust with submission files under research/percolator-performance/submissions/<github-login>/ (or a maintainer-approved existing path), referencing percolator-crust PR #42 and the exact benchmark pin. Include DCO sign-off, license attribution and AI assistance disclosure. Do not change the canonical ledger or existing receipts.
2. Reproducible neutral replay command, source pins, raw per-case measured CU, aggregate summary, proof scope and exact artifact hashes.
3. A one-page benchmark summary suitable for review with the community. Include an explicit "what was not tested" section.
4. A proposed common-subset benchmark design and the evidence needed to expand it. If the scope is approved, return actual matched results, not a planned improvement.

No bounty activation, payment or production deployment by this document. A payment commitment requires explicit maintainer approval and ledger reconciliation. Keep all existing contributor assignments intact. Do not send DMs; use the official public contribution workflow.

## Submit on the Crust GitHub

Fork the Crust repository, create a feature branch, add only your research source and evidence under the submission directory, commit with DCO sign-off (git commit -s), and open a draft PR against main. Use the title “Percolator performance challenge: independent neutral replay”. Link this challenge and PR #42; supply exact source/compiler/VM pins, actual test output and limitations. Ask the maintainer to review the scope before expanding. Do not post secrets or wallet details. An unfunded research submission is welcome; do not assume it creates a payout claim.
