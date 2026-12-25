# CQ stage 1: one field from a stream of objects

```sh
cq [-c] [-r] .field [FILE]     # reads standard input without FILE
cq -n empty
```

`stream.crust` is the whole JSON side in host Crust: whitespace, strings, escapes, numbers, nesting, duplicate keys,
field selection, output text and the check of the filter name. `main.cc` handles arguments, maps or reads the input, writes
the output and sets exit codes. The Crust uses the byte slices and bounded loops in
[`host.py`](../../llvm-host/hermetic/host.py). `cq -n empty` is answered in C++ and runs no Crust.

## What it refuses

CQ either prints what jq prints or stops with exit code 2 and a byte offset. Like jq, it may already have printed results
for earlier objects. It checks every byte of every object it reads and refuses:

- invalid JSON, including some that jq accepts, such as raw control characters in strings
- top-level values that are not objects
- top-level keys containing an escape
- a selected array or object, or a selected string with an escape, a control character or non-ASCII text
- a selected number that is not a plain integer of at most 15 digits
- more than 255 levels of nesting, the limit in jq 1.7, and selected values over about 64 KB

## Check and build

```sh
python3 stream/build.py --zig /path/to/zig-0.15.2 --out /tmp/cq
python3 stream/test_stream.py /tmp/cq --jq /usr/bin/jq
```

`receipt.json` has the last run. The gate compares CQ with an independent Python reference on fixed, random and damaged
streams, and at the edges of its output buffer. It is finite testing, not a proof.
