# The 38-case jq race: baseline and CQ's entry plan

The "jq in 6 languages" chart comes from Kova's
[`bench/build_vs_run`](https://github.com/kovalang-org/kova/tree/main/bench/build_vs_run). That harness pins every
contender and defines all 38 cases. This folder reruns it on our machine and tracks how far CQ is from entering.

## Baseline

One repeat on two cores of a 2.1 GHz Xeon, 25 December 2026. Times are CPU seconds, and Run is the geometric mean over 38 cases with
the harness's penalties for wrong answers. The last column is Kova's published figure on a Ryzen 5 8600G.

| Program | Build | Run | Correct | Run speed against jq | Published |
|---|---:|---:|---:|---:|---:|
| kjq (Kova) | 0.636 | 0.0927 | 38 / 38 | 7.41× | 7.25× |
| bjq (Blood) | 78.56 | 0.3014 | 32 / 38 | ≤ 2.28× | ≤ 2.07× |
| jaq (Rust) | 111.5 | 0.3076 | 38 / 38 | 2.23× | 2.12× |
| gojq (Go) | 5.955 | 0.6388 | 37 / 38 | ≤ 1.08× | ≤ 0.99× |
| jq 1.8.2 (C) | 24.97 | 0.6867 | 37 / 38 | 1× | 1× |
| **CQ (Crust)** | not timed | not ranked | **9 / 38** | none | none |

≤ marks a program stopped at the 120 s limit in at least one case. Kova wrote both the harness and kjq. We ran its code unmodified,
apart from passing proxy settings to downloads.

CQ is not ranked. The harness charges the slowest right answer for every wrong one, so a score with 29 of 38 cases missing would
mean nothing. The race's `add` case is `[range(.) | [.]] | add`, which builds arrays, so the integer sum in
[`../native`](../native/README.md) does not count here.

## The nine cases CQ can enter

Median CPU milliseconds of 41 repeats against the two fastest rivals, from `head-to-head.json`:

| Case | CQ | bjq | kjq |
|---|---:|---:|---:|
| `empty` | **18.5** | 452 | 100 |
| `zq-tiny` | **5.2** | 89.3 | 20.8 |
| `zq-id` | **108** | 129 | 252 |
| `zq-complex` | **284** | 1622 | 979 |
| `zq-select` | **117** | 129 | 364 |
| `zq-select-wide` | 152 | **136** | 276 |
| `blood-levels` | **18.1** | 28.4 | 34.8 |
| `blood-select` | **22.9** | 30.2 | 53.0 |
| `blood-array` | **18.9** | 26.9 | 63.3 |

The other three, from nine repeats of all five contenders in `partial.json`:

| Case | jaq | jq | gojq |
|---|---:|---:|---:|
| `empty` | 1030 | 1098 | 711 |
| `zq-tiny` | 204 | 204 | 140 |
| `zq-id` | 1588 | 2329 | 4497 |
| `zq-complex` | 10061 | 6262 | 6892 |
| `zq-select` | 2032 | 2035 | 5052 |
| `zq-select-wide` | 1320 | 2195 | 3432 |
| `blood-levels` | 288 | 352 | 741 |
| `blood-select` | 375 | 362 | 794 |
| `blood-array` | 368 | 595 | 681 |

Read these with care:

- CQ supports a small part of jq. The others are full engines that must be ready for any program.
- bjq wins `zq-select-wide` by about 11%.
- `empty` and `zq-tiny` mostly measure process startup. `empty` runs no Crust.
- This shared machine switches between a fast and a slow state about 2x apart. The nine-repeat run was hit by that, and
  its medians put bjq ahead on `blood-levels` and `blood-array` too. The 41-repeat run was steady. Both are published with every sample.

## Entry plan

| Stage | Cases | What CQ needs |
|---|---|---|
| 1, done | `zq-tiny`, `zq-id`, `blood-levels`, `empty` | jq's command line, stdin, JSON streams, `.field`, `-c`, `-r` |
| 2, done | `zq-select`, `zq-select-wide`, `blood-select`, `blood-array`, `zq-complex` | `select`, comparisons, `%`, `//`, `type`, object construction, `.[]` |
| 3 | 13 cases such as `reverse`, `sort`, `add`, `kv`, `cumsum`, `min-max` | an evaluator with arrays, objects, `range`, `reduce`, `foreach`, `length` |
| 4 | the other 16, such as `ack`, `pyramid`, `try-catch`, `tree-*`, `bf-fib` | recursion, function definitions, paths, updates, errors, string functions |

Stage 3 is next: a compact tagged value, an arena, `range`, `reduce`, `foreach`, sorting and grouping. Stage 4 adds functions on an
explicit stack, strings, paths, updates and errors. Filters always go through CQ's own compiler. No case is recognized by name or text.

For build time the mark is kjq's 0.636 CPU seconds on this machine.

## Reproduce

```sh
git clone https://github.com/kovalang-org/kova && export KOVA_REPO=$PWD/kova
python3 run_race.py OUT --kova /path/to/kova-0.2.0/kova --only jq          # three repeats; add --rough for one
python3 coverage.py --jq /usr/bin/jq -- /path/to/cq
```

`baseline.json` has every case time, pin and binary hash.
The baseline table is one repeat, so it needs three on an idle machine before anyone publishes a ranking. `coverage.py` counts the
cases a program gets right, and `enter.py` races it on those cases:

```sh
python3 enter.py --kova /path/to/kova-0.2.0/kova --cq /path/to/cq --repeats 5
```

## Refreshed comparison v2 (partial replay recorded)

The separately pinned v2 lane uses Kova v0.3.0, kjq v0.2.0 and jq 1.8.2.
See [repins-v2.json](repins-v2.json) for exact immutable source revisions and
jq archive checksum. Use a reviewed Kova checkout at the pinned revision,
its matching executable, and the new opt-in environment flag:

```sh
CQ_RACE_PINSET=v2 KOVA_REPO=/path/to/pinned/kova python3 enter.py --kova /path/to/kova-0.3.0/kova --cq /path/to/cq --repeats 5 > cq-race-v2.json
```

This verifies the Kova checkout and its three benchmark files before replacing
the two contender source pins in memory. The original harness and stored
receipts are not rewritten. Kova's harness may adjust C-export spellings in
its scratch build; record that as part of the build provenance. The v2
**partial** runner compares only matching cases excluding `defs`; it cannot
establish a 38-case ranking. For a full race report, run the pinned upstream
38-case harness and independently establish output parity, retaining all
unsupported, miscompare and timeout outcomes. The initial pin manifest remains a historical not-run record; a later 37-paired-case jq 1.8.2 replay (five repeats, 370 timing samples, 37/37 wins, 8.59552x geometric mean) is documented in [HARNESS-V2-COMPATIBILITY.md](HARNESS-V2-COMPATIBILITY.md) and [the separate receipt](patched-harness-replay-20261227.json). It is not a new full race or a fresh independent CQ source rebuild.

## Matched v2 replay of CQ, kjq and jq — 2026-12-29

[matched-v2-replay-20261229.json](matched-v2-replay-20261229.json) is the separate CQ-03
receipt for the same three v2 pins. It leaves `baseline.json`, `patched-harness-replay-20261227.json`
and the other legacy receipts unchanged. [`matched_v2.py`](matched_v2.py) reuses `run_race.py`'s
pin checks, builds jq 1.8.2, kjq 0.2.0 with the pinned Kova 0.3.0 compiler and CQ at
`b6840c4b48e4a7d543bb826dfcbcbc66f98d2444` on one machine with the harness's release
build modes, checks all 38 cases against pinned jq before any timer starts, and then runs
three repeats with the contenders taking turns first. A wrong or refused answer (jq on
`defs`) gets no speed number of its own: like the harness, it is charged the slowest
correct median for its case.

Machine: 2 vCPU gVisor sandbox, 4 GB RAM, cc/gcc 13.3.0, GNU Make 4.3, Python 3.12.3,
Kova 0.3.0 compiler (SHA-256 `7e6e88ddb852c2538b9fcb2c1525f989399632e8b132e44294b2e6436e7013d1`).
On this host `wait4` CPU time comes in 0.01 s steps and some short runs read 0; per-case
values keep the raw readings, and geometric means replace a zero CPU reading with one
0.01 s tick. Wall time is fine-grained. CQ was built with `-std=c11 -D_POSIX_C_SOURCE=200809L -O3`
by gcc 13.3.0; the `backend` string printed by `full/build.py` still hard-codes 14.2.0.
Read these as one machine's local measurement, not a cross-machine ranking.

| Program | Correct | Median build wall (s) | Penalised CPU geo. mean (s) | Penalised wall geo. mean (s) |
|---|---:|---:|---:|---:|
| CQ (`b6840c4`) | 38 / 38 | 10.28 | 0.13057 | 0.13953 |
| kjq 0.2.0 | 38 / 38 | 0.81 | 0.17770 | 0.19355 |
| jq 1.8.2 | 37 / 38 (`defs` exits 3) | 52.78 | 0.95818 | 1.01253 |

Across all 38 cases with the harness's wrong-answer penalty, CQ is 1.36× faster than kjq
and 7.34× faster than jq on CPU time (1.39× and 7.26× on wall time). On the 37 paired
cases where jq gives an answer, raw CPU medians give 1.39× against kjq and 7.74× against jq.

**Where CQ loses.** CQ loses 10 cases to kjq, on both CPU and wall time: `empty`, `bf-fib`,
`defs`, `upto`, `reduce-update`, `last`, `tree-flatten`, `to-fromjson`, `ack`, `zq-tiny`.
CQ loses no case to jq. CQ wins 26 cases against kjq on CPU; `kv` and `range-prop` tie on
CPU and win on wall time (28 wall-time wins). Per-case penalised costs, loss flags and every
repeat sample (each timed run's scaled `[cpu_s, wall_s]`, as in the `enter.py` receipts; no
run reached the 120 s cap) are in the receipt under `cases`, `samples` and `build_samples`.

Reproduce on x86-64 Linux:

```sh
git clone https://github.com/kovalang-org/kova && git -C kova checkout 63de13906e5e139070f46ab55ae739548c575c3f
git clone https://github.com/Solizardking/Crust && git -C Crust checkout b6840c4b48e4a7d543bb826dfcbcbc66f98d2444
# Kova 0.3.0 release compiler: https://github.com/kovalang-org/kova/releases/tag/v0.3.0
KOVA_REPO=$PWD/kova python3 matched_v2.py matched-v2-replay.json \
  --kova-bin /path/to/kova-0.3.0/kova-linux-x86_64/kova --cq-repo $PWD/Crust --repeats 3
```

Limits: jq's own 879 unit tests were not run; the matched corpus is the 38 race cases.
The sandbox's coarse CPU clock can move a short case by one 0.01 s tick, so read cases
near a tick (such as `last`, `tree-flatten` and `reduce-update`) together with wall time.

### Second-host corroboration, 5 repeats — 2026-12-31

[matched-v2-replay-20261231.json](matched-v2-replay-20261231.json) is a fresh
executable replay of the same v2 pins on a second host (4 vCPU AMD EPYC 9D25,
gcc 13.3.0, Python 3.12.3, Kova 0.3.0), with five repeats instead of three.
Parity is unchanged: CQ 38/38, kjq 38/38, jq 37/38 (`defs` exits 3). The
penalised CPU geometric means are CQ 0.10112 s, kjq 0.13637 s and jq
0.79274 s: CQ is 1.35× faster than kjq and 7.84× faster than jq on CPU time,
close to the 2026-12-29 ratios (1.36× and 7.34×). CQ wins 26 cases against
kjq and loses 12 (`empty`, `bf-fib`, `defs`, `upto`, `reduce-update`, `kv`,
`repeat`, `last`, `tree-flatten`, `to-fromjson`, `ack`, `zq-tiny`); `kv` and
`repeat` flipped from the earlier run and are near ties (ratios 0.96 and
0.91). CQ loses no case to jq. The worst loss remains `upto` (ratio 0.006):
kjq answers it in about 0.004 s of CPU where CQ takes about 0.62 s.

This host was shared: load average stayed between about 0.4 and 6.3 during the
run, so wall times and build medians in this receipt are inflated and are not
comparable with the quieter 2026-12-29 host. CPU time is the comparable clock
here, and the receipt records the load at every repeat boundary. The driver
now also records per-case dispersion (min, max, MAD, spread ratio), the
CQ-vs-kjq and CQ-vs-jq margin for every case, and a deterministic bootstrap
95% interval over cases for the geometric-mean ratios (CPU: 0.99 to 1.93
against kjq, 5.76 to 10.77 against jq). That interval resamples whole cases,
so it measures how much the headline ratio depends on which cases are in the
corpus, not run-to-run timing noise; `upto` alone moves it materially.

The driver also fixes a parity-check crash: the pinned harness
`checks.answer()` calls `case.stdin.encode()`, which raises on the cases whose
stdin is a file path. `matched_v2.py` now feeds that file on stdin exactly as
the timed run does, so a clean checkout reaches all 38 parity checks. The
pinned harness files themselves are unchanged.
