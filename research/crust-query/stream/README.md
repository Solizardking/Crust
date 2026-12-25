# CQ: a small part of jq over streams of objects

```sh
cq [-c] [-r] FILTER [FILE]     # reads standard input without FILE
cq -n empty
```

```
filter := [".[]" "|"] ["select(" expr ")" "|"] ("." | expr | "{" name [":" term], ... "}")
expr   := // or and == != < <= > >= % and `| type`, with jq's precedence
term   := .name  .  123  "text"  true  false  null  type  "(" expr ")"
```

`stream.crust` holds all of the JSON and filter work in host Crust: checking the input, compiling the filter to a flat list of
steps, running it, and printing. `main.cc` handles arguments, maps or reads the input, writes the output and sets exit
codes. CQ keeps no JSON tree. It checks each object once, notes where the fields it needs are, and works on those ranges of the input.
The Crust uses the slices, bounded loops, `seek` and `copy` in [`host.py`](../../llvm-host/hermetic/host.py). `cq -n empty` is
answered in C++ and runs no Crust.

## What it refuses

CQ prints exactly what jq prints, or it stops. Exit code 3 means the filter is not supported. Exit code 2 means the input is not, with a
byte offset. Like jq, it may already have printed results for earlier objects. It checks every byte it reads and refuses:

- invalid JSON, including some that jq accepts, such as raw control characters in strings
- top-level values that are not objects, or not arrays of objects under `.[]`
- top-level keys containing an escape, and repeated keys in an object it prints
- strings it prints or compares that contain an escape, a control character or non-ASCII text
- numbers it compares or divides that are not integers of up to 15 digits, and division by zero
- numbers it prints with an exponent, more than 15 digits, more than 6 decimals, or the value -0
- comparing two arrays or two objects, and printing either without `-c`
- more than 255 levels of nesting, the limit in jq 1.7, and records near 500 KB, or less when a filter prints many fields

jq skips an error on the left of `//`. CQ refuses the input instead.

## Check and build

```sh
python3 stream/build.py --zig /path/to/zig-0.15.2 --out /tmp/cq
python3 stream/test_stream.py /tmp/cq --jq /path/to/jq
```

`receipt.json` has the last runs. The gate runs about 12,700 random filters over random and damaged input. A separate Python model
predicts the output and every refusal, and jq must give the same bytes for every accepted answer. It passed with jq 1.7 and
1.8.2. This is finite testing, not a proof.
