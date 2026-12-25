# Native CQ, first subset

A static command-line program that answers one query, `cq add FILE`, for one flat JSON array of integers
from 0 to 2^53-1. It prints the sum, or `null` for an empty array as jq does. It refuses anything else with exit
code 2 and the byte offset, and prints no answer.

It belongs in a **specialized lane**. It parses and sums in one pass and knows only this query. jq is a general engine, so
these numbers do not show that Crust beats jq in general.

## Who does what

| Part | Written in |
|---|---|
| JSON grammar, digits, leading zeros, number limit, checked sum | Crust, `scan.crust` |
| Arguments, file reading, the byte loop, errors, printing | C++, `main.cc` |
| C library and startup | musl, built by Zig |

So it is still a hybrid: the loop and the buffer are C++. The Crust host subset has no slices or loops yet.
Crust reaches LLVM through [`lower_u64.py`](../../llvm-host/hermetic/lower_u64.py), and ThinLTO links it with the C++.

## Reproduce

```sh
python3 research/crust-query/native/build.py --zig /path/to/zig-0.15.2 --out /tmp/cq
python3 research/crust-query/native/test_native.py /tmp/cq --jq /usr/bin/jq
python3 research/crust-query/build.py --zig /path/to/zig-0.15.2 --out /tmp/cq.so
python3 research/crust-query/native/race_native.py --cq /tmp/cq --hybrid-library /tmp/cq.so --jq /usr/bin/jq > receipt.json
```

## Results

Median CPU time for the whole process, 25 shuffled rounds, in `receipt.json`:

| Integers | CQ native | jq 1.7 | CQ hybrid (Python parser) |
|---:|---:|---:|---:|
| 1,000 | 0.29 ms | 2.99 ms | 33.78 ms |
| 100,000 | 1.38 ms | 52.20 ms | 58.97 ms |
| 1,000,000 | 10.49 ms | 508.35 ms | 297.49 ms |

The 100,000 fixture is byte-identical to the one in [`../receipt.json`](../receipt.json). That receipt came from another
machine and another jq 1.7 build, so do not mix the two sets of times.

The correctness gate ran 6,105 documents against Python's exact-integer JSON reader: 2,918 accepted and 3,187 refused.
jq agreed on all 318 accepted documents it was given. A clean build with empty caches took 17.56 s, including building musl.

## Differences from jq

CQ refuses `[-0]`, `[1.0]`, `[1e3]`, byte order marks, empty input and files with more than one document. jq accepts all of these.

## Limits

One machine, one query, generated input. gojq, jaq, bjq and kjq were not run. The tests are finite and nothing here is
formally verified. Memory use was not measured.
