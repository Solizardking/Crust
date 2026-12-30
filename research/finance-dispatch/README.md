# Finance: routing-only CU experiment

This opt-in research candidate does not change the shipping compiler, supported ABI,
proof registry or any historical benchmark receipt. It compares exact bytes built
from Crust main `5388c5a97fe915d1293424c1e5c1911499200539` and only accepts the
published 14-op Finance ELF with SHA-256
`ebf25f9bc57e8c9a041debb11b0ed428e2e4cecd97845fa6d37bd2cd8bde36b7`.

## Result

The original high-opcode dispatch checks a range, branches back to a chain of
five `jne` tests, then branches to the selected body. Four operations can save one
instruction. The experimental rewrite replaces those dispatch tests with direct
equality branches, relocates preserved branches and internal calls, and deletes
one net instruction. The input guard, opcode 10 path, low-opcode dispatch,
arithmetic and account writes are not changed. A wrong baseline digest is refused.

| Local paired workload | Existing Crust | Candidate |
| --- | ---: | ---: |
| ELF bytes | 9,952 | 9,944 |
| 7,891 accepted cases, mean CU | 93.2118 | 92.8996 |
| 6,109 rejected cases, mean CU | 48.1727 | 47.9211 |
| Wrong results | 0 | 0 |

14,000 paired inputs, 1,000 per named opcode, with accepted/rejected inputs
checked against the independent Python integer reference. Four additional unknown
opcode cases refused with unchanged account bytes. No sampled CU regressions.
Vesting, Rent Transition, Compute Budget and Block Fit save one CU on every
sampled path, including refusal. The other ten operations are unchanged. This is
an incremental 0.335% reduction in mean accepted CU on this particular mixed
workload, not a competitive breakthrough. The candidate ELF SHA-256 is
`87268d3049fbe5fffbc1f1152ae7f359bb756dfa32f39821f52f3b37f6870107`.

The test checks every preserved instruction and branch/call target, then proves
that dispatch on every 64-bit opcode (excluding 10, whose original fast path
never enters this dispatch) reaches the equivalent old body or identical reject
code. Z3 5.5.0 reported UNSAT for a routing discrepancy. This is a scoped
control-flow result, **not** an end-to-end compiler equivalence or complete
financial arithmetic proof. Separate exact-ELF recheck of the three previously
proved opcodes: Block Capacity (9 paths) and unknown opcode (2 paths) proved;
Vault Coverage (7 paths) originally returned **UNKNOWN** due to a 180s per-query
solver timeout (316s whole proof). Preserve that direct result in `proof-recheck.json`.

The new composed recheck closes this timeout without narrowing inputs or
changing the original specification: four universal Z3 lemmas establish the
192-bit sum/checked-subtraction relationship, a fifth query checks the original
accept predicate and all six output words against that equivalent spec, and the
existing sBPF model checks the exact candidate bytes. All five negated algebraic
obligations are UNSAT; all 18 paths (Vault 7, Block Capacity 9, unknown opcode 2)
are proved. Two independent process runs of `prove_composed.py` produced
byte-identical `proof-composed.json` (SHA256
`2e65a3614c5d2a2e2dabec216bb402bc90bba1b367c84f36acafcd26e6d868bb`).
This is exact-ELF correspondence in the existing model under canonical ABI only;
not an independent audit of the model or the whole 14-op program. Independent
review, DCO, CI and same-corpus benchmark remain before promotion. No live
network, deployment or funds.

## Reproduce

Python 3.12.16 on Linux x86-64; `solders==0.29.0`, `z3-solver==5.5.0.0`.
From the repository root (with those local dependencies installed):

```sh
PYTHONPATH=. python -m unittest discover -s research/finance-dispatch -v
PYTHONPATH=. python research/finance-dispatch/replay.py --output /tmp/finance-dispatch.json
cmp /tmp/finance-dispatch.json research/finance-dispatch/receipt.json
# Historical direct proof script exits nonzero if any query remains unknown.
PYTHONPATH=. python research/finance-dispatch/prove.py
# Composed recheck of the unchanged wide-sum spec:
PYTHONPATH=. python research/finance-dispatch/prove_composed.py > /tmp/finance-composed.json
cmp /tmp/finance-composed.json research/finance-dispatch/proof-composed.json
```

The replay refuses overwrite of an existing output. It uses only the local
synthetic LiteSVM reference harness, not RPC. `receipt.json` records paired means,
per-operation p95/max, full result and input digests, and unknown opcode controls.
The `Pair` harness labels its two lanes `crust` and `rootbit`; for this experiment
both lanes are Crust builds. It does not run Rootbit.

## Competitive next step

The [published Rootbit 3.5 comparison](../../native/receipts/finance-full-14-op-rematch.json)
is 110.4091 vs 139.8631 CU over 140,000 accepted examples; Rootbit still has the
smaller ELF (8,392 bytes). The [joint benchmark proposal](../../docs/rootbit-joint-finance-replay.md)
notes a newer Rootbit development result of 108.21725 CU / 6,688 bytes on a different
corpus, and its source/corpus/build pins are not established here. Do not compare
this mixed 14,000-case experiment directly with either result. Repeat the pinned
accepted and rejected common corpus using both separately built competitor
artifacts and the same VM; report per-op deltas, byte size, errors and independent
replays, including any losses. Further targets are shared arithmetic helpers,
spill elimination and size work; no claim of superiority across all programs.

Promote this candidate into the normal emitter only after owner review, full
independent reproduction, exact-ELF proof rechecks and new same-workload benchmark
receipts. Preserve the previous baseline and all proof/checker pins. Do not use
an old proof receipt to certify new executable bytes.

AI-assisted exploratory optimization; maintainer DCO and independent review pending.
