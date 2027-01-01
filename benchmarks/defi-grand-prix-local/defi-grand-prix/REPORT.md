# Track G: Solana DeFi Primitive Grand Prix, local run

Offline synthetic run for dev. Nothing was pushed, posted, deployed, signed, or spent.
This is Track G (Real-World DeFi Arena). Track D on #793 is Crust Query vs jq.

## Revision

- Working clone: `/workspace/defi-grand-prix/src`
- HEAD `70fd5bed31f9faa9b7d02841d9aa6c6352d3132b` (Merge pull request #804), clean (`git status --porcelain` empty)
- `git diff --stat 566109af HEAD -- compiler/` is empty, so the compiler matches `566109af`

## Toolchains

- Crust CLI 0.1.0 (`./crust program`)
- Z3 5.5.0 from `/workspace/crust-rootbit-17/z3env` (system `z3` is not installed)
- Lean 4.36.0 installed, exact-ELF proof not run
- solana-cli 4.3.1, cargo-build-sbf 4.4.0, platform-tools v1.57
- host rustc 1.97.1 (via `RUSTUP_TOOLCHAIN=1.97.1`)
- Anchor CLI 0.32.1
- Pinocchio 0.11.2, pinocchio-system 0.6, pinocchio-token 0.6
- rattlec 0.4.0 (f3051535)
- Rootbit 3.5.0
- Five new lanes: LiteSVM bundled in solders 0.29.0, `with_mainnet_features()`, signature verification off
- AMM Arena lane: pinned LiteSVM 0.18.4 runners whose SHA-256 matches the recorded receipt

## Runtime caveat

The five new lanes and the AMM Arena lane are not the same runtime. Do not compare their CU numbers to each other as one leaderboard.

ABI is not identical. Crust and Anchor use 8-byte instruction and account discriminators. Pinocchio, native Rust, Rattle, and Rootbit use a 1-byte tag and packed little-endian arguments. Logical workloads and expected post-states are the same. ABI overhead is part of each implementation's measured cost.

Vesting `now` and staking `epoch` are instruction arguments, because Crust programs cannot read the clock. Vesting, staking, and the LP lane are accounting ledgers, not token custody. The LP program is Crust's `fictional_lp_pool`.

## Commands

```
cd /workspace/defi-grand-prix/harness
python3 run_grand_prix.py
python3 summarize.py
cd /workspace/defi-grand-prix/src
PATH=/workspace/crust-rootbit-17/z3env/bin:$PATH ./crust program <source> --out-dir ../proofs/<lane>
```

AMM Arena replay used the prebuilt runners in `/workspace/amm-arena-matched-audit/fixture_runner/target/release/` because an offline rebuild failed (missing cargo cache, then no space on /workspace). Runner hashes match the receipt:
- arena_litesvm0184 `d9e5bb18b5885a4a76af095cbb8ea2e1c13a395d21214e6dfde6319059ac71f2`
- anchor_litesvm0184 `9f9475eddf349161c5b9415c1c91a70a0449028220ea70260e17ec1cd74477fd`

## Results

Primary CU is the mean of successful measured actions for that lane. Refusal CU is the mean of expected refusals that were refused and left state unchanged. R marks a refusal in the per-case lists in `summary.json`.

### SPL token transfer with CPI (separate lane, but measured)

Crust emitted a real `sol_invoke_signed` (syscall 0xA22B9C85). All six implementations perform an SPL Token CPI. This lane is kept separate from the accounting lanes, and it is an equivalent comparison among the six.

| impl | ELF bytes | cases | primary transfer CU | refusal CU mean (min-max) |
|---|---:|---|---:|---|
| Crust | 2048 | 7/7 | 1238 | 98.25 (80-124) |
| Anchor | 79608 | 7/7 | 3053 | 3023.5 (2918-3149) |
| native Rust | 24480 | 7/7 | 4910 | 4004.25 (3210-4790) |
| Pinocchio | 10512 | 7/7 | 1247 | 746.5 (120-1367) |
| Rootbit | 1584 | 7/7 | 1179 | 684.75 (78-1299) |
| Rattle | 11024 | 7/7 | 2162 | 1431.5 (577-2283) |

Loss: Rootbit is 59 CU lower than Crust on the successful transfer, and Rootbit's ELF is smaller (1584 vs 2048).

### Constant-product AMM swap (AMM Arena lane, LiteSVM 0.18.4)

Replayed from the recorded matched artifacts. Each lane: corpus 105/105, fixtures 19/19, byte-identical to the recorded lane JSON.

| impl | ELF bytes | logged swap mean CU | no-log mean CU |
|---|---:|---:|---:|
| Crust optimized | 3288 | 295.50 | 95.50 |
| Crust baseline 646 | 5424 | 401.84 | 201.84 |
| Rattle 35110d3c | 7480 | 511.82 | 311.82 |
| Rattle f3051535 | 7480 | 511.82 | 311.82 |
| Pinocchio | 12104 | 743.48 | 543.48 |
| native Rust | 19344 | 1111.48 | 911.48 |
| Anchor | 102616 | 2099.98 | 1799.98 |
| Rootbit | not run | not run | not run |

Rootbit is not a lane in the matched AMM Arena receipt, so it was not measured here. Receipt SHA-256 `3a38b58f27d2fa6f25ad4fca838db00b687e7ac28ba0fa9ec7b7948163249635`.

### Escrow settlement (lamport escrow, release and refund)

Primary CU is the mean of release and refund.

| impl | ELF bytes | cases | settlement CU mean (min-max) | refusal CU mean (min-max) |
|---|---:|---|---|---|
| Crust | 4656 | 9/9 | 133 (131-135) | 76.2 (39-95) |
| Anchor | 131768 | 9/9 | 2198.5 (2118-2279) | 3832.8 (3401-4223) |
| native Rust | 22088 | 9/9 | 1149 (1130-1168) | 1001.2 (978-1025) |
| Pinocchio | 12088 | 9/9 | 152.5 (144-161) | 113.2 (105-125) |
| Rootbit | not run | not run | not run | not run |
| Rattle | 14848 | 9/9 | 1453.5 (1443-1464) | 512.6 (503-529) |

Rootbit not run: `close()` moves all lamports of a program account to one recipient and requires the state account to sign, so it cannot split a release between seller and buyer. A draft Rootbit escrow ELF exists (2184 bytes) and is not scored.

### Vesting withdrawal (accounting ledger)

Primary CU is the mean of successful withdrawals.

| impl | ELF bytes | cases | withdrawal CU mean (min-max) | refusal CU mean (min-max) |
|---|---:|---|---|---|
| Crust | 2824 | 12/12 | 101.43 (88-135) | 56.25 (35-77) |
| Anchor | 108680 | 12/12 | 2098.71 (2043-2238) | 3396.75 (3083-3811) |
| native Rust | 21232 | 12/12 | 815.57 (765-942) | 708 (689-733) |
| Pinocchio | 11824 | 12/12 | 168.57 (118-295) | 92.5 (79-110) |
| Rootbit | 2880 | 12/12 | 111 (95-151) | 58 (43-82) |
| Rattle | 12968 | 12/12 | 433.29 (415-479) | 367.75 (355-393) |

### Staking reward accounting (accounting ledger)

Primary CU is the mean of successful stake, unstake, and claim calls.

| impl | ELF bytes | cases | action CU mean (min-max) | refusal CU mean (min-max) |
|---|---:|---|---|---|
| Crust | 4104 | 13/13 | 149.67 (130-171) | 98 (54-159) |
| Anchor | 108928 | 13/13 | 2416 (2388-2426) | 3515.5 (3289-3751) |
| native Rust | 20936 | 13/13 | 930.67 (901-939) | 790.5 (695-879) |
| Pinocchio | 11664 | 13/13 | 283.67 (255-293) | 171.33 (81-256) |
| Rootbit | 2872 | 13/13 | 143 (136-150) | 94.67 (46-138) |
| Rattle | 12920 | 13/13 | 469.67 (463-477) | 405.83 (354-453) |

Loss: Rootbit is 6.67 CU lower than Crust on the primary mean, and Rootbit's ELF is smaller (2872 vs 4104).

### Liquidity pool deposits and withdrawals (accounting ledger)

Primary CU is the mean of successful initial deposit, deposit, and redeem calls.

| impl | ELF bytes | cases | action CU mean (min-max) | refusal CU mean (min-max) |
|---|---:|---|---|---|
| Crust | 9792 | 18/18 | 235 (163-251) | 130.62 (91-214) |
| Anchor | 130240 | 18/18 | 4435.43 (3707-5165) | 4687.38 (4303-5835) |
| native Rust | 25872 | 18/18 | 1409 (1142-1483) | 1111.88 (1038-1381) |
| Pinocchio | 20624 | 18/18 | 487.71 (219-560) | 223.5 (155-492) |
| Rootbit | 5216 | 18/18 | 239.43 (164-253) | 119.38 (82-219) |
| Rattle | 20880 | 18/18 | 884.43 (806-906) | 746.12 (690-860) |

Crust is lowest on primary CU. Rootbit's ELF is smaller (5216 vs 9792).

## Case counts

Five new lanes, measured implementations only: 345 cases, 345 passed, 0 failed. Of those, 188 were expected successes and 157 were expected refusals. Rootbit escrow is not run, so it is not in that count.

AMM Arena: 7 replayed lanes, each 105/105 corpus and 19/19 fixtures.

## Status

- Build: passed for every measured ELF. Rootbit escrow draft built but was not scored.
- Runtime replay: passed for the five new lanes on solders LiteSVM, and passed for the AMM Arena lane on LiteSVM 0.18.4.
- Scoped proof: Z3 compiled-byte proofs passed for the five Crust programs in the new lanes. escrow 9/9 rules, LP 74/74, vesting 7/7, staking 7/7, spl_transfer 2/2. Proof ELFs are byte-identical to the replayed Crust ELFs. This is not a Lean exact-ELF proof.
- Lean 4.36.0 exact-ELF: not run.
- Deployment: not run.

## Equivalence

Equivalent within a lane, with the ABI difference disclosed:
- SPL token transfer with CPI, all six, real CPI. Kept as its own lane.
- Escrow settlement, five implementations. Rootbit not equivalent and not run.
- Vesting, staking, LP, all six. These are accounting ledgers.

Separate lane:
- Constant-product AMM swap is the prior AMM Arena matched benchmark on LiteSVM 0.18.4. Do not merge its CU with the solders lanes.

## Artifacts

- `/workspace/defi-grand-prix/REPORT.md`
- `/workspace/defi-grand-prix/summary.json` sha256 `43f72d3fcd57f832926861757c701430ee7e5c47e51ea7a72f19878c3a4fc4be`
- `/workspace/defi-grand-prix/harness/raw-results.json` sha256 `f819a995b52084591ff3fc0569a5738945c07c9bf3845fb41631f4acc4ca8962`
- `/workspace/defi-grand-prix/harness/run_grand_prix.py` sha256 `cc789e6f0cf25b534a42139e454779ef7fe17914c797d0027d408482446f576a`
- `/workspace/defi-grand-prix/amm-arena/replay-prebuilt-runners.log` sha256 `5bf35fa1c269cb39eb611563c84949a816fb764d7c1861f261403bbb48772ea0`
- Competitor sources plus Rattle/Rootbit ELFs: `/workspace/defi-grand-prix/competitors-src-and-elfs.tgz` sha256 `87520e15e74f4ca1e159a981b9a7e05ea83079961f8bc13e7d696193505a3cd9`, extracted under `/workspace/defi-grand-prix/competitors/`. Anchor, native, and Pinocchio deploy ELFs were copied beside those sources. Full build trees remain in `/tmp/dgp-progs` (about 1.6G). A full archive is `/tmp/dgp-competitors.tgz`. /workspace is nearly full, so the full trees were not copied there.

Crust ELFs:
- spl_transfer 2048 `c52dfda24878ff4f4b7ec4184c2ee8f5b194b0e597456c6b82bc20abbef1bf38`
- escrow 4656 `aacebb059cda6cd4d13a85b437a0293675965faa6c5ae3b7f3d311450a95a7f1`
- vesting 2824 `19e3eb3100f958eadd423ec45aeb50884cfe2f69bab40af02f17c0ebc409f7cf`
- staking 4104 `6eca08a7d4515f19df61589ecfac94d9e836f15f182814898695c8ed7a1f34ea`
- lp 9792 `e6d50c7027658ea730159410cc2c76f6ce8b468945f5dd56363a5f69d7b6ba73`
- AMM optimized rebuilt 3288 `519adb22ae86b62f2479e4402e86918ecb4a19bdeba06787de82cdd7aeeeb381`

Competitor ELFs:
- spl anchor `d612b0c46585ada9819259e4d5ad8574a5c33a7efc0f97b234a32599438f8d1e`
- spl native `bffff99c5b2b801c79659a25c1383d3450f9d8e3bf28729dcee4f062ea13b604`
- spl pinocchio `fc3b53ab960e9dc8aa1c51e3e25e525041f51af996aadfa38b783f787617076d`
- spl rootbit `059c4fe5e08b5aed5e9407946fae6ea85caf23d984cc98c1427d3e4b5d968f54`
- spl rattle `3f43ab719bae991550eaff606ed3bec29cdbf2cb98b7ec3612d2e87a29a1b510`
- escrow anchor `ac9b68a83cf7c1bda43c75a3336baa46c9346297b4d6eaac4eb9a5560ab26f0b`
- escrow native `30497d264dcf98e177d1530e3711f45a5cf5e4fbb2cd6401293da76948b5933e`
- escrow pinocchio `f2266e7bdbc0b8652e7f8b8660dae3930d6f53616984e82e53bae885dd473675`
- escrow rattle `ea7f5d41a1995fe5ef0cfba44100c397ca41b4b8ac6f7f4e6eaa0ffd264c4b98`
- escrow rootbit draft, not scored `2b613bee959a215a25218bbeb3b3bb0b8eafa8941b600e3e0a4a220f1d732669`
- vesting anchor `4cc8e03cd3f148efd29fb799a44609b1bdaa89f3df3f03a6f7c61175cbb17994`
- vesting native `c0ff7e702717357434915fc675d37e80e2328b807016dd2a985f7240448f5ecb`
- vesting pinocchio `57eade0a6a87202cd8953a80fa4d6423f31eb7f162c44c7aae2b1b958c53c4db`
- vesting rootbit `6a77c52cb2cffc95fe800eb94b1a380420e6f0f6887713fe4687924a134ef90a`
- vesting rattle `a026e6b2717abbd1ab0daaa227c4dbc85ab135f93db851676b9872e5cef4927e`
- staking anchor `097a02c95fb2cd1f6b6a57f2ca4fa6a81c3bbc62fe386bdeed4570282c09de42`
- staking native `c80b66c34aa89c9ba3310084a500e74148dd3325d3b1d504a747ab6793cc5efd`
- staking pinocchio `a62dd5d874504022d3cdb3c8717cb8d9fe56c07fda49d2c22b70f1028f8e5a48`
- staking rootbit `995e29e8e8d2f89fee9ca8fee0705d44367479b239b484c58215e16c3f98430b`
- staking rattle `b827f529185c329a7c67505cf6354e28c36782b7ae633fe4d5fcf4bed6f2ecb7`
- lp anchor `2e3786628a4b1392cd13b32de7326576f2542a75c7276b177e508e294ab2a429`
- lp native `600ca1d37c09fae3eb3ddbaf54a251cb81f209be42045d66886206ba5c0b89f0`
- lp pinocchio `40270e87c8ab7ba8b6233683ac2ad4bc6b94be06e61049ae93f92666a35fe5a9`
- lp rootbit `56bab82b5fb0ab81fbf03a8a0826885308673dcfd77fda76da8bfaf15a081e5a`
- lp rattle `42ffbb8f90019e3c8d5010d5a2eeb5b4559ff242a86eae4bb86a65376594ec4b`

## Smallest next change and acceptance test

Smallest next change: replay the five new lanes on the same pinned LiteSVM 0.18.4 runner used by AMM Arena, without changing program logic, and add a Rootbit AMM lane only if an equivalent matched Rootbit program is available.

Acceptance test: the five-lane case results stay 345/345, refusals still leave state unchanged, and the reported CU is labeled with the runtime that produced it. Separately, a Lean 4.36.0 exact-ELF check of the five Crust ELFs, if requested.
