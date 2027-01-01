# What you trust, and what is checked

**You choose:** the genesis hash. It is an argument of the command and never read from a receipt.

**You trust without a check here:** SHA-256 and the BLS library `blst`, the Lean kernel, Agave 4.5.2's crates for the signature, your compiler and machine, and that the validators in genesis really hold their keys.

| Layer | What is shown | How |
|---|---|---|
| Genesis | the file has the hash you chose. Keys, stake and ranks come from it | hash, and two readers: Python and Agave's crates |
| Signature | the named validators signed this slot and block id for this network | Agave's crate `agave-bls-cert-verify`. The BLS mathematics is **not** proved in Lean |
| Threshold | signers, ranks and the 60% and 80% limits | a program proved in Lean (v1), compared with Agave |
| Parent | the block id fixes the parent's slot and id, up to a 20-byte hash collision | a program proved in Lean, and Agave's own `merkle_tree.rs` |
| Chain | slots go down and the last link ends at the checkpoint | the same Lean program |
| Checkpoint | it has a certificate that passed all of the above | the v1 check |
| Agreement | two final blocks lie on one chain if less than 20% of stake is faulty | a theorem about a model of the voting rules (v1). **Not** proved about Agave's code |

## Proof and program

The Lean program that runs is compiled from the function that the theorem is about. Lean's compiler is trusted for that step. SHA-256 is written in Lean too, and the theorem holds for it as written. That it is the real SHA-256 is compared on 1,000 inputs, not proved. The Python code only finds files and passes text on. It can withhold a good receipt, but both programs still have to accept every link.

## What is missing

- **Later epochs.** Genesis fixes the stake of the first epochs only. After that the verdict is `unavailable`. Today's stake is never used for yesterday.
- **Block 0.** Its id is what block 1 says. Nothing here derives it from the genesis file, so use a certified block as the checkpoint.
- **Contents.** No account, transaction or price is shown.
- **Progress.** Nothing here says that blocks will become final, or how fast.
- **The public networks.** Their certificates need a stake table that can be authenticated, and we have none.
