# Hermetic Crust × C++ × Zig ThinLTO with Bazel

This experiment picks up two open items from [`../polyglot`](../polyglot/README.md): declared, pinned
toolchain inputs for every build step, and ThinLTO with Bazel as the only cache. It is a Linux x86-64
host experiment. The Solana sBPF compiler is unchanged and does not use it.

## What is pinned

| Input | Version | Checked by |
|---|---|---|
| Zig, which includes Clang and LLD | 0.14.1, LLVM 19.1.7 | SHA-256 in `MODULE.bazel` |
| Python for the Crust frontend | 3.12.7, standalone build | SHA-256 in `MODULE.bazel` |
| Bazel | 8.4.2 | `.bazelversion`; SHA-256 in `replay.py` |
| Crust compiler | this checkout | declared Bazel inputs |

`../polyglot` uses Zig 0.15.2 with LLVM 20.1.2. This one uses LLVM 19.1, so do not compare hashes or
sizes between the two.

All three languages compile to bitcode with one target triple, one data layout and a baseline CPU.
`replay.py` reads every module back and fails if any of them disagrees.

ThinLTO is distributed. A thin link writes one index per module, then each module is optimized in its
own sandboxed Bazel action. LLD's private cache is not used, so each cache key covers the toolchain,
flags and inputs. After optimizing a module, the build tells Bazel which other modules it never read.
Edits to those do not rerun it.

## Reproduce

```sh
python3 research/llvm-host/hermetic/replay.py --bazel /path/to/bazel-8.4.2-linux-x86_64 \
    --check research/llvm-host/hermetic/receipt.json
python3 research/llvm-host/hermetic/bench.py --bazel /path/to/bazel-8.4.2-linux-x86_64
```

The first run downloads about 100 MB. `--check` fails if any object, library or test count differs
from the recorded receipt, so it is the command to run on another machine.

## Results

From `receipt.json`:

- Two clean builds in different folders gave identical bytes for every recorded header, IR file, object and library.
- The native and ThinLTO libraries each matched the Crust interpreter on 43,000 calls, traps included.
- 400 random Crust programs with 100 inputs each matched at O0, O1, O2, O3, Os and Oz. 28,685 of the
  40,000 inputs trap.
- Machine code for those 400 programs falls from 159,263 bytes at O0 to 29,016 at O3 (81.8% less).
- ThinLTO makes the small example library's code larger, 538 bytes against 522, because it inlines across languages.

From `bench.json`, median wall seconds on two cores of a 2.1 GHz Xeon:

| Generated graph | Build | Clean | No change | One Crust module | Shared interface | Clean, disk cache |
|---|---|---:|---:|---:|---:|---:|
| 1,044 lines, 35 modules | native O3 | 11.87 | 0.35 | 0.57 | 0.74 | 3.03 |
| 1,044 lines, 35 modules | ThinLTO | 15.49 | 0.23 | 1.33 | 3.42 | 2.92 |
| 9,974 lines, 320 modules | native O3 | 74.76 | 0.23 | 0.62 | 2.28 | 5.65 |
| 9,974 lines, 320 modules | ThinLTO | 128.21 | 0.19 | 2.24 | 25.27 | 7.89 |

On the larger graph a one-module edit reruns 10 of 855 ThinLTO actions. A comment-only edit reruns one,
because the Crust lowering output does not change. After the leaf and interface edits the library was
byte-identical to a clean build of the same sources. The benchmark fails if it is not.

## The admitted Crust subset

`lower_u64.py` lowers non-recursive functions with u64 parameters and a u64 result: u64 and bool lets,
`+ - * / %`, comparisons, `&& || !`, `if`/`else`, early return, `assert` and calls within the module.
It refuses policies, recursion, `match`, `trap()`, `muldiv`, `ceildiv` and strings. Overflow, underflow and division
by zero trap as they do in the interpreter, and the output is left untouched.

## Host Crust: slices and loops

`host.py` is a separate dialect for host code. It adds `bytes`, `words` and their `mut` forms as parameters, `s[i]`, `s[i] = e`,
`len(s)`, `let mut`, `for i in a to b { }` and `while c limit n { }`. Every index is checked, storing more than 255 in a byte traps, a `while`
that passes its limit traps, and recursion is refused, so every call ends. Two builtins cover the hot paths: `seek` finds the next
byte of interest 16 at a time with a scalar tail, and `copy` checks both ranges once and then copies in bulk. It subclasses the core parser. The core language,
the sBPF compiler and the Lean backend still reject all of this syntax.

`fuzz_host.py` checks it, with results in `host-fuzz.json`:

- The host interpreter matched the core Crust interpreter on 20,000 inputs that use only core syntax.
- 1,200 random programs with slices, loops and both builtins matched the host interpreter at all six optimization levels on 72,000 inputs, including slice
  contents after a trap. Guard bytes around each slice were never touched.

After a trap, earlier writes to a `mut` slice remain. C, C++ and Zig callers must not pass overlapping writable slices.
There are no Lean proofs for this dialect.

## Limits

- This is finite testing, not a proof about LLVM, Clang, Zig, the linker or the lowering.
- Reproduction covers two folders on one machine. Nobody has checked a second machine yet.
- The build steps use only pinned tools. The host still supplies the kernel, the sandbox, the Python
  that runs `replay.py` and the loader that opens the libraries.
- Benchmark sources are generated. The two clean 10K ThinLTO builds took 139.86 s and 116.55 s, and
  other light work ran on the machine during part of the run.
- No execution speed was measured.
