# CV-17: the whole bank over the end of an epoch, the same as Agave

When an epoch ends, a bank does much that no transaction asks for. It moves stake, takes a fee from every validator, pays rewards and plans the next epoch. All of it ends up in accounts, so in the bank hash. Crust refused to go there. Now it computes every account and every hash across the end of an epoch, and Agave 4.5.2's own bank, with Alpenglow on, finds the same.

| | Same in both |
|---|---:|
| Blocks, each with its bank hash and the sum of all lamports | 1,414 |
| Ends of epochs | 22 |
| Accounts that those blocks changed, every byte | 46,973 |
| Transactions: error, fee and compute units | 2,182 |
| **Different** | **0** |

There are five made-up chains: epochs of 32 and of 45 slots, epochs that grow, one with 5,000 more stake accounts, which takes three blocks to pay, and one with more than the 2,000 validators that may take part.

## Who computes what

Crust takes the accounts of Agave's first bank, and nothing from Agave after that. It computes each hash from its own last one.

| | |
|---|---|
| **Computed by Crust**, then compared | The history of stake, and how much of each account works. Which validators take part, and the fee that is burned. The reward of each stake account, the validators' parts, who cannot receive theirs, and the block in which each is paid. What the next epoch may pay out. The leader's part of the fees. All sysvars, the sum of all accounts, the hash |
| **Given to both**, made up | How much each validator has earned. When stake starts, stops or is merged, and for whom. A validator that asks for another part. Lamports for delegators. Also each block's slot, time, leader and blockhash |
| **Refused** | Credits from before Alpenglow. An epoch without a block. Leaders chosen less than an epoch ahead. Rewards not fully paid when the next epoch begins. Rewards above what the epoch may pay. Older vote accounts |
| **Not covered** | See below |

What is given matters most. In a real chain votes earn the credits, and the vote and stake programs write these accounts. **Here nobody votes and those two programs do not run.** So this is the arithmetic of an epoch, not a validator that earned anything.

## The rules

[`epoch_bank.py`](epoch_bank.py) has them. Some are easy to get wrong:

- A validator's part of the rewards is the one that it asked for **an epoch earlier**. A change just before the end does nothing yet.
- If a vote account receives its own part, what other validators send there is **burned**.
- A wallet that would stay below the rent minimum gets nothing. That is burned as well.
- Lamports that a vote account owes its delegators do not count for the fee.
- If validators tie for the last of the 2,000 places, none of them gets in.

The tests change one rule at a time, 32 times, and each time a hash comes out different or Crust stops. The first try caught only 27 of 33: the chains did not have the cases yet, or the change made no difference. Each missing case was added, and then compared with Agave too.

## Run it

[The receipt](epoch-boundary-receipt.json) comes out again in half a minute. The tests take a minute and need no Agave:

```bash
PYTHONPATH=.:sdk/python python -B -m unittest research.cv17.test_epoch_boundary
```

```bash
cargo build --release --locked --manifest-path research/cv17/agave/Cargo.toml
```

```bash
PYTHONPATH=.:sdk/python python -B -m research.cv17.epoch_boundary --agave research/cv17/agave/target/release/epoch_boundary > NEW.json
```

A receipt from another build differs in `reference_executable_sha256` only.

## Not covered

- **Credits worked out from votes**, and so a real chain. Credits come from certificates of real votes, which Crust does not check.
- A chain that still runs Tower: rewards by points, and the epoch in which Alpenglow begins. Every chain here has Alpenglow from its first slot.
- Features that switch on at the start of an epoch.
- The snapshot of a public network. Its stake history, its vote accounts of older versions and its size are not tried here.
- Transfers to the incinerator, which Crust's bank refuses. Fees that are burned do go through it.
- Only run by its author, on one Linux machine. Not on a Mac.

Nothing is signed, nothing uses a network, and all validators share one public constant as their consensus key. **Public voting stays NO-GO.**
