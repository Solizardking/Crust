# What you still have to trust

- **The retelling.** `lab/src` was written by hand from Agave's code. Seven state files are Agave's own.
- **The trace.** The checker judges the decisions in it. It can't tell whether a real validator decided them. These came from the lab.
- **Signatures.** There are none. A vote counts because the lab says who cast it. In a real network that takes a BLS check, which [Afterglow](../afterglow/README.md) does on real bytes, separately.
- **The clock.** Time is a number in the simulator. The waiting times in `results.json` are made-up delays, so they say nothing about a real network's speed.
- **Blocks.** A block is a slot, a parent and a made-up ID. Nothing is executed, and every node agrees on each block.
- **Stake.** The tables are inputs. Nothing here authenticates an epoch's real stake. Historical stake is still missing for the certificates in Afterglow.
- **Fewer than 20% faulty.** The checker works this out from the declared list. On a real network nobody has that list.
- **Lean, its compiler and the parser.** `file_safety` is about `replay`. The parser and the printed report around it are ordinary code.

The model asks more than some nodes do and less than others: it accepts any vote that keeps the rules, also one that Agave wouldn't send. So "accepted" means safe, not "the same as Agave".
