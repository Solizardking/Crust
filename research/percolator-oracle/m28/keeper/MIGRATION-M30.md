# Moving the live keeper to the durable fee journal

Status: **prepared, not done**. The live Devnet keeper still runs the version of [#1327](https://github.com/Solizardking/Crust/pull/1327). The move needs the owner's explicit yes, and mainnet stays NO-GO.

## What the review of M29 found

I ran [#1350](https://github.com/Solizardking/Crust/pull/1350) at `724cc49b` on another x86-64 machine. An AI agent did this, so it does not replace a human review.

| Claim of M29 | Here |
|---|---|
| 30 of 30 checksums | the same |
| 78 of 78 tests | 77. The one about a read-only folder fails for root, who can write there. As another user it passes |
| Three networks in LiteSVM | the same numbers: open 100%, 99.71% and 79.99% of the time |
| Real fees from a local Agave 4.3.2 | the same result with **4.5.2**, 10,000 lamports for one good and one failed transaction |
| The new tests guard the changes | yes: they fail when `fees.py`, `keeper.py` or `migration_review.py` is the old one |

Two local validators at the same time disturb each other. One of the two did not start, and alone it did.

It also found three things that would have hurt the live keeper:

1. **The journal never got shorter.** It takes about 8 MB a day at 43,000 transactions, and the volume has 500 MB, so it would be full after about two months. Now `fold` replaces finished days by one sum a day. The file stays near 28 MB. Unresolved reservations always stay.
2. **A crash after the move would have been final.** The host starts the same command again, and the carry-in in it was refused once the journal existed. Now the same carry-in, day and amount, may start again and adds nothing. Any other one is still refused.
3. **The worksheet was for December 31 only**, and wanted the details of about 43,000 transactions a day from two archives. `carry_bound.py` needs only the list of signatures and a few balances.

## Is a transaction ever lost?

The journal keeps the fee of a transaction that never lands reserved for ever, by design. From 01:15 to 02:58 UTC on December 31 the live keeper counted 3,035 transactions, and its balance fell by exactly 3,035 fees, apart from 222 lamports that strangers sent. So none was lost. If 2% were, that would hold back about 0.004 test SOL more each day. Watch `pending_reserved`. Nothing writes it off by itself.

## The move

Each step waits for the owner.

1. Merge the stack #1341, #1343, #1347, #1350 and this one, after real sign-offs and a review.
2. Pick a second Devnet provider with a full archive. The public one alone is a refusal.
3. Stop the keeper service. From here on the test market closes after 30 seconds, as it should.
4. Run `python carry_bound.py --first URL --second URL`. It takes one to two minutes and only reads. Go on only with exit status 0. If it says that the old keeper still sends, its last transactions were on their way: run it again.
5. Start the new version once with `--initial-reserved-today` (its `carry_in_lamports`) and `--initial-reserved-day` (its `utc_day`), on the same volume and with the same wallet. Do it before midnight UTC.
6. Look at the log: `settled_today` begins at the carry-in, and the market opens. Then take both arguments out again.

**Back again:** the old version does not read the journal and starts its count at zero, so its cap of a day would begin anew. Keep `fees.sqlite3` and tell the owner. Never delete or make a new one.

A rehearsal on December 31 with one provider and the keeper running found 5,536 signatures, so at most 27,680,000 lamports, while the balance had fallen by 24,879,440. It refused for both reasons that it should.

NOT RUN: ARM64, the Docker image, a second provider, a human review, hosted CI (billing lock), and the move itself.
