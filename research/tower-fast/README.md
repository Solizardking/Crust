# One-vote finality on Tower and Proof of History

**Question.** Can a faster finality path on Tower + PoH be shown never to finalize two conflicting
blocks, even after a network partition?

**Answer.** Yes, for the rules written below, with a limit on faulty stake. Lean checks the proof.
This is a proof about the rules, not about a running validator, and nothing here votes.

## The fast path

> A block is final as soon as **at least 80%** of the stake has voted for exactly that block.

It is one round of ordinary Tower votes. No new message, no new vote rule, no change to a validator:
anyone who counts votes can apply it. Correct validators keep the two rules Agave 4.5.2 already has:

1. **Lockout.** Don't vote off the fork of a vote that still locks you out.
2. **Switch.** Don't leave the fork of your last vote unless more than 38% of the stake is locked out on,
   or has later voted for, the other side.

| Certificate | Safe with faulty stake up to | Lean |
|---|---|---|
| more than 2/3, today's optimistic confirmation | 4.66% | `today_no_conflict` |
| **at least 80%, the fast path** | **18%** | `fast80_no_conflict` |
| 80% block against a block more than 2/3 have rooted | 18% | `fast80_vs_rooted` |

The general rule is `confirm + switch > all + faulty` (`no_conflict`). 80 + 38 - 100 = 18.

## Why a partition can't break it

Take a final block `b` and the *first* correct voter that would leave it. It needs 38% of the stake
on the other side. None of that can be correct voters of `b`:

* one that voted on the other side **before** `b` with a lock that long could not have voted `b`;
* one that did so **after** `b` would have left `b` earlier, and we took the first.

So the 38% must fit into the stake that did not vote for `b`, plus the faulty stake. At 80% there is
no room for it. Hence nobody correct ever leaves (`stays`), and a second certificate would need them.

The network is not trusted anywhere. The log holds every vote ever signed, and a validator acts on any
part of it, however old. A partition, a delay, a loss and a late repair are choices of that part.
Proof of History is used for one thing: slots rise along every chain, so lockouts are counted in
slots and no clock is trusted (`Tree.strict`).

## The limit is real

`attack_past_the_bound` is a run in Lean where every correct validator keeps both rules, 4.73% is
faulty, and two conflicting blocks get two thirds each. In the same run no block reaches 80%.

`simulate.py` is a second reading of the same rules, in Python. Its hostile mode has no fork choice:
correct voters take any vote the rules allow, on any old view. 10,000 runs per row, `results.json`:

| Rules | Faulty up to | Runs with two conflicting 80% blocks | … two conflicting 2/3 blocks |
|---|---:|---:|---:|
| Agave's | 4.66% | 0 | 0 |
| **Agave's** | **18%** | **0** | **572** |
| Agave's | 30% | 1,051 | 1,981 |
| without the switch rule | 18% | 7,981 | 8,694 |
| without lockouts | 18% | 692 | 1,120 |
| counting any fork as the other side | 18% | 118 | 703 |
| also counting votes for descendants | 18% | 105 | 761 |

The last row matters: a certificate must count votes for **exactly** the block, as Agave does. A
validator that voted only for a child may have voted elsewhere in between, so it can't be counted.

In 36 runs that split two and three ways and then heal, 0 conflicts; 35 confirmed new blocks after the
last heal, and one with no faulty stake had not yet done so when the run ended.

## What this does not say

* **Not liveness.** Nothing promises that 80% is reached or that a split heals in a given time.
  `smaller_side_has_room` is arithmetic only: with 18% silent, all sides but the biggest see 38% elsewhere.
  Over 20% offline there is no fast certificate, and one waits for the root as today.
* **Not Agave.** The rules were read from the pinned files in `SOURCE-PINS.json`. No Agave code was run
  against this model, and no theorem connects the two.
* **Not covered:** Agave lets a validator leave without the 38% count when its last vote was rolled
  back as a duplicate block, and it is lenient after a restart with a missing ledger. It also keys forks by
  slot, where this model keys them by block. A validator doing so has to count as faulty here, or needs
  its own proof. The same goes for a validator that lost its tower.
* **One stake table.** Voters and stake are fixed. A change of epoch is not modelled.
* **Signatures are assumed.** A vote counts as signed by its voter; nothing here checks bytes.
* **Obeying the switch rule is not visible on chain.** Agave puts a default hash where the switch proof
  would go, so a validator that skips the rule is faulty but can't be caught from its votes.
* **Not today's mainnet.** Votor replaced Tower there (see `../afterglow`). This is for a network that
  runs the classic rules.

## Next, if this is to run

Agree on the duplicate-block case, add it to the model, then replay recorded votes through Agave's own
`check_switch_threshold` and this model and compare. No voting or keys are needed for either.

## Check it

```bash
cd research/tower-fast/lean && lake build && lake env lean CheckAxioms.lean
```

```bash
python3 research/tower-fast/simulate.py --json /tmp/results.json && cmp /tmp/results.json research/tower-fast/results.json
```

```bash
python3 -m unittest discover -s research/tower-fast/tests
```

`CheckAxioms.lean` fails if a theorem uses anything but Lean's three standard axioms. Lean 4.36.0, no other
package. The slot tower is the one in `../afterglow`; `slots_tower` proves this one is the same.
