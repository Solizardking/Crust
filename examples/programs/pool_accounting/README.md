# pool_accounting — a teaching model of a two-asset pool

A single native Crust program, `pool_accounting.crust`, that keeps the books of a
fictional two-asset constant-product pool: reserves `x` and `y`, the LP share
supply, and a swap fee fixed when the pool opens.

It tracks numbers only. It holds no tokens, moves no SOL and knows nothing about
wallets. That is deliberate: the arithmetic and the invariants are the whole
subject, and nothing here is a claim about a deployed pool.

## What it teaches, in one page

Six ideas, each one a rule the compiler checks for every possible input:

| Idea | Rule in the file |
| --- | --- |
| A pool always has a price | `always x > 0 && y > 0` |
| Pro-rata maths never divides by zero | `always shares > 0` |
| The fee cannot be raised after launch | `always fee_bps <= 1000` |
| No share is minted above its pro-rata value, so existing LPs are never diluted | `ensure pool.shares * old(pool.x) <= old(pool.shares) * pool.x` |
| A withdrawal pays at most the burning share's pro-rata value | `ensure out_x * old(pool.shares) <= burn * old(pool.x)`, and the same for `y` |
| A swap cannot drain value from the pool | `ensure pool.x * pool.y >= old(pool.x) * old(pool.y)` |

Two guards keep the second and third rules reachable: a minimum reserve at open,
and a withdrawal that can never take the last unit out of a reserve or the last
share out of the supply.

## Worked example

Opening the pool with 1,000,000 X and 2,000,000 Y at 30 basis points mints
1,000,000 shares: one share per unit of X, so the first deposit sets the share
price.

A deposit of 10,000 X must be paired with exactly 20,000 Y, because
`muldiv(10_000, 2_000_000, 1_000_000) = 20_000`. It mints
`muldiv(10_000, 1_000_000, 1_000_000) = 10_000` shares. The pool now holds
1,010,000 X, 2,020,000 Y and 1,010,000 shares.

A swap of 5,000 X in pays a fee of `muldiv(5_000, 30, 10_000) = 15`, so 4,985 X is
priced in. The output is `muldiv(4_985, 2_020_000, 1_010_000 + 4_985) = 9,921` Y.
The product of the reserves goes from 2,040,200,000,000 to 2,040,230,185,000: it
rose by 30,185,000, which is the fee, left in the pool for the LPs.

A swap of 7,500 Y the other way pays a fee of 22, prices in 7,478 Y and returns
3,762 X. The pool then holds 1,011,238 X, 2,017,579 Y and 1,010,000 shares.

Burning 101,000 shares (10% of the supply) returns
`muldiv(101_000, 1_011_238, 1_010_000) = 101,123` X and
`muldiv(101_000, 2_017_579, 1_010_000) = 201,757` Y, leaving 910,115 X,
1,815,822 Y and 909,000 shares. The dust from rounding down stays in the pool, so
the remaining shares are worth a hair more, never less.

## Evidence

Everything below was run on this machine, offline, with the pinned toolchain in
this README. No network, no keys, no cluster.

### 1. The rules are proved

```
$ python3 -m crustcli program pool_accounting.crust --out-dir build
pool_accounting: PROVED. 32 of 32 rules, 4784 bytes, 12.2 s
Wrote pool_accounting.idl.json, pool_accounting.proof.json, pool_accounting.so to build
```

32 rules: the 3 `always` rules checked against each of the 5 instructions, plus the
`ensure` rules of `open`, `deposit`, `withdraw`, `swap_x_for_y` and `swap_y_for_x`.
The receipt is `expected/pool_accounting.proof.json` and the interface is
`expected/pool_accounting.idl.json`.

Proving the committed source again against that receipt reproduces it:

```
$ python3 -m crustcli program pool_accounting.crust --receipt expected/pool_accounting.proof.json
MATCHES: proved again, 32 rules, the same 4784 bytes
  program 6cef4ec348a9e4f91a46c921d1e040dc960d12d2c1192700d106d9ba1c3230d3
```

### 2. The compiled program agrees with an independent model

`test_pool_accounting.py` proves the program, runs named cases in a local Solana
VM (LiteSVM, no network, no keys), and compares every result and every resulting
pool state with a plain-Python integer model written from the specification. The
model shares no code with the program.

