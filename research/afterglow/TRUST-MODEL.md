# What you have to believe

A receipt is not believed. `receipt.py verify` makes it again from the files and compares every field.

| You trust | For what |
|---|---|
| The genesis hash that you type in | Which network this is, and its first keys and stake. It never comes from the receipt |
| `agave-bls-cert-verify` 4.5.2 and `blst` | The BLS signature. No new cryptography is written here |
| Lean 4.36.0's kernel and compiler | The proofs, and that the compiled checker does what was proved |
| SHA-256 | That two genesis files do not share a hash |
| `receipt.py` | Reading the genesis file. Agave's crates read it a second time and have to agree |

**Keys in genesis.** Agave asks for a proof of possession when a BLS key is registered. For keys written into genesis nobody has. An attacker who picks the genesis picks the outcome, so trust in the hash has to cover that.

## Premises of the safety proof

1. Less than 20% of the stake is faulty, in each slot's stake table.
2. Signatures cannot be forged: a valid certificate means that everyone marked did sign.
3. Correct validators keep `Rules` in `Votor.lean`, also across restarts. That needs a vote history that survives a crash.
4. The stake table changes only between leader windows. Epochs start at a multiple of four slots.
5. A block id fixes its parent.
6. The parent of a window's first block is backed by certificates. Agave also accepts a parent on the word of its own finalized root at startup; that path is outside the model.
7. The finalized blocks are above the model's genesis block.

Timing is no premise of safety. Liveness would need it, and is not proved.

## What a receipt does not show

Not the block's ancestors, not its accounts, transactions or prices, and not that a public network finalized it. The receipt lists this itself, in `not_shown`.
