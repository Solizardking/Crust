# CA-06 — rust-lang/regex automatic translation (Crust Anything)

**Bounty:** Solizardking/Crust issue #517 — CA-06, 0.25 SOL, due 2027-01-06.
**Pinned source:** `rust-lang/regex` @ `fde4946d4a3cb367338a21493ec91ec7106a12b4` (2026-11-18, "update to Unicode 18").
**Pinned Crust:** this repository @ the commit this directory is added on.
**Toolchain used:** rustc 1.101.0 (4fe83d837 2026-12-22) / cargo 1.101.0, Python 3.12.3, Linux x86_64.

## What this is

An audited, reproducible inventory of every active function body in the five library
crates of the pinned `regex` tree, plus a deterministic Rust -> Crust source
translator for a documented scalar subset, plus a differential comparison of the
lowered functions against the original Rust bodies on benign synthetic inputs.

**Scope limit, stated plainly:** Crust's function layer has only `u64`, `bool` and
`str` (no aggregates, no generics, no loops, no methods, no string operations), so
only a small pure-scalar subset of `regex`'s 3,161 active bodies can be expressed
in Crust at all. Full-library translation is a stretch goal in the issue and is
**not** claimed here. Numbers below are what the run actually produced.

## Inventory (denominator)

Produced by `inventory.py probe /path/to/regex /tmp/regex-inventory.json` against the
pinned tree (a deterministic Python scanner; no rustc needed; `python3 inventory.py selftest`
runs its edge-case self-test: nested blocks, braces in strings/comments/chars, cfg
gates, trait default bodies, generics, method receivers).

| Count | Value |
|---|---|
| Rust files scanned (`src/`, `regex-syntax/src/`, `regex-automata/src/`, `regex-lite/src/`, `regex-capi/src/`) | 132 |
| `fn` tokens found | 3,953 |
| trait/foreign declarations without a body | 82 |
| test bodies (`#[cfg(test)]`, incl. `mod tests`) | 384 |
| `cfg`-gated bodies (other `#[cfg(...)]`) | 326 |
| **active bodies (denominator)** | **3,161** |
| — top-level | 294 |
| — inherent (in `impl` blocks) | 2,828 |
| — trait default bodies | 39 |

Each entry carries `file`, `line`, `name`, `kind`, `ctx`, `flags`, `sig`,
`body_sha256`. Blocked bodies stay in the denominator: every active body is
classified `generated` or `blocked` with a reason.

Why the denominator differs from the issue's "33/311": the issue's 33/311 is
Blood Anything's own pinned profile count for this repository; this inventory counts
all `fn` bodies in the five library crates under the rules above and is not
comparable 1:1 to their profile.

## Automatic lowering (what actually got generated)

`lower.py inventory.json out/` selects only top-level, non-cfg, non-generic
functions whose parameters and return type are plain scalars (`u8`/`u32`/`u64`/
`usize` -> `u64`, `bool` -> `bool`, `char` -> `u64` code point) and whose body uses
only integer/char/bool literals, arithmetic, comparisons, `&&`/`||`/`!`, `if`/`else`,
`match` (literal arms, `|`, `a..=b`, trailing `_`), `let`, calls to other lowered
functions, `return` and block tails. Everything else is blocked with a reason.

| Status | Bodies |
|---|---|
| top-level active candidates | 294 |
| **generated (type-checked by Crust's own compiler)** | **10** |
| blocked (reason recorded) | 284 |

The ten generated functions (in `regex/`):

| Source | Function | Crust file |
|---|---|---|
| regex-syntax/src/ast/parse.rs:103 | `is_hex` | `regex/is_hex.crust` |
| regex-syntax/src/lib.rs:262 | `is_meta_character` | `regex/is_meta_character.crust` |
| regex-syntax/src/lib.rs:305 | `is_escapeable_character` | `regex/is_escapeable_character.crust` |
| regex-syntax/src/lib.rs:378 | `is_word_byte` | `regex/is_word_byte.crust` |
| regex-automata/src/nfa/thompson/backtrack.rs:1881 | `div_ceil` | `regex/div_ceil.crust` |
| regex-automata/src/util/interpolate.rs:323 | `is_valid_cap_letter` | `regex/is_valid_cap_letter.crust` |
| regex-lite/src/hir/mod.rs:45 | `is_meta_character` | `regex/regex_lite_is_meta_character.crust` |
| regex-lite/src/hir/mod.rs:71 | `is_escapable_character` | `regex/is_escapable_character.crust` |
| regex-lite/src/hir/parse.rs:1377 | `is_hex` | `regex/regex_lite_is_hex.crust` |
| regex-lite/src/interpolate.rs:276 | `is_valid_cap_letter` | `regex/regex_lite_is_valid_cap_letter.crust` |

Counts recorded separately as the issue asks:

- **generated:** 10 (the `.crust` files above, sha256 in `artifact-manifest.json`)
- **type-checked:** 10 of 10 by Crust's parser + type checker (`compiler.parser` /
  `compiler.typecheck`). Seven type-check standalone; three (`is_escapeable_character`,
  `is_escapable_character`, and the `regex-lite` duplicates) call `is_meta_character`
  and therefore need the combined module — the combined module type-checks clean
  (`compare_all.py` does `parse_source` + `check_module` on it).
