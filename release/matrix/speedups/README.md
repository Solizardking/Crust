# Two speedups, repeated: #1263 and #1313

Both drafts were already there. I did not write a third. I asked: are they as fast as they say, and do they still give the same answers?

**Yes, with one exception: the swap pool is proved only 1.10 times faster.** The machine, the day and the person are not those of the drafts, but both belong to the same project. This is a repeat, not an outside review.

| CPU seconds, middle of five | Before | After | |
|---|---:|---:|---:|
| Optimize the launchpad, #1263 | 4.867 | 2.804 | 1.74 × |
| Optimize a small program, #1263 | 0.003 | 0.003 | no gain |
| Compile without optimizing, #1263 | 0.016 | 0.016 | no gain |
| Prove piggy_bank, #1313 | 0.206 | 0.142 | 1.45 × |
| Prove agent_budget, #1313 | 0.950 | 0.615 | 1.55 × |
| Prove ticket_reservation, #1313 | 1.483 | 0.973 | 1.52 × |
| Prove escrow, #1313 | 3.331 | 2.173 | 1.53 × |
| Prove token_escrow, #1313 | 10.540 | 5.769 | 1.83 × |
| Prove swap_pool, #1313, middle of three | 15.288 | 13.882 | **1.10 ×** |

Every round is in [times.json](times.json). Programs do not get smaller or cheaper on chain: their bytes are the same.

## The same answers

| | Result |
|---|---|
| All 271 `.crust` files, plain and optimized, both drafts together | 542 of 542 the same: 151 times the same bytes, 391 times the same refusal |
| 12 small programs and 288 damaged copies, proved by both versions | 312 of 312 the same whole answer, without the time and the number of questions to Z3 |
| Tests of both drafts, the compiler, the SDK and the proofs | 73 of 73 |

Most files that are refused are specifications or libraries, not programs. 95 of the damaged copies are still proved, by both versions. Those I looked at changed a byte that the machine does not read, or a check that another check makes unnecessary.

**Reading #1313:** it keeps facts in a list and gives them to Z3 only when it has to ask. It answers some questions itself when the known limits of each number already decide them. Where it skips a question, it takes the cautious answer. I found no place where it could prove more than before for a wrong reason.

## Not shown

Equal answers on these programs are a test, not a proof that both versions always agree. ARM64, hosted checks and an outside review did not run. **Both drafts still need the owner's sign-off.**

```bash
python3 repeat.py compile OLD NEW     # two checkouts of the repository
python3 repeat.py prove OLD NEW
python3 repeat.py time OLD NEW        # on a quiet machine
```
