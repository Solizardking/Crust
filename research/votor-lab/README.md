# Votor lab

A made-up network of 5 to 11 validators runs the voting rules of Agave 4.5.2, and a Lean program with a safety proof replays every single decision. Nothing is signed, nothing listens on a port, and no key exists here.

**Voting stays NO-GO.** This is a simulation, not a validator and not consensus.

## Result

| | |
|---|---|
| Runs | 65 of 65 accepted: 13 scenarios, 5 seeds each |
| Votes that the proved checker looked at | 95,811, all allowed |
| Final blocks | Always one chain, and finality came back after every outage |
| Edited traces | 13 of 13 refused |
| A node that lost its vote history | Refused in 5 of 5 runs, at its first conflicting vote |
| 40% faulty stake | The chain splits in 5 of 5 runs, as it should: the proof needs less than 20% |
| Lean | 96 theorems, only the three standard axioms, no `sorry` |

The scenarios: everyone there, unequal stakes, 30% off (the slow path), a silent leader, late blocks (both fallback votes), loss with repeats and reordering, a partition, restarts, everyone restarting at once, stakes changing at a window boundary, too little stake for 15 seconds, 18% double voters with a two-chain leader, and most of these together. `scenarios.py` has the numbers.

## What is proved

On top of [Afterglow](../afterglow/README.md), which proves Votor safe for validators that keep certain rules:

- **`run_safety`** The rules are no longer an assumption. A node is a small program, `allow`, that says yes or no to each vote. Whatever the network does (loss, delay, repeats, reordering, partitions, restarts), with less than 20% faulty stake all final blocks are on one chain.
- **`file_safety`** The same for a recorded trace that the checker accepts. This theorem is about the program that ran on the 65 traces.
- **`slot_resolves`, `fast_final`, `slow_final`** Conditional progress: *if* every correct node has voted in a slot, all those votes have arrived, nothing in it is final yet and the parents inside the window are certified, *then* each correct node may complete a certificate for one block or for a skip. No time, no promise that a network ever gets there.

## What is Agave and what is not

`lab/agave/` holds seven files of Agave at commit `cc3309b5…`, byte for byte: the vote history, the stake counters behind the fallback votes, the parent tracker, the filter for conflicting votes, and their helpers. `lab/src/node.rs` and `consensus_pool.rs` retell `event_handler.rs`, `consensus_pool.rs` and `vote_pool.rs` by hand, function by function. A mistake in the retelling is possible. The checker would catch one that breaks a safety rule, and not one that only makes a node too shy.

One such mistake was found: without the finalization certificate that Agave puts in every block footer, a network never recovered from the 15 seconds with too little stake. The lab now has the footer.

## Files

`qualification.json` lists every gate as PASS, FAIL or NOT_RUN. [TRUST-MODEL.md](TRUST-MODEL.md) says what you still have to trust, [REPRODUCE.md](REPRODUCE.md) how to run it, and [localnet/PLAN.md](localnet/PLAN.md) what comes next.
