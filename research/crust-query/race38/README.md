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