```
$ PYTHONPATH=sdk/python python3 test_pool_accounting.py
program: pool_accounting, 32 rules proved, 4784 bytes ELF

named cases: 9 (5 refusals)
case                       instruction    want  got   code   agree state after
deposit ratio held         deposit        True  True  None   True  x=1010000 y=2020000 shares=1010000
deposit ratio off by one   deposit        False False 6003   True  x=1010000 y=2020000 shares=1010000
deposit zero               deposit        False False 6002   True  x=1010000 y=2020000 shares=1010000
swap x->y                  swap_x_for_y   True  True  None   True  x=1015000 y=2010079 shares=1010000
swap x->y slippage         swap_x_for_y   False False 6010   True  x=1015000 y=2010079 shares=1010000
swap y->x                  swap_y_for_x   True  True  None   True  x=1011238 y=2017579 shares=1010000
withdraw 10% of shares     withdraw       True  True  None   True  x=910115 y=1815822 shares=909000
withdraw all shares        withdraw       False False 6005   True  x=910115 y=1815822 shares=909000
withdraw zero              withdraw       False False 6005   True  x=910115 y=1815822 shares=909000

sweep: 7776 sequences of 5 operations, 38880 steps (12960 refusals), 0 mismatches

all cases and sweep steps agree with the model
```

The sweep enumerates **every** sequence of five operations from a six-entry
alphabet (ratio-correct deposit, deposit off the ratio, swap each way, a swap that
must be refused for slippage, a withdrawal of 1% of the shares), each on a fresh
pool: 7,776 sequences, 38,880 steps, of which 12,960 are refusals. Every refused
step is refused by the `require` line it is meant to hit, and every step leaves
exactly the state the model predicts.

### 3. The rules catch three broken versions

`check_broken.py` proves the original and then each variant, and expects each
variant to be refused:

```
$ PYTHONPATH=sdk/python python3 check_broken.py
original      PROVED   32 rules, 4784 bytes
broken_reserves_drained.crust          REFUSED  2 rule(s) broken, mentions withdraw: True
broken_open_without_minimum.crust      REFUSED  2 rule(s) broken, mentions open: True
broken_dilution_round_up.crust         REFUSED  1 rule(s) broken, mentions deposit: True

negative controls behave as intended
```

The witnesses the prover prints are concrete:

```
broken_reserves_drained      withdraw: always x > 0 && y > 0
  values: burn = 1
  before: pool.x = 1, pool.y = 1, pool.shares = 1
  after:  pool.x = 0, pool.y = 0, pool.shares = 0

broken_open_without_minimum  open: always x > 0 && y > 0
  values: x = 1, y = 0, fee_bps = 0
  after:  pool.x = 1, pool.y = 0, pool.shares = 1

broken_dilution_round_up     deposit: ensure pool.shares * old(pool.x) <= old(pool.shares) * pool.x
  values: dx = 1, dy = 1
  before: pool.x = 18446744073709551613, pool.shares = 9223372036854775805
  after:  pool.x = 18446744073709551614, pool.shares = 9223372036854775806
```

A smaller control is worth recording honestly: removing only
`require burn < pool.shares` still proves, because `require out_x < pool.x` and
`require out_y < pool.y` already make a full burn impossible, and removing only
the two reserve guards also still proves, because `out_x = muldiv(burn, x, shares)`
cannot reach `x` while `burn < shares`. Both guards have to go before a rule
breaks. The explicit bound is redundancy kept for the reader, not a check the
prover needs.

### 4. The build is deterministic

Two builds from a clean output directory, in two separate directories, from the
same source and the same pinned toolchain:

```
ELF   6cef4ec348a9e4f91a46c921d1e040dc960d12d2c1192700d106d9ba1c3230d3  (both builds, byte-identical)
IDL   96e2d5120584ff258122aa5f48a065a09294441ba69ec6455c7df41682ed72be  (both builds, byte-identical)
receipt  differ in one field only: "seconds" (12.1 s vs 12.3 s); every other field,
         including elf_sha256 and all 32 rule verdicts, is identical
```

