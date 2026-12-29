# Crust Query — Full 38-Case Race Suite (`cq_full.crust`)

Local, non-recursive host-Crust jq bytecode VM built on top of PR #510
(`97d18d8db6a856982c219bc36029c0451f1e1a6a`) without modifying
`research/crust-query/stream/`, `research/crust-query/native/`, or
`research/llvm-host/hermetic/host.py`.

**CQ gives wrong answers to many filters outside the 38 race cases. See [QUALIFICATION.md](../QUALIFICATION.md).**

## Scope & Honest Caveats

- **Experimental / unaudited / no real funds.** Finite testing only; no Lean
  exact-ELF or model-refinement proof has been run.
- **Compiler backend:** `research/llvm-host/hermetic/emit_c.py` consumes
  `host.load(source)` unchanged and emits strict bounds-checked and
  `__builtin_*_overflow`-checked C11 compiled with `gcc 14.2.0 -O3 -std=c11`.
  This host does **not** have `zig 0.15.2`, `clang`/LLVM (`opt`, `llc`,
  `lld`), `g++`, or `bazel`, so this is **not** a pinned Zig 0.15.2 or LLVM
  release receipt.
- **Competitor coverage:** Only `jq 1.7` (`/usr/bin/jq`) is installed on this
  host. `jq 1.8.2`, `jaq`, `gojq`, `bjq` (Blood), and `kjq` (Kova) are
  missing and were not auto-installed.
- **No fixtures or binaries committed.** Reproduce fixtures outside git via
  `race38_local.py`.

## Files

- `src/01_value.crust` — tagged `u64` values (offset-binary signed ints, zero-copy
  strings, RC/COW arrays & hash-table objects, exact/raw numeric handles).
- `src/02_json.crust` — iterative JSON parser, printer, and `tojson`.
- `src/03_lexer.crust` — linear O(N) jq lexer.
- `src/04_parser.crust` — non-recursive explicit-stack jq parser (O(1) stack on
  100,000 `def`s; leading `.field` / `."str"`, object-value pipes without
  swallowing `,`).
- `src/05_compiler.crust` — non-recursive AST-to-4-word bytecode compiler with
  O(1) def hash table, direct accumulator stores for `reduce`/`foreach`,
  separate param-slot metadata (`dabs + 6`), and slot-backed object literals.
- `src/06_vm.crust` — non-recursive explicit-stack backtracking VM with undo-log
  lexical slots, `UNTIL` undo + `aux_meta` reclamation, RC snapshot bumps for
  COW safety (`COLL_PUSH`, `LAST_CAPTURE`, `RECURSE`, `REPEAT`), and exact
  0-arg tail-call elimination (follows up to 8 `JMP`s to `RET` on normal frames).
- `main.c` — thin C11 CLI adapter dispatching stream-compatible filters to
  unchanged `stream/stream.crust` and falling through to `cq_full.crust`.
- `build.py` — assembles `src/*.crust` -> `cq_full.crust` (4,160 lines, 138
  functions passing `host.load()`) and builds `/tmp/cq-full` (`--debug-trap`
  available for trap traces).
- `race38_local.py` — local 38-case harness verifying exact SHA-256 digests
  against Kova's `checks.py` spec and `jq 1.7`.
- `receipt.json` — full measured release `-O3` (`repeats=3`) receipt.

## Results (Local Release `-O3`, `repeats=3`)

- **Correctness:** `38/38` passed (baseline `stream.crust`: `9/38`).
  - `defs` (100,000 `def a: 0;` lines + `empty`) is rejected by `jq 1.7`;
    `cq` passes in `41.62 ms` matching spec `sha256(b"")`.
- **vs `jq 1.7` (37 paired cases):** `37/37` wins, `3,704.30 ms` vs
  `30,734.19 ms` (**`8.30×`** total wall speedup), **`9.30×`** geometric mean
  speedup, **`9.19×`** median speedup.
- **Stream-only regression (`stream/test_stream.py`, 2,000 seeded cases):**
  `1094` clean / `1196` refused / `600` clean with output / `1094` `jq`
  agreements / `1426` distinct filters.
- **Extra checks:** `9/9` edge cases + `2/2` Cartesian object backtracking
  tests + `.a.b` exit-code parity on `{"a":1}`, `123`, and `null`.

## Reproduce

```bash
git clone https://github.com/01mf02/jaq /tmp/jaq && git -C /tmp/jaq checkout 6ff4cef8c8ed6ad4bcf6684771e5776786896cfc
git clone https://github.com/Enriquefft/zq /tmp/zq && git -C /tmp/zq checkout 794f544380df7be5ffae9ac192dbfffd5392580c
python3 research/crust-query/full/make_spec.py --jaq /tmp/jaq --zq /tmp/zq --out /tmp/cq-race38-spec.json
python3 research/crust-query/full/build.py --out /tmp/cq-full
python3 research/crust-query/full/race38_local.py --cq /tmp/cq-full --jq /usr/bin/jq --repeats 3 --out /tmp/cq-full-race38.json
```