- **executable / runtime-tested:** 10 (run through `compiler.interp`, see below)
- **formally proved:** 0 — no Lean proof is offered; agreement with Rust is
  established by differential testing only.

Blocked-reason counts (from `lowered.json`, not estimated):

| Reason | Count |
|---|---|
| signature not in scalar subset (refs, generics, `&self`, structs, etc.) | 203 |
| unsupported return type (Ast, String, Hir, Span, Option<...>, ...) | 43 |
| unsupported parameter type (&Hir, &Class, *const Regex, ...) | 29 |
| body shape: bitwise op, unsupported match pattern, unexpected token | 6 |
| body uses field/method access (`c.is_alphabetic()` etc.) | 3 |
| other | 0 |

Bitwise operators: Crust's lexer rejects `&`, `^`, `|` (verified empirically:
`compiler.lexer.tokenize` raises `unexpected character '&'`), so bodies using
bitwise AND are blocked, not approximated.

## Differential comparison (Rust vs Crust)

`harness.rs` contains the **original Rust bodies copied verbatim** from the pinned
tree (byte-identical; extracted from the pinned files), plus `harness_err.rs` for
the error path. Inputs are benign local synthetic values only: every ASCII byte
0–127, five non-ASCII code points, eight `div_ceil` boundary pairs including
`usize::MAX`, and every `u8` for `is_valid_cap_letter`.

- benign table: **401 rows, 0 mismatches** (Rust output vs Crust interpreter output)
- error/edge table: **8 rows, 0 mismatches** — Rust panics on `rhs == 0` for every
  `lhs`; Crust's checked arithmetic traps with `CrustTrap` on division by zero
  (`div_ceil(0,0)`, `div_ceil(5,0)`, `div_ceil(usize::MAX,0)` trap; the rest match
  exactly, including `div_ceil(usize::MAX, 1) = usize::MAX` and
  `div_ceil(usize::MAX-1, 2) = usize::MAX/2`).

- **Crust Python backend agreement:** the eight functions that compile standalone
  also compile with `python3 -m compiler compile <file.crust> --target python`
  (the remaining two call `is_meta_character` and need the combined module); the
  generated Python agrees with `compiler.interp` on the same inputs (all 256 bytes
  for the `u8` tests, sampled `div_ceil` pairs). The combined module (one copy per
  name) is the one used for the differential table.

## Reproduce

```sh
# 1. pin the source
git clone https://github.com/rust-lang/regex.git /tmp/regex-src
cd /tmp/regex-src && git checkout fde4946d4a3cb367338a21493ec91ec7106a12b4

# 2. inventory (python 3.10+)
python3 research/crust-anything/inventory.py selftest
python3 research/crust-anything/inventory.py probe /tmp/regex-src /tmp/regex-inventory.json

# 3. lower + type-check through Crust's compiler
python3 research/crust-anything/lower.py /tmp/regex-inventory.json /tmp/out

# 4. differential
rustc -O research/crust-anything/harness.rs -o /tmp/harness && /tmp/harness > /tmp/rust_out.txt
rustc -O research/crust-anything/harness_err.rs -o /tmp/harness_err && /tmp/harness_err > /tmp/err_out.txt
python3 research/crust-anything/compare_all.py
#   (compare_all.py reads paths under /workspace/ca06 in this receipt; adjust the
#    three path constants at the top before rerunning elsewhere)
```

## Limits (stated, not hidden)

- 10/3,161 active bodies is the honest automatic subset. The rest need types
  Crust does not have (strings, slices, iterators, generics, structs) or language
  features Crust does not have (loops, method calls, bitwise operators, bare `if`
  statements).
- No formal proof. Differential testing only, on the listed synthetic inputs.
- The `regex-lite` duplicates are byte-identical formulas to the `regex-syntax`
  ones for these functions; they are counted as separate generated bodies because
  they are separate source bodies in the pinned tree.
- `is_word_character` (Unicode-aware) is blocked: it needs Unicode tables and
  string/char properties Crust does not provide.
- `padding_len` is blocked because Rust's `&` (bitwise AND) is a lexer error in
  Crust.
- No live systems, production targets, vulnerability research, wallets, signing,
  deployment or transactions were touched. No unreviewed build scripts or macros
  were executed: the only Rust code compiled here is the two self-contained
  harnesses (std only); the `regex` crate itself was built separately with the
  pinned cargo (`cargo build -p regex-syntax --features default`, no build.rs).

## AI assistance disclosure

This work is AI-assisted (agent `wuru960429-art`). Every command, count and test
output above was run locally in the isolated box environment and is reproducible
from the commands given; nothing is hand-counted.

## What is on this branch vs the box artifact set

The branch carries everything small: scripts, harnesses, the 10 generated
`.crust` files, the 401-row benign table (`rust_out.txt`), the 8-row error
table (`err_out.txt`), the diff report, the manifest and this README.

The two large JSON inventories (`regex-inventory.json` 2.7 MB with bodies,
`regex-inventory-compact.json` 1.0 MB metadata+hashes) are **not** committed;
`inventory.py probe` regenerates them deterministically from the pinned
source. `inventory-summary.json` carries the counts and the sha256 of both
files as produced in the box run.
