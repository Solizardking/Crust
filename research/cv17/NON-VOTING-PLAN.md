# From this bank to a node that watches Devnet

**Status: NO-GO.** This is a plan to read and decide on. There is no command in it that starts a node. Nothing here votes, signs, rents a machine or spends money.

Three things are easily confused:

| | What it is | Today |
|---|---|---|
| Observer | Asks a public server and shows the answer. It trusts that server | runs |
| Replay | Runs blocks itself, and compares with Agave | local blocks only |
| Non-voting node | Gets blocks from other nodes and works out by itself what is true | does not exist |

## What a public snapshot needs that we do not have

The state before a block comes from a snapshot. [`cv_state_01/snapshot.py`](../cv_state_01/snapshot.py) reads and checks small local ones (version 1.2.0) completely. A public one:

| | Our reader | Devnet | Mainnet |
|---|---|---|---|
| Size of the full archive, January 1, 2027 | 64 MiB unpacked at most | 71.2 GB packed | 127.5 GB packed |
| Newer changes on top | not read | 10 MB | 256 MB |
| Where the accounts are kept | in memory | needs a disk store | needs a disk store |
| The cluster was restarted before | refused | yes, last at slot 470,551,419 | yes, last at slot 246,464,040 |
| Who says that this state is right | nobody | votes of known stake | votes of known stake |

Sizes are what `api.devnet.solana.com` and `api.mainnet-beta.solana.com` answer when asked only for the size. We downloaded neither.

Steps, each small enough for one reviewed change with local test files:

1. Read the archive as a stream, one account file at a time, with the accounts in a store on disk. Same checks, memory with a fixed limit.
2. Read incremental archives, and check them against the full one below.
3. Restarts of the cluster in the bank hash.
4. Keep only the accounts that the sampled blocks touch, but hash all of them.
5. Then replay one real block, and compare its bank hash. **This is the first result that would say something about Devnet.**
6. Check the votes for the snapshot's slot against known stake. Until then the state is as good as the server that gave it.

## Practice without keys and without a network

Everything in this list works today, on a clean checkout, and needs no key:

- [ ] Bank hash of all 68 local blocks, stop and restart after any block, clock over epochs, end of an epoch: [#1394](https://github.com/Solizardking/Crust/pull/1394), [#1427](https://github.com/Solizardking/Crust/pull/1427), [#1430](https://github.com/Solizardking/Crust/pull/1430), [#1437](https://github.com/Solizardking/Crust/pull/1437)
- [ ] The same receipts, byte for byte, on a second machine that somebody else runs
- [ ] The same on ARM64. Not run yet
- [ ] Old programs and the Devnet count: [OLD-PROGRAMS.md](OLD-PROGRAMS.md)
- [ ] The machine has no wallet, no Solana configuration and no route to the outside during the replay
- [ ] Each result is written down as same, different or not run. Any difference stops the list

## A later observation of Devnet, for the owner to decide

| | Proposal |
|---|---|
| What | Download one public snapshot, replay the blocks after it, and compare each bank hash. No identity, no gossip, no votes |
| Starts when | steps 1 to 5 pass on local files, and somebody other than the authors has repeated the receipts |
| Machine | Agave's own minimum for a node is 12 cores, 256 GB memory, 1 TB for accounts, 1 TB for the ledger and 1 Gbit/s ([requirements](https://docs.anza.xyz/operations/requirements)). For a replay of a few blocks less may do. We have not measured it |
| Cost | not known. It needs a real offer, and the owner's yes before anything is rented |
| Where the data comes from | public snapshot and blocks. Each file with its hash, server and time |
| What is kept | receipts and hashes for good. Snapshot and blocks only until the receipt is repeated |
| It stops when | a bank hash differs without an explanation, something unsupported is found, memory or disk reach their limit, the server asks to slow down, or the budget is used up |
| It does not show | that Crust follows the network, that it agrees with other nodes, or that it may vote |

## What is proved, and about what

| Work | About | It does not say |
|---|---|---|
| [#1411](https://github.com/Solizardking/Crust/pull/1411) Tower with a faster path, Lean | a model of votes and lockouts. Two blocks that conflict are never both final, if less than the assumed stake is faulty | anything about the protocol that Solana runs now |
| [#1407](https://github.com/Solizardking/Crust/pull/1407), [#1422](https://github.com/Solizardking/Crust/pull/1422) Votor, Lean | a model of certificates and their stake limits | that a signature, a stake table or a program is right |
| [#1409](https://github.com/Solizardking/Crust/pull/1409) vote lab | made-up, unsigned votes | that anybody voted |
| [#1423](https://github.com/Solizardking/Crust/pull/1423), [#1424](https://github.com/Solizardking/Crust/pull/1424) closed local networks | Agave's own nodes, watched on one machine | that Crust took part |
| Bank replays above | Crust's own results against Agave's | agreement between nodes |

None of them, and not all together, allows a public vote. Signature checks, the stake of each epoch, networking, fork choice, vote safety over a crash, and an outside review are open. Only the owner can allow the last step.