So the program bytes are reproducible, and the receipt is reproducible apart from
its wall-clock timing field. The ELF hash is the one to compare between machines;
a receipt hash will not match byte for byte unless the build takes exactly the same
time.

## Pinned versions and exact commands

| Component | Version |
| --- | --- |
| Crust checkout | `4b3b4c142dfb6e8ba576ebc86c334b1770faafa6` (2026-12-27T16:34:50-05:00) |
| Python | 3.10.12 |
| z3-solver | 5.5.0 |
| solders (LiteSVM) | 0.29.0 |

```sh
git clone https://github.com/Solizardking/Crust && cd Crust
python3 -m pip install z3-solver==5.5.0 solders==0.29.0 jsonalias==0.1.1 typing-extensions==4.16.0
python3 -m crustcli program pool_accounting.crust --out-dir build
python3 -m crustcli program pool_accounting.crust --receipt expected/pool_accounting.proof.json
PYTHONPATH=sdk/python python3 test_pool_accounting.py
PYTHONPATH=sdk/python python3 check_broken.py
```

`test_pool_accounting.py --no-sweep` runs the nine named cases without the sweep.

## Files

| File | What it is |
| --- | --- |
| `pool_accounting.crust` | The program |
| `test_pool_accounting.py` | Proves it, replays named cases and the sweep against the independent model |
| `check_broken.py` | Proves the original and expects each broken variant to be refused |
| `broken_reserves_drained.crust` | Negative control: reserves and shares can reach zero |
| `broken_open_without_minimum.crust` | Negative control: a pool can be opened empty |
| `broken_dilution_round_up.crust` | Negative control: shares are minted above pro-rata |
| `expected/pool_accounting.proof.json` | The proof receipt for the committed source |
| `expected/pool_accounting.idl.json` | The IDL for the committed source |

## SHA-256

```
SHA256  pool_accounting.crust                97abbdaf4384e62a22671219314c0ce1ab50fb711141f522205e41fd8ce2e04f
SHA256  pool_accounting.so (built, not committed)  6cef4ec348a9e4f91a46c921d1e040dc960d12d2c1192700d106d9ba1c3230d3
SHA256  expected/pool_accounting.proof.json  96228dbf9ddf6a5d20414eb30e7859e171cd4e5d8fbe0b53271bfd1b6dcd900e
SHA256  expected/pool_accounting.idl.json    96e2d5120584ff258122aa5f48a065a09294441ba69ec6455c7df41682ed72be
SHA256  test_pool_accounting.py              261192fd7f7ca79f367ca877c620659e2c68fc33496e62222df5277defb60c03
SHA256  check_broken.py                      01a10bb6e4bf64a80080e17744e14f1d5188da27c7fdc76a0d622705c9c903a7
SHA256  broken_reserves_drained.crust        464a4d54e0d59017896b10a1ef5f85146f1da2f1033c489adbf9ba7c57eb8792
SHA256  broken_open_without_minimum.crust    ebb8bcf8c60b748e8458afb259b65edded4c32832735057ca00b7aa09250ab39
SHA256  broken_dilution_round_up.crust       fa65a04b24ac99dcc72968c2ad4a03604153cdd740843acdf043fd7b57fe0f2c
```

## What is not run, not proved, or out of scope

- **Not deployed.** Nothing was built for or sent to any cluster, and no transaction was signed.
- **No compute-unit measurement.** The replay reports the VM's own unit counts, but no
  comparison against another program or an on-chain target was made.
- **Numbers only.** The program does not hold or move tokens, so nothing here covers SPL
  transfers, token accounts, or an LP token mint.
- **No per-LP fee accounting.** Fees stay in the reserves and accrue to every share
  proportionally; there is no per-position reward debt and no claim instruction.
- **Overflow stops the instruction.** Arithmetic never wraps, so a reserve near the `u64`
  limit makes a deposit or swap fail with error 2 instead of clamping.
- **The proof is not an audit.** It covers the rules written in the file, not a rule
  somebody forgot. Crust's prover and Z3 are trusted, and the LiteSVM run does not model
  compute limits or the Solana loader.
- **`always` rules assume the program is never upgraded** to different code.
- **Only synthetic values.** Every number in this document is invented for teaching.
