# Afterglow status, 1 January 2027

| Question | Status | Evidence | Next |
|---|---|---|---|
| Is a local certificate valid? | **demonstrated**, one validator | 127 in [v1](../afterglow/), 105 here | a capture with several validators |
| Who had which stake? | **demonstrated** for the epochs that genesis fixes. **Blocked** after them | `unavailable` for 67 certificates of v1 | prove stake from a checkpoint's bank state |
| Does the block descend from the checkpoint? | **demonstrated**, 104 links | [`qualification.json`](qualification.json) | skipped slots and forks, on real bytes |
| Does the proof fit the program that runs? | **demonstrated** for our checker. **Untested** for Agave's Rust code, which is compared and not proved | [`TRUST.md`](TRUST.md) | none planned |
| Will blocks become final? | **untested**. No statement yet | none | state it with delivery, stake and timing written out |
| Has someone else reviewed it? | **blocked** on a reviewer | every number here is author-reported | name a reviewer |
| Does it run on a Mac? | **untested** | one command in [`README.md`](README.md) | the owner runs it |
| Hosted CI | **blocked**: the account's billing lock stops every job before it starts | the checks on the pull request | the owner clears the lock |
| Public read-only page | **untested**: not built | none | after review, with its own approval |
| Public voting | **NO-GO** | one local validator shows nothing about it | every gate above, then a separate decision |

## Public update, a draft that is not posted

> Crust Afterglow can now check a final Alpenglow block and the chain behind it from raw bytes, offline. 104 links of a local test chain, checked by a program proved in Lean and by Agave's own hash tree code. One local validator, run by us. Not a production validator, and not a verification of Alpenglow. Code and limits: (link to this pull request)
