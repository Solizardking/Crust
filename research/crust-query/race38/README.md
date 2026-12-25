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
| **CQ (Crust)** | not timed | not ranked | **4 / 38** | none | none |

≤ marks a program stopped at the 120 s limit in at least one case. Kova wrote both the harness and kjq. We ran its code unmodified,
apart from passing proxy settings to downloads.

CQ is not ranked. The harness charges the slowest right answer for every wrong one, so a score with 34 of 38 cases missing would
mean nothing. The race's `add` case is `[range(.) | [.]] | add`, which builds arrays, so the integer sum in
[`../native`](../native/README.md) does not count here.

## The four cases CQ can enter

Median CPU seconds of five repeats, from `partial.json`. Same machine, inputs and timing code as above, in one run:

| Case | CQ | kjq | bjq | jaq | jq | gojq |
|---|---:|---:|---:|---:|---:|---:|
| `zq-id`: `.id` from 1,000,000 records | **0.130** | 0.256 | 0.133 | 1.619 | 1.753 | 4.210 |
| `blood-levels`: `.level` from a log | **0.0216** | 0.0347 | 0.0267 | 0.232 | 0.284 | 0.643 |
| `zq-tiny`: 100 starts on a small file | **0.0043** | 0.0206 | 0.0937 | 0.205 | 0.201 | 0.140 |
| `empty`: 512 starts | **0.0176** | 0.0989 | 0.481 | 1.110 | 1.044 | 0.689 |

Read these with care:

- CQ knows two filters. The others are full jq engines that must be ready for any program.
- `zq-id` is a tie with bjq: the samples overlap (0.128 to 0.140 against 0.129 to 0.137).
- `empty` and `zq-tiny` mostly measure process startup. `empty` runs no Crust.

## Entry plan

| Stage | Cases | What CQ needs |
|---|---|---|
| 1, done | `zq-tiny`, `zq-id`, `blood-levels`, `empty` | jq's command line, stdin, JSON streams, `.field`, `-c`, `-r` |
| 2 | `zq-select`, `zq-select-wide`, `blood-select`, `blood-array`, `zq-complex` | `select`, comparisons, `%`, `//`, `type`, object construction, `.[]` |
| 3 | 13 cases such as `reverse`, `sort`, `add`, `kv`, `cumsum`, `min-max` | an evaluator with arrays, objects, `range`, `reduce`, `foreach`, `length` |
| 4 | the other 16, such as `ack`, `pyramid`, `try-catch`, `tree-*`, `bf-fib` | recursion, function definitions, paths, updates, errors, string functions |

Stage 2 is next. It scans real files too, where bjq rather than kjq is the fastest rival in most cases.

Host Crust now has byte and word slices and bounded loops, which was enough for stage 1. Stage 3 needs a way to hold values of
different types, and stage 4 needs recursion or an explicit stack.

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
