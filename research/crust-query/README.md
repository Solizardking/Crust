# CQ — Crust Query research challenge

The comparison goal is jq-compatible JSON processing on one machine against Kova kjq, Go gojq, C jq, Blood bjq, and Rust jaq. The original screenshot used a Ryzen 5 8600G and geometric mean of 38 public benchmarks; its numbers are not locally reproduced and must not be mixed with our first fixture.

Candidate is **hybrid**: Python parses JSON and prepares an integer array; a native C++ batching adapter calls the actual checked-add Crust host code from PR #500. It is not a complete jq replacement and is not native Crust parsing or traversal. Only add on flat nonnegative exact integer arrays is implemented, with a range restriction below 2^53; null for empty arrays; nonconforming data is rejected. No general jq equivalence or superiority is claimed.

## Reproduce the first comparison

Requires the host prototype in #500 and locally supplied official Zig 0.15.2 toolchain. Run from repo root:

```sh
python3 research/crust-query/build.py --zig /absolute/path/to/zig --out /tmp/cq.so
python3 research/crust-query/test_cq.py /tmp/cq.so
python3 research/crust-query/race.py --library /tmp/cq.so --jq /usr/bin/jq --rounds 7
```

The harness accepts optional absolute executable paths for --gojq, --jaq, --bjq, and --kjq. Pin official source revisions and executable hashes, review/unpack in an isolated environment, then run all against the exact same data. Missing competitors are explicitly listed as not_run. The first result uses jq 1.7 and 100,000 seeded integers: seven trials each match 498563538. End-to-end median CPU: CQ hybrid 76.43ms, jq 63.23ms. CQ is slower on this fixture; no compile comparison measured. Five accepted and six out-of-scope conformance cases pass. See receipt.json.

A native version of the same query, with the parser in Crust, is in [`native/`](native/README.md). It is a separate, specialized lane.
[`stream/`](stream/README.md) runs a small part of the jq language over a stream of objects, and [`race38/`](race38/README.md) tracks CQ against the original 38-case race.

## Race roadmap

- Obtain the exact original 38-case corpus and tool revisions; until found, a separate reproducible corpus can follow the public jaq benchmark (https://github.com/01mf02/jaq/blob/main/bench.sh).
- Implement supported semantics in native Crust; add parsing, selection, arrays and objects, mapping, filtering, sorting and reductions incrementally, never silently fall back on unsupported filters.
- Require structural output and exit-code equivalence plus boundary fixtures before including a query in a comparison.
- Record same machine, same corpus, pinned tool binaries, release build settings, cold compile vs warm rebuilds, CPU and wall time, memory and output digests. Randomize trials; include losses, unsupported and timeouts. A full 38-case geometric mean is only meaningful on identical supported cases.
- Keep the hybrid prototype separate from any future full native CQ ranking.
