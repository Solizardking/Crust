# CV-EVID-03 · Which CV-16 forms have ordinary case evidence?

**111 of 113** pinned SBPF v3 forms are in the bounded inventory (98.23%). Of the 111 supported forms, **96** have a dedicated ordinary sweep and **15** do not. Of those 96, **92** are eligible as random target operations. The two calls are excluded from execution.

I found no count mismatch against the [author's receipt](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/receipt.json). The strongest platform claim for the expanded suite is **author-reported Linux x86-64**. The earlier ARM64 examples overlap only part of that suite. Zero differences, program outcomes and account equality remain author claims.

This [#1112](https://github.com/Solizardking/Crust/issues/1112) review maps individual forms to fixture groups and block-end observations. The [CV-EVID-01 audit](https://github.com/Solizardking/Crust/pull/1174) already checks the aggregate sums. The [form table](forms.csv) identifies operations excluded from mixed sampling. The source analysis below traces which early input triples recur and where the two transaction groups share a payer observation.

## Read the rows

One row per opcode. The reference is the **solana-sbpf 0.27.0 verifier for SBPF v3**, pinned with Agave 4.5.2. Ref, Frozen and Bounded correspond to the three inventory columns in [receipt lines 3–85](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/receipt.json#L3-L85). Direct and Mixed count target forms. Rights counts right-hand sample positions across forms before multiplying by 12 left inputs. Pairs and Fixed count slots and transactions only in the direct sweep. Early counts integrated preview transactions **per platform**, kept separate.

| Family | Ref | Frozen | Bounded | Direct | Mixed | Rights | Pairs | Fixed | Early |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| loads | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| stores | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| constant | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| alu32 | 25 | 0 | 25 | 25 | 23 | 506 | 6072 | 300 | 0 |
| alu64 | 25 | 5 | 25 | 25 | 23 | 696 | 8352 | 300 | 60 |
| byte_order | 2 | 0 | 2 | 2 | 2 | 6 | 72 | 24 | 0 |
| branches32 | 22 | 0 | 22 | 22 | 22 | 363 | 4356 | 264 | 0 |
| branches64 | 22 | 12 | 22 | 22 | 22 | 363 | 4356 | 264 | 0 |
| jump | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| exit | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| calls | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Total | 113 | 32 | 111 | 96 | 92 | 1934 | 23208 | 1152 | 60 |

In the CSV, flags are 0/1. `imm` and `reg` denote immediate and register variants. Load/store suffixes are sizes in bytes. A zero in a sample column means no dedicated entry in that group. Helper instructions can still occur, for example the load, store and exit in [the fixed wrapper](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L56-L70).

- **Why 32?** [#1098's earlier inventory](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv16/instruction_inventory.py#L6-L26) reads the [frozen dispatch](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv14/m3/sbpf.py#L17-L22), leaves the denominator unset and counts six branch predicates. Giving each its immediate and register form turns a raw sum of 26 into 32. The newer [inventory](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/instruction_inventory.py#L9-L27) expands these predicates. Separating loads from stores and jump from exit reconciles the [nine README groups](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/README.md#L36-L54) with eleven receipt families.
- **Which 96?** Each width has 12 ALU operations with immediate and register forms plus negation, and 11 branch conditions in two modes. Add two byte orders. Of these 96, 17 are frozen (5 ALU64 and 12 branches64) and 79 are outside the frozen set. The 12 preview forms are already inside those 79. The remaining 15 frozen forms account for the rest of the 111. [Form declarations](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/instructions.py#L7-L21).
- **Which 92?** [Mixed selection](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L78-L92) skips register division and remainder at both widths (`0x3c`, `0x3f`, `0x9c`, `0x9f`). Those four retain direct samples. Eligibility says nothing about actual draws or which paths a branch takes. The receipt gives no per-form mixed hit counts.
- **Which 2?** `0x85` and `0x8d` are call forms. The verifier comparison allows calls without resolving targets. The bounded interpreter excludes both. The [verifier cross-check](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/verifier_reference.py#L39-L48) removes EXIT on both sides of its observed-set comparison and reports the declared set size. Do not infer an observed positive example for every form from that field alone.

## From slots to state observations

**Direct samples.** [Input lists](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L24-L29) and [selection rules](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L43-L53) give the following counts. A position can reuse a value. For example, [MOV](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/instructions.py#L43-L44) returns the right operand regardless of the left input. Unary negation has a placeholder right value and byte order uses widths.

| Right positions | Per 32-bit family | Per 64-bit family |
|---|---:|---:|
| Seven ordinary ALU pairs and one negation | 7 × (13 + 20) + 1 = 232 | 232 |
| Three shift pairs | 3 × (32 + 40) = 216 | 3 × (64 + 70) = 402 |
| Two division/remainder pairs | 2 × (12 + 17) = 58 | 2 × (12 + 19) = 62 |
| Eleven branch pairs | 11 × (13 + 20) = 363 | 363 |

The divisor filter removes zero from the immediate list. The register list also loses 2³² and 2⁶³ at width 32 because their low words are zero. Two byte orders add 2 × 3 positions. Thus 1,934 × 12 = **23,208 pair slots**. All right positions for one form and left input share one transaction. [Case order](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L95-L105) gives 96 × 12 = **1,152 fixed**, then 200 mixed programs × 3 runs = **600 mixed**. The mixed runs contribute no slots to that 23,208.

**Where the extra 18 come from.** [Batching](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L108-L126) records each case key and one shared payer per nonempty block. [The M4 request](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv14/m4/replay.py#L54-L66) skips the initial empty block entry. Its touched list includes the leader, but the ordinary comparison set contains only case keys and the payer.

| Nonempty blocks, one-based | Fixed tx | Mixed tx | Payer observations | Named observations |
|---|---:|---:|---:|---:|
| 1–11 | 1,100 | 0 | 11 | 1,111 |
| 12 | 52 | 48 | 1 | 101 |
| 13–17 | 0 | 500 | 5 | 505 |
| 18 | 0 | 52 | 1 | 53 |
| Total | 1,152 | 600 | 18 | 1,770 |

Block 12 crosses the boundary. Counting each group in isolation would lose that shared context. These are block-end observations with a repeated payer, neither unique accounts nor complete bank snapshots.

**What the receipt can show.** [The comparison](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/ordinary_reference.py#L129-L157) checks normalized outcomes (status, error, fee, units) and represented [account records](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv14/m1/bank.py#L34-L40) decoded by [M4](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv14/m4/replay.py#L78-L86). Equality includes data, lamports, owner and executable. The result digest takes outcomes and key/data/lamports, omitting the last two account fields. The [verifier digest](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/verifier_reference.py#L45-L48) covers length-prefixed inputs. Neither digest by itself establishes the comparison results.

**Verifier decisions.** The [schedule](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/verifier_reference.py#L15-L30) gives (256 + 1 constant variant) × 7 register pairs × 7 offsets × 13 immediates + 8 boundary variants + 1 truncated case = **163,718 inputs**. The reported split of 16,463 accepted and 147,255 refused sums correctly. These are decisions, separate from the 1,752 bank transactions. Both [difference counts](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/receipt.json#L86-L125) are reported as zero.

## Which results travel across platforms?

All runs in this table are attributed to [the author's evidence log](https://github.com/Solizardking/Crust/blob/27bd773fd7e5c0a59acfe9a7e8160765686114cd/research/cv16/EVIDENCE.md#L3-L50). Early hashes are citations from that log. I did not check out those earlier revisions. The pinned texts for this review are listed below.

| Author record | Linux ARM64 | macOS ARM64 | Linux x86-64 |
|---|---|---|---|
| Scalar model, `bce48e0850ac1830905fdb8c992d863ade3d15ec` | 768 model comparisons | No separate count here | 768 repeated at #1098 |
| Standalone bitwise, `feade657e045d0771740ce8b2142af1a90185523` | 24 cases, output data | No separate count here | No separate count here |
| Integrated bitwise, `9287962777ae851e0ad3a09139774af5bc919ada` | 6 forms, 24 tx, 48 observations | Same | 24 bitwise executions¹ |
| Integrated shifts, `fad385b43e8dcbca8f9fbacf8081f81fca3c1b7e` | 6 forms, 36 tx, 72 observations | Same | 36 executions at #1098 |
| Expanded #1100, Rust 1.99.1 | No run recorded | No run recorded | 163,718 decisions, 1,752 tx, 1,770 observations |

[Scalar](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv16/scalar_replay.py#L5-L30) gives 3 × 16² model comparisons. [Standalone bitwise](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv16/bitwise_reference.py#L55-L68) checks output data. Only the two integrated groups count a case key and payer each time, giving 60 transactions and 120 observations per ARM64 platform.

¹ The x86-64 repeat at #1098 reports 24 bitwise executions once, with matching receipts and no separate standalone/integrated breakdown or account count. The log records failed or cancelled earlier CI jobs and no hosted run for the expanded suite. Do not add platforms, standalone cases or the [CV-15 bank totals](https://github.com/Solizardking/Crust/blob/f5a06ba4368aa49a00d510089b070dbb221f71d5/research/cv15/STATE-SCOPE.md#L59-L71) to the expanded receipt.

**How much overlaps?** Using #1098 as the preview definition, match only (opcode, left, right) in [early bitwise](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv16/bitwise_bank_reference.py#L22-L82) and [early shifts](https://github.com/Solizardking/Crust/blob/c8373e641a1f8db829e27362876f65a717ab92da/research/cv16/shift_bank_reference.py#L22-L93) against the direct sweep. The early right value 15 occurs in every corresponding new list. Three of four bitwise left values and five of six shift left values recur. The one absent left value in both groups is 65,535. Thus **48 of 60** early triples recur (6 × 3 + 6 × 5). All 12 forms recur. This static intersection establishes neither identical transactions nor an ARM64 run of the expanded fixtures.

## Repeat the document check

From the review checkout root, with Python 3.10+ and Git supporting `--no-lazy-fetch`, run the full reconciliation with all three PR heads and their listed blobs already present in the local object database.

```sh
python3 -I -B -S evidence/cv-evid-03/check.py --pins
```

[The manifest](sources.sha256) records raw SHA-256 and `commit:path` for 16 inputs. Each path is relative to the source repository root. These stacked heads may be absent from a main-only clone.

- [#1095](https://github.com/Solizardking/Crust/pull/1095) `f5a06ba4368aa49a00d510089b070dbb221f71d5` · CV-15 boundary
- [#1098](https://github.com/Solizardking/Crust/pull/1098) `c8373e641a1f8db829e27362876f65a717ab92da` · frozen dispatch and previews
- [#1100](https://github.com/Solizardking/Crust/pull/1100) `27bd773fd7e5c0a59acfe9a7e8160765686114cd` · expanded inventory and receipt
- `research/cv16/receipt.json` at #1100 · 3,230 bytes · SHA-256 `47f87b76a8282cb464f4b7764194595efb1429f60fb4b79c0f6da4c393615da9`

The check stops on a missing or changed input. It reads local Git blobs with transport disabled. Without `--pins` it verifies only the review tables, local file digests and arithmetic, and prints that limitation. Form labels, sampling rules, the missing left value and platform attributions are static readings. The checker verifies the arithmetic from these inputs, including the four exclusions, 48 shared triples and block split. It does not interpret the upstream source. A successful full check ends with `16 raw blobs matched. Receipt counts agree. No execution results reproduced.`

**Limits and review.** Codex assisted with static reading, tabulation, drafting and cross-checks. No upstream code was imported or run. I did not rebuild reference executables, recompute their hashes or result digests, or reproduce CI or ARM64 runs. The bounded scope excludes division-by-zero outcomes, memory faults, compute exhaustion, syscalls, inter-program calls, stack, heap, read-only data and formats beyond single-segment v3. Signature checks, full runtime and voting remain false in the ordinary receipt. This runtime workstream does not satisfy the [#1087 protocol review gate](https://github.com/Solizardking/Crust/issues/1087). No network workflow, target interaction, signing, deployment or funds were involved in the review.
