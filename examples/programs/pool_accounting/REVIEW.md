# Reviewing this in five minutes

Everything below runs offline. No wallet, key, cluster or network is touched.

## 1. Prove it and compare with the committed receipt

```sh
python3 -m pip install z3-solver==5.5.0 solders==0.29.0 jsonalias==0.1.1 typing-extensions==4.16.0
python3 -m crustcli program pool_accounting.crust --out-dir build
python3 -m crustcli program pool_accounting.crust --receipt expected/pool_accounting.proof.json
```

Expect:

```
pool_accounting: PROVED. 32 of 32 rules, 4784 bytes, 12.2 s
MATCHES: proved again, 32 rules, the same 4784 bytes
  program 6cef4ec348a9e4f91a46c921d1e040dc960d12d2c1192700d106d9ba1c3230d3
```

The ELF hash is the stable comparison between machines. The receipt itself will
differ byte for byte only in its `seconds` field; every other field, including
`elf_sha256` and all 32 verdicts, is identical.

## 2. Run the replay and the sweep

```sh
PYTHONPATH=sdk/python python3 test_pool_accounting.py
```

Expect: `9` named cases (`5` refusals), then
`sweep: 7776 sequences of 5 operations, 38880 steps (12960 refusals), 0 mismatches`,
then `all cases and sweep steps agree with the model`.

`test_pool_accounting.py --no-sweep` skips the sweep (about 1 s instead of 20 s).

## 3. Check the negative controls

```sh
PYTHONPATH=sdk/python python3 check_broken.py
```

Expect: the original proved, and each of the three variants refused on the rule it
was written to break:

```
broken_reserves_drained.crust          REFUSED  2 rule(s) broken, mentions withdraw: True
broken_open_without_minimum.crust      REFUSED  2 rule(s) broken, mentions open: True
broken_dilution_round_up.crust         REFUSED  1 rule(s) broken, mentions deposit: True
```

## 4. What to look at if you only read code

| Question | Where |
| --- | --- |
| Are the rules the interesting part, or boilerplate? | the six rows of the README table, then `deposit` and `withdraw` in `pool_accounting.crust` |
| Is the independent model really independent? | `Model` in `test_pool_accounting.py`: plain Python integers, no import from the program or the SDK |
| Does the sweep actually assert state, not just success? | `step()` compares `(x, y, shares)` after every step, including refused steps |
| Are the negative controls single-variable? | each variant differs from the original by one guard (plus its header comment) |

## What this does not cover

No deployment, no cluster, no signing, no compute-unit comparison against another
program, no token transfers, no per-LP fee accounting. The proof covers the rules
written in the file, not a rule somebody forgot. Crust's prover and Z3 are trusted,
and the LiteSVM run does not model compute limits or the loader. The full list is
at the end of the folder README.
