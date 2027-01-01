# Qualification dossier · 29 December 2026

Where the Crust validator and the Crust × Percolator oracle stand, and what each needs before a release decision. This is documentation. It deploys nothing. The exact revisions, file hashes and claims are in [qualification.json](qualification.json).

## Verdict

| | Mainnet | Devnet |
| --- | --- | --- |
| **Percolator oracle** | **NO-GO** | **NO-GO.** No program here checks where a price comes from |
| **Validator** | **NO-GO** | Voting **NO-GO**. A non-voting node is **not ready** |
| **Observer** | Not used | Online and read-only. It is not a validator |

## Decisions

| Decision | Validator | Oracle |
| --- | --- | --- |
| Research evidence ready to review | Yes | Yes |
| Independent review complete | No | No |
| Isolated rehearsal qualified | No | No |
| Release candidate qualified | No | No |
| Public release authorized | No | No |

Each "No" needs its own evidence and the owner's decision. A later row cannot be "Yes" before the rows above it.

## Validator

Stack: [#1079](https://github.com/Solizardking/Crust/pull/1079) → [#1095](https://github.com/Solizardking/Crust/pull/1095) → [#1098](https://github.com/Solizardking/Crust/pull/1098) → [#1100](https://github.com/Solizardking/Crust/pull/1100) → [#1162](https://github.com/Solizardking/Crust/pull/1162). All are open drafts.

| Claim | Result | Status |
| --- | --- | --- |
| CV-15 bank hashes, from a reference snapshot | 51 of 51 on macOS and on Linux ARM64 | Reported by the owner |
| CV-15 restart from a clean checkpoint | 6 restores, 34 hashes | Reported by the owner |
| CV-16 allowed programs | 163,718 programs, 0 differences | Author's run, x86-64 |
| CV-16 ordinary instructions | 1,752 transactions, 0 differences | Author's run, x86-64 |
| CV-16 function calls and stack | 936 transactions, 0 differences | Author's run, x86-64 |
| CV-16 on ARM64, abrupt stop, consensus | None | Not run |

[CV-EVID-01](../cv-evid-01/README.md) reviewed the documents of #1095, #1098 and #1100, and lists the [open gaps](../cv-evid-01/QUALIFICATION-GAPS.md). It was finished before #1162, which since then closes one part of the first gap: function calls and the stack. Syscalls are still refused.

**Why it cannot follow devnet as a node yet.** Most real programs use syscalls, read-only data or calls between programs, and none of these run. It also starts from a reference snapshot, and it has no networking, block propagation or consensus.

What has to come first, in order:

1. Syscalls, read-only data, heap and calls between programs, each compared with Agave.
2. A bank that builds its complete state itself, and recovery after an abrupt stop.
3. The same results on ARM64, and an independent review.
4. Consensus, fork choice and vote safety in an isolated local cluster.
5. A non-voting devnet node that stays in sync. Voting is a separate decision after that.

## Oracle

Stack: [#1101](https://github.com/Solizardking/Crust/pull/1101) → [#1137](https://github.com/Solizardking/Crust/pull/1137) → [#1140](https://github.com/Solizardking/Crust/pull/1140) → [#1141](https://github.com/Solizardking/Crust/pull/1141) → [#1144](https://github.com/Solizardking/Crust/pull/1144) → [#1159](https://github.com/Solizardking/Crust/pull/1159). All are open drafts. #1138 and #1139 stand beside it.

[#1159](https://github.com/Solizardking/Crust/pull/1159) sorts 25 claims: 12 reproduced by the author's side, 5 reported, 3 missing, 2 failed and 3 not run. None is an independent review.

**Why it cannot go to mainnet yet.** The compiled Crust programs are teaching records with made-up values. They do not check a price's source, its age against the clock, or who may write it. The market tests used archived or made-up prices on one machine.

What has to come first, in order:

1. The missing files: the owner's Mac receipt for M14 and the M8 captures, with private details removed. A complete market result on Linux.
2. The provider's written answer on access and permitted use. The last check was refused with HTTP 403.
3. A compiled program that checks the source, feed, age and scale of a price, with proofs about its exact bytes.
4. The assigned reviews, PO-CONF-01 (M0) and PO-EVID-02 (M14), and an outside review of the program, its interface and the financial risk.
5. An isolated rehearsal on that exact revision, then the owner's release decision.

## What applies to both

- **Hosted checks:** no job has run on any of these heads. GitHub says that the account is locked over billing.
- **Sign-off:** of the listed heads, only #1137's commit has a `Signed-off-by` line.
- **Lean client:** [lean-solana-client #45](https://github.com/Solizardking/lean-solana-client/pull/45) has two newer commits than the handoff names. Both revisions are recorded. Its proofs were not run again here.
- **Observer:** on 29 December it had found no problem in the blocks it read, and it was about 1,450 slots behind with 8 gaps. It trusts one RPC server.
