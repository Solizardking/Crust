# Crust Query on current main: what holds and what does not

**Status: research. Not a replacement for jq.** CQ gives the right answer in all 38 race cases, but wrong answers to many ordinary filters.

Checked on 29 December 2026 on Linux x86-64 with gcc 13.3.0, Zig 0.15.2 and jq 1.7, on the stack of [#680](https://github.com/Solizardking/Crust/pull/680) and [#879](https://github.com/Solizardking/Crust/pull/879) merged into `main`. The CQ source is unchanged. These are checks by one reviewer, not an independent audit.

## Results

| Check | Result |
| --- | --- |
| The 38 race cases, built from source | 38 of 38 correct. 37 equal jq 1.7. jq refuses `defs`, so that one is compared with the specified empty output |
| Two builds | Identical binaries |
| Stream engine, 2,000 generated cases | Pass, same counts as recorded |
| Native engine and library | Pass |
| Generated programs at six optimization levels | 0 mismatches in 6,000 runs |
| Full engine with address and undefined-behavior checks | No fault in about 5,400 random filters |
| **Random small filters against jq** | **204 wrong answers in 2,000. CQ refused 1,348 and matched jq in 448** |

Speed was not measured again.

## Wrong answers

CQ reports success in all of these:

| Filter | Input | jq 1.7 | CQ |
| --- | --- | --- | --- |
| `tojson`, `tostring` | `[1]` | `"[1]"` | `""` |
| `length` | `"é"` | `1` | `2` |
| `.[1:]` | `"é"` | `""` | Half a character, which is not valid UTF-8 |
| `add` | `{"a":1,"b":2}` | `3` | `null` |
| `flatten` | `{"b":true}` | `[true]` | `[{"b":true}]` |
| `1/2` | `null` | `0.5` | `0` |
| `min`, `max`, `add`, `sort`, `.[0]` | Wrong type | Error | `null` or `[]` |

The last row is 156 of the 204. To see more:

```sh
python3 research/crust-query/full/build.py --out /tmp/cq-full
python3 research/crust-query/full/compare_jq.py --cq /tmp/cq-full --jq /usr/bin/jq --runs 2000
```

CQ also refuses some valid input: a number, an empty string or an empty array on its own with a stream filter such as `.`.

## What this means

- The race results can stand as results for those 38 filters. They do not show that CQ is a faster jq.
- CQ should refuse what it cannot do. Until `compare_jq.py` finds no wrong answer, do not offer it to users.
- A fix changes the CQ source, so it needs new measurements. The receipts here and in [#1086](https://github.com/Solizardking/Crust/pull/1086) are for the current source.
