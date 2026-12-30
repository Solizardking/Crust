# The AMM in 67.5 units instead of 95.5

This is the AMM Arena program once more, compiled in a different way from the same source, [`arena_amm.crust`](../../../native/examples/arena_amm.crust). It makes the same checks, returns the same errors, writes the same two log lines and stores the same bytes.

```bash
./crust build native/examples/arena_amm.crust --target sbpf-arena-amm-fast --out amm.so
```

Average of the 100 swaps of the frozen test set, in the frozen LiteSVM 0.18.4:

| | Published (`sbpf-arena-amm`) | This one (`sbpf-arena-amm-fast`) |
|---|---:|---:|
| Swap, with the two log calls | 295.50 | **267.50** |
| Swap, without the 200 units of the log calls | 95.50 | **67.50** (29% less) |
| Create the pool | 247 | 248 |
| Size | 3,288 bytes | 4,080 bytes |
| Frozen calls and fixtures that pass | 105 and 19 | 105 and 19 |

The other programs of the same benchmark, from the [published receipts](../results/lanes), without the log calls: Rattle 311.82, Pinocchio 543.48, native Rust 911.48. Six of those seven receipts were made again here with the same runner, byte for byte. The seventh, Anchor, was not run again.

**The program is 792 bytes larger and one unit slower at creating a pool.** The gain also depends on the size of the pool. Units without the log calls, 100 swaps for each row:

| Pool, amount in / amount out | Published | This one |
|---|---:|---:|
| 2,000 SOL in SOL/USDC, and smaller | 95 | **67** |
| 4e12 / 4e12 | 95 | **67** |
| 80 or 8,000 SOL / 1e15 tokens | 95 | **89** |
| 50,000 SOL in SOL/USDC | 138.58 | 138.58 |
| 1e15 tokens / 80 SOL | 209.92 | 209.92 |
| 2^60 / 2^60 | 235.28 | 225.68 |

The gain is largest when both reserves and the amount add up to less than 2^43, which is 8,796 SOL. Some refused calls cost more than before, up to about 130 units, for instance a swap for a large amount out of an empty reserve.

## Where the units went

- A pool of 24 bytes puts the instruction at a fixed place, so no address is computed. Other lengths still work, on a slower path.
- One comparison finds both an empty reserve and an overflow. One bound then covers the fee, the denominator, the new reserve and the quote, which had a check each.
- The exact quote takes two divisions. It took three, and two remainders.
- Nothing goes to the stack.

Below 200 units a swap cannot go, because the specification asks for two log calls.

## What is proved

[`verify/arena_fast_paths.py`](../../../verify/arena_fast_paths.py) reads the compiled file, follows every branch with unknown inputs, and writes one theorem for each path to [`ArenaFastPaths.lean`](../../../native/ArenaFastPaths.lean). Each says: if the branches go this way, the error, the pool and the logged numbers are those of the specification in [`ArenaFast.lean`](../../../native/ArenaFast.lean), for **all** 64-bit inputs.

- **Lean 4.36.0 accepts all 79.** They use only `propext`, `Classical.choice` and `Quot.sound`.
- **17 paths have no theorem**: 16 that call the 128-bit division for the largest pools, and one for a pool that is not 24 bytes long. They are only tested.
- [`wrong_versions.py`](wrong_versions.py) breaks the program in ten ways, such as a missing overflow test or a fee that rounds down. **Lean notices nine.** The tenth is wrong only on a path with the 128-bit division, so no theorem covers it. The tests catch that one.
- You have to trust the program that reads the file, its list of what the instructions do, the layout of the input, and Lean's kernel. This is not a proof of the compiler, of the runtime, or that a pool like this is safe to use.

## What is tested

| Where | Calls | Result |
|---|---:|---|
| LiteSVM 0.18.4, the frozen runner | 105 calls, 19 fixtures | all pass ([receipt](results/litesvm-0.18.4.json)) |
| LiteSVM of solders 0.29.0, beside the published program | 60,000 random | no difference ([one of the three runs](results/solders-0.29.0.json)) |
| The bank of Agave 4.5.2 | 5,105 transactions | no difference ([receipt](results/banks.json)) |
| Crust's own bank, from [#1253](https://github.com/Solizardking/Crust/pull/1253) | the same 5,105 | no difference |

Each call is also compared with the independent integer model in [`oracle.py`](../oracle.py). Many random calls lie next to the limits of the fast paths. In LiteSVM the logs are compared too. The two banks agree on the error, the fee, the units and every byte, and do not compare logs.

An earlier version of this change returned error 7 instead of 6 for an amount of zero when the other reserve was empty. The random calls found it, and it is now a test.

```bash
python3 -m venv /tmp/arena && /tmp/arena/bin/pip install solders==0.29.0
```

```bash
PYTHONPATH=. /tmp/arena/bin/python benchmarks/amm-arena/fast/replay.py --calls 20000 --seed 1
```

```bash
PYTHONPATH=. /tmp/arena/bin/python -m unittest tests.test_arena_fast
```

For the two banks you need a checkout of #1253 and the program built from its folder `research/cv17/agave` (Rust 1.99.1):

```bash
PYTHONPATH=. /tmp/arena/bin/python benchmarks/amm-arena/fast/bank_replay.py --validator CHECKOUT --agave RUNNER --calls 5000
```

```bash
mkdir -p /tmp/lean && lean -DwarningAsError=true -o /tmp/lean/ArenaFast.olean native/ArenaFast.lean && LEAN_PATH=/tmp/lean lean -DwarningAsError=true native/ArenaFastPaths.lean
```

The proof takes about a minute. The program is `crust_fast_amm.so`, SHA-256 `db49a71fdd74790b666ecf82c4edc00c2c794ffc94608cc2e38774e4426f8af0`.

The published target and its receipts did not change. This is a local test program: do not deploy it or put funds in it. Nobody else has reviewed or repeated this yet, and it was not run on ARM64. The table by pool size was measured with solders 0.29.0.
