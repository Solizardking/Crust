# CV-15 state qualification

| Area | Evidence | Remaining |
|---|---|---|
| Named application accounts | 300 transfers, 1,800 account observations, 7,200 represented fields | Full runtime account set and rent_epoch |
| Runtime-owned state | Clock, Rent and EpochSchedule byte layouts agree with typed local LiteSVM getters (13 fields) | Independently derive and verify runtime state against Agave |
| Commitments | Domain-separated projected account digest matches across ordinary runs | Complete reference bank-hash inputs, reference serialization, independent equality on complete bank state |
| Recovery | Local checkpoints replay | Full ledger recovery |
| Consensus | Not implemented | Review, qualification, private cluster and owner decision |

The fresh CV-14 M4 Agave 4.5.2 receipt matched on the owner's Mac (platform field excluded), but the Agave hash only agrees between its own reference runs. No independent Crust bank hash is computed. No votes, deployment or network activity.

Reference: https://github.com/anza-xyz/agave and #1087.
