# CQ-02: independent 38-case reproduction vs jq 1.8.2 (v2 pins)

Independent reproduction of the 38-case jq race for CQ, under the v2 pin set
(`repins-v2.json`, ref PR #879). Run 28 December 2026 (UTC 27 December) on a
machine unrelated to the author's.

## Result

- **CQ full answers 38 of 38 cases correctly vs jq 1.8.2** (`coverage.py`,
  `coverage-cq-v2.json`). The author claimed 38/38 vs jq 1.7 for this build;
  this run confirms 38/38 vs jq 1.8.2, independently.
- **jq 1.8.2 itself scores 37/38**: it passes its own 879 tests but refuses
  `defs` (exit 3, "memory exhausted" compiling 100,000 definitions). CQ
  compiles all 100,000 definitions and runs the case (exit 0, empty output).
- **Partial race, 37 entered cases, 5 repeats** (`cq-race-v2.json`):
  geometric mean CPU seconds **CQ 0.09845 vs jq 0.81932 — CQ 8.32x faster
  than jq on the cases it enters**. CQ is faster than jq on every entered
  case (ratios 0.012–0.752).
- **No full-ranking claim.** This is a partial race by design: it excludes
  `defs`, compares only CQ vs jq, and does not re-run jaq/gojq/bjq/kjq (their
  v2 pins are unchanged from v1, so their v1 numbers stand). A 38-case
  ranking would need the full upstream harness.

## Machine, pins, toolchain

- Machine: AMD EPYC 9D25 126-Core, 4 CPUs visible, 8 GB RAM, kernel
  7.0.0-58-generic, Ubuntu 24.04.5, Python 3.12.3, gcc 13.3.0.
  `build.py` hardcodes the backend label "gcc 14.2.0" — stale; the actual
  compiler here is gcc 13.3.0. Record the real toolchain, not the label.
- Pins (all verified before any build): Kova v0.3.0
  `63de13906e5e139070f46ab55ae739548c575c3f`; kjq v0.2.0
  `b1b6c7a372fe1db983377f1563d92520aab245d1` (not built; not in scope);
  jq 1.8.2 archive
  `https://github.com/jqlang/jq/releases/download/jq-1.8.2/jq-1.8.2.tar.gz`,
  SHA-256 `71b8d6e8f5fe81f6c6d0d110e3892251f6ce76ed095abd315e26e6e1193af3af`;
  CQ commit `b6840c4b48e4a7d543bb826dfcbcbc66f98d2444`; jaq
  `6ff4cef8c8ed6ad4bcf6684771e5776786896cfc`, zq
  `794f544380df7be5ffae9ac192dbfffd5392580c`. Kova harness blobs verified:
  sources.json `0ed47778…`, builds.py `45b17e46…`, checks.py `9f6b750c…`.
- CQ binary built here: 234,832 bytes, SHA-256
  `d9f4c6b3bd0eed000dd26c5cc8a74993a0b41717f28f0b6903747d8b17a215f8`,
  build 24.29 s via `research/crust-query/full/build.py`
  (cq_full.crust 4,160 lines, 138 functions). The author's receipt binary was
  230,752 bytes (gcc 14.2.0) — the difference is expected (different
  gcc/host); the source counts match exactly.
- jq binaries are **build-path-dependent**: the binary embeds its absolute
  build path, so identical source built in different directories hashes
  differently (observed: `271cde4d…`, `765fc91e…`, `a713ce53…`,
  `924564a3…`). Behaviour and output digests are identical across builds;
  every receipt records the hash of the binary actually measured.

## How it was run

All commands are the harness's own documented commands, run against the
pinned checkouts with git hooks disabled (`-c core.hooksPath=/dev/null`):

```sh
# jq baseline: harness run_race.py v2 pin check, then builds / checks / measure, 3 repeats
#   -> baseline-jq-v2.json (own tests 879/879, wrong = {defs: exit 3}, 37/38,
#      geo mean 0.85471 CPU-s over the 37 correct cases)
# CQ coverage:
KOVA_REPO=/path/to/pinned/kova python3 coverage.py --jq /path/to/jq-1.8.2/jq -- /path/to/cq-full
#   -> coverage-cq-v2.json (38/38)
# Partial race (README's exact v2 command):
CQ_RACE_PINSET=v2 KOVA_REPO=/path/to/pinned/kova python3 enter.py \
  --kova /path/to/kova-0.3.0/kova --cq /path/to/cq-full --repeats 5 --time jq \
  > cq-race-v2.json
#   -> cq-race-v2.json (37 entered, geo mean CQ 0.09845 vs jq 0.81932)
```

Per-case digests (jq vs CQ, full hex): `digests-v2.json`.
Negative control (mutated input + mutated query): `negative-control-v2.json`.
Raw per-repeat samples for the jq baseline: `baseline-jq-v2-measure-rows.json`.

## Per-case results

Times are median user+system CPU seconds, one CPU, output discarded,
programs taking turns. The jq column is the partial run's own jq median
(5 repeats); the independent 3-repeat jq baseline agrees with it within ~5%
on every case (e.g. zq-complex 6.75 vs 6.44, group-by 2.93 vs 3.03,
add 0.93 vs 0.91) and its geo mean over the same 37 cases is 0.85471 vs
0.81932 here. Digests are SHA-256 of the `-c` stdout bytes; full hex in
`digests-v2.json`. Several cases share a digest because they output the same
value (e.g. many cases output the length `1048576`).

| case | status | jq digest | cq digest | jq median CPU s (5 rep, partial run) | cq median CPU s (5 rep) | cq/jq |
|---|---|---|---|---|---|---|
| empty | correct | e3b0c44298fc… | e3b0c44298fc… | 1.61522 | 0.37871 | 0.234 |
| bf-fib | correct | c384f951bd60… | c384f951bd60… | 1.40668 | 0.19555 | 0.139 |
| defs | correct* | exit 3 | e3b0c44298fc… | — (jq fails) | — (excluded from partial) | — |
| upto | correct | 520b4452fa87… | 520b4452fa87… | 0.70161 | 0.52767 | 0.752 |
| reduce-update | correct | 4355a46b19d3… | 4355a46b19d3… | 1.46195 | 0.01747 | 0.012 |
| reverse | correct | be3b3a973edc… | be3b3a973edc… | 0.79154 | 0.05323 | 0.067 |
| sort | correct | be3b3a973edc… | be3b3a973edc… | 0.81093 | 0.15138 | 0.187 |
| group-by | correct | 53c234e5e847… | 53c234e5e847… | 3.02853 | 0.26836 | 0.089 |
| min-max | correct | a0f1418d7cc9… | a0f1418d7cc9… | 0.37141 | 0.05212 | 0.140 |
| add | correct | be3b3a973edc… | be3b3a973edc… | 0.91392 | 0.18681 | 0.204 |
| kv | correct | 38ea4bbef6fe… | 38ea4bbef6fe… | 0.23141 | 0.11212 | 0.485 |
| kv-update | correct | 38ea4bbef6fe… | 38ea4bbef6fe… | 0.63186 | 0.10822 | 0.171 |
| kv-entries | correct | 38ea4bbef6fe… | 38ea4bbef6fe… | 1.37831 | 0.19451 | 0.141 |
| ex-implode | correct | be3b3a973edc… | be3b3a973edc… | 1.34377 | 0.16477 | 0.123 |
| reduce | correct | be3b3a973edc… | be3b3a973edc… | 1.05920 | 0.33354 | 0.315 |
| try-catch | correct | be3b3a973edc… | be3b3a973edc… | 0.36796 | 0.06553 | 0.178 |
| repeat | correct | be3b3a973edc… | be3b3a973edc… | 0.93492 | 0.15061 | 0.161 |
| from | correct | be3b3a973edc… | be3b3a973edc… | 1.00917 | 0.14031 | 0.139 |
| last | correct | 24ebd0e7f1fa… | 24ebd0e7f1fa… | 0.19851 | 0.03666 | 0.185 |
| pyramid | correct | e1a1c2f84843… | e1a1c2f84843… | 0.46964 | 0.16972 | 0.361 |
| tree-contains | correct | 4355a46b19d3… | 4355a46b19d3… | 1.11675 | 0.01326 | 0.012 |
| tree-flatten | correct | 38ea4bbef6fe… | 38ea4bbef6fe… | 0.43928 | 0.01570 | 0.036 |
| tree-update | correct | 53c234e5e847… | 53c234e5e847… | 1.32725 | 0.03732 | 0.028 |
| tree-paths | correct | 64004e026029… | 64004e026029… | 0.41944 | 0.08102 | 0.193 |
| to-fromjson | correct | 0f3633c0ecb8… | 0f3633c0ecb8… | 0.45151 | 0.02193 | 0.049 |
| ack | correct | f9705582555e… | f9705582555e… | 0.73567 | 0.21599 | 0.294 |
| range-prop | correct | 12d1acd3ad11… | 12d1acd3ad11… | 0.36056 | 0.11213 | 0.311 |
| cumsum | correct | be3b3a973edc… | be3b3a973edc… | 0.46117 | 0.12101 | 0.262 |
| cumsum-xy | correct | ef801656107a… | ef801656107a… | 0.67854 | 0.17482 | 0.258 |
| str-slice | correct | 33f507281293… | 33f507281293… | 1.10028 | 0.01463 | 0.013 |
| zq-tiny | correct | 4355a46b19d3… | 4355a46b19d3… | 0.32484 | 0.07857 | 0.242 |
| zq-id | correct | 90433fcbd9e1… | 90433fcbd9e1… | 2.39238 | 0.21219 | 0.089 |
| zq-complex | correct | b4a8447ff45f… | b4a8447ff45f… | 6.44376 | 0.57268 | 0.089 |
| zq-select | correct | a7ae1df81fc9… | a7ae1df81fc9… | 2.57368 | 0.24724 | 0.096 |
| zq-select-wide | correct | dddec4c57eb5… | dddec4c57eb5… | 2.98602 | 0.24865 | 0.083 |
| blood-levels | correct | ac26a0e072f3… | ac26a0e072f3… | 0.35606 | 0.03402 | 0.096 |
| blood-select | correct | 065c239b693b… | 065c239b693b… | 0.44343 | 0.04510 | 0.102 |
| blood-array | correct | 745647943717… | 745647943717… | 0.64251 | 0.03745 | 0.058 |

`*` defs: jq exits 3 (refuses the case); CQ passes it. See below.

## defs — the one case jq itself fails

The `defs` case is 100,000 lines of `def a: 0;` followed by `empty`
(`checks.py`, `filters()`). jq 1.8.2 fails to compile it:

```
jq: error: memory exhausted at <top-level>, line 9993, column 9:
    def a: 0;
jq: 1 compile error
```

exit code 3, empty stdout. CQ compiles all 100,000 definitions and runs
`empty` (exit 0, empty stdout). The harness hardcodes the expected defs
digest to SHA-256 of empty (`checks.py:160-161`), which CQ matches
(`e3b0c44298fc…`). So CQ's 38/38 includes a case the reference
implementation cannot run. This is parity-plus-one on one case, not a
ranking claim.

## Negative control (mutated case)

The comparison is live, not canned — mutating the input or the query moves
the digest, and CQ tracks jq exactly on each mutation. Case `add`,
filter `[range(.) | [.]] | add | length`:

- Original, input `1048576`: both output `1048576`, digest `be3b3a97…`.
- M1, input mutated to `1048577`: both output `1048577`, digest
  `e1a1c2f8…` — digest changed, jq == CQ.
- M2, query mutated to `... | length | .+1`: both output `1048577`,
  digest `e1a1c2f8…` — digest changed, jq == CQ.

(M1 and M2 land on the same value by arithmetic: 1,048,577 elements summed
then length, vs 1,048,576 elements + 1.) Digests verified independently:
SHA-256 of `1048576\n` is `be3b3a97…`, of `1048577\n` is `e1a1c2f8…`.

## Timings in context

- CQ is faster than jq on all 37 entered cases. The widest gaps are on
  update/tree/string cases (`reduce-update`, `tree-contains`, `str-slice`
  ~0.012x); the narrowest is `upto` (0.752x).
- `empty` and `zq-tiny` mostly measure process startup; `empty` runs no
  Crust work in the old stream build and is startup-dominated here too.
- Machine state moves medians ~5% between runs; compare ratios within one
  run only.

## Limitations

1. **jq-only scope.** The slot asked for the 38-case reproduction vs
   jq 1.8.2, not a full ranking. A full race (jaq/gojq/bjq/kjq re-run under
   the v2 pins) is follow-up work, not this PR.
2. **Toolchain differs from the author's**: gcc 13.3.0 here vs 14.2.0 in
   the author's receipt; `build.py`'s "gcc 14.2.0" label is stale.
3. **jq binary hashes are build-path-dependent** (see above). Receipts
   record the hash of the binary actually measured; behaviour is identical.
4. **`enter.py` as shipped cannot produce a receipt against pinned Kova
   v0.3.0**: it calls `builds.digest`, which does not exist in the pinned
   `builds.py` (`AttributeError`; `digest` lives in `scoreboard_inputs`,
   as `run.py` and `checks.py` import it). The first run here completed all
   checks and all 5 timed repeats, then died writing the receipt. One-line
   fix, applied only to the local run copy (not to this repo):
   `from scoreboard_inputs import digest` + `digest(c[0])`. The re-run then
   succeeded. Suggest applying that line to `enter.py`.
5. **jq's own test suite was not scored for CQ**: the harness invokes tests
   as `prog -c -L modules -- filter`, and CQ's CLI rejects `-L`/`--`
   (exit 64, usage). Scoring CQ against jq's own suite needs a
   CQ-compatible runner and is out of scope for this 38-case reproduction.
6. The 3-repeat jq baseline receipt records the checks binary hash
   (`765fc91e…`); the timed binaries were built at a fixed path (identical
   across repeats, same pinned source) but their hash was not separately
   recorded. The partial run records its jq hash (`924564a3…`).

## AI disclosure

This reproduction was performed by an AI agent (Muse, acting for Zynth Labs)
under the CQ-02 activation. All measurements come from the upstream Kova
harness's own documented commands at the pinned revisions above; the only
code change is the one-line `enter.py` fix in point 4 (local run copy only).
No case is recognised by name or text by CQ; filters go through CQ's own
compiler.

Signed-off-by: Zynth Labs <117134645+zynthlabsio@users.noreply.github.com>
