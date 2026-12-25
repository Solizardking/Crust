# STK-02 | Which epoch earns the last credit?

Consider two fictional positions with 27 units each. Both delegate in epoch
0. One requests exit **just before** epoch 1 closes. The other waits until
**just after** that boundary. Both receive two units at the boundary, but
only the second earns another two during epoch 2.

| Request | Earning epochs | First full withdrawal | Units returned | Tenths discarded |
| --- | --- | --- | ---: | ---: |
| Before | 1 | start of 2 | 29 | 7 |
| After | 1, 2 | start of 3 | 31 | 14 |

The 14 tenths never become a unit. Each epoch discards its own fraction.
The third trace uses 9 units: the position earns **zero** and still exits.
These are hand-worked expectations in [traces.csv](traces.csv).

## What the public reference actually does

Source: [Solizardking/stake, Apache-2.0](https://github.com/Solizardking/stake/tree/2ad0a955a4e670fc287f32f735b6319cc09f2176).
The following line numbers refer to that revision. No reference code was
copied or executed.

| Operation | Reference behavior | Simplification here |
| --- | --- | --- |
| Initialize | [processor.rs 161–173](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/program/src/processor.rs#L161-L173) checks size, uninitialized state and rent coverage, then records metadata. | Start with positive whole units at epoch 0. |
| Delegate | [443–463](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/program/src/processor.rs#L443-L463) validates the amount and writes a Stake variant. | Delegate everything once. |
| Deactivate | [899–908](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/program/src/processor.rs#L899-L908) records deactivation at the current epoch, retaining the Stake variant. | Only active positions can request exit. |
| Withdraw | [796–865](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/program/src/processor.rs#L796-L865) accounts for remaining stake, history, lockup and reserves. Full withdrawal with stake remaining is rejected. | One full withdrawal after cooldown, then terminal. |

The [state enum](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/interface/src/state.rs#L200-L206)
has Uninitialized, Initialized, Stake and RewardsPool. Warming, active,
cooling and inactive below are model phases, not additional serialized tags.
The reference [activation calculation](https://github.com/Solizardking/stake/blob/2ad0a955a4e670fc287f32f735b6319cc09f2176/interface/src/state.rs#L828-L919)
depends on history. A fixed one-boundary delay is our assumption.

## Clock and accounting contract

An advance from e to e+1 first credits e, then changes phase. Requests
belong to whichever epoch is current when processed. No wall clock is read.

    empty --init--> ready --delegate--> warming --advance--> active
    active --exit--> cooling --advance--> inactive --withdraw--> closed

Ready, active and inactive may also advance without changing phase.
Warming earns nothing. Active and cooling each earn floor(principal / 10)
per completed epoch. No compounding. The held balance includes accrued
credits. Invalid actions raise before returning a new immutable state.

The Python event machine uses phase transitions. The separate Crust
calendar uses request timestamps: for entry E and exit X, eligible epochs
satisfy E < e <= X. Without an exit there is no upper bound. Release requires
e > X. Python also checks cumulative credit and discarded tenths against
the total eligible duration. A released position can remain idle.

## Reproduce offline

Use CPython 3.14.4, standard library only, with Crust compiler/interpreter
from commit 7b63f032b3340568ce4cae7f510c4670d2503ef7 (compiler tree
c8152a5c2c660a5be1d07236c2960c6a608246ef). From this submission's root,
with LF files, in a POSIX shell:

    git rev-parse HEAD:compiler
    (cd evidence/stk02 && sha256sum -c SHA256SUMS)
    python -I -B evidence/stk02/check.py

If the compiler tree has changed, copy just this evidence directory into a
clean checkout of the pinned revision first. No network access is needed.

The grid crosses eight principals (1, 9, 10, 11, 27, 99, 100, 101), four
entry epochs (0–3) and six exit delays (1–6). The Crust interpreter parses
and type-checks the pure functions and evaluates each schedule locally.
The longer check holds 99 units for 1,000 earning epochs, then compares
immediate withdrawal with 100 later dates. All return 9,099 units.
Maximum u64 is tested only on the three pure functions. Python totals are unbounded.
No Rust parity, formal proof, real reward calculation, authorization,
vote handling, splitting, merging, redelegation, partial withdrawal,
ABI support, live accounts or deployment. No upstream endorsement.

Observed output (the rejection count covers the grid only):

    19 fixture rows matched
    1536 epoch comparisons; 7008 invalid actions rejected
    long hold, 101 withdrawal times and u64 predicate edges matched

AI assistance: Codex drafted the model, tests and notes. Gemini reviewed
the synthetic test design. No private data was used.
