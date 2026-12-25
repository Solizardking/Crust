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
| **CQ (Crust)** | not timed | not ranked | **0 / 38** | none | none |

≤ marks a program stopped at the 120 s limit in at least one case. Kova wrote both the harness and kjq. We ran its code unmodified,
apart from passing proxy settings to downloads.

CQ has no figure because the harness gives none to a program with no correct answer. The race has a case called `add`, but it is
`[range(.) | [.]] | add`, which builds arrays. It is not the integer sum in [`../native`](../native/README.md), and
CQ's lead over jq there says nothing about this race.

## Entry plan

| Stage | Cases | What CQ needs |
|---|---|---|
| 1 | `zq-tiny`, `zq-id`, `blood-levels`, `empty` | jq's command line, stdin, JSON streams, `.field`, `-c`, `-r` |
| 2 | `zq-select`, `zq-select-wide`, `blood-select`, `blood-array`, `zq-complex` | `select`, comparisons, `%`, `//`, `type`, object construction, `.[]` |
| 3 | 13 cases such as `reverse`, `sort`, `add`, `kv`, `cumsum`, `min-max` | an evaluator with arrays, objects, `range`, `reduce`, `foreach`, `length` |
| 4 | the other 16, such as `ack`, `pyramid`, `try-catch`, `tree-*`, `bf-fib` | recursion, function definitions, paths, updates, errors, string functions |

Stages 1 and 2 are the best start. They are scans over real files, and bjq rather than kjq is fastest in 6 of the 8 file cases.

**The Crust host subset is the bottleneck.** `lower_u64.py` has no slices, strings, loops, recursion or memory allocation. Bounded byte slices
and loops are enough for stage 1. Without them, new features would be written in C++, and the entry would be a C++ jq with Crust arithmetic.

For build time the mark is kjq's 0.636 CPU seconds on this machine.

## Reproduce

```sh
git clone https://github.com/kovalang-org/kova && export KOVA_REPO=$PWD/kova
python3 run_race.py OUT --kova /path/to/kova-0.2.0/kova --only jq          # three repeats; add --rough for one
python3 coverage.py --jq /usr/bin/jq -- /path/to/cq
```

Three repeats on an idle machine are needed before publishing a ranking. `baseline.json` has every case time, pin and binary hash.
The CQ coverage check compared against jq 1.7. CQ refused all 38 command lines, so the jq version made no difference.
