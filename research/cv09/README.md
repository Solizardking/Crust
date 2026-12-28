# CV-09 M0: offline block-shaped balance observation

This first slice of #1053 does **not** implement a validator or a Solana wire
format parser. It models only ordinary successful legacy JSON transaction
balance metadata in fictional, contiguous block-shaped fixtures. Account
identifiers are fictional. There are no real transaction bytes, signatures,
loaded addresses, fees, account data, RPC endpoints, consensus or networking.
The slot field is local fixture metadata, not a claim that a public RPC block
contains that field. Other formats and outcome categories remain unsupported.

The fixture generator calculates transfers using ordinary integer arithmetic.
The SQLite observer instead consumes the recorded pre/post balances, checks
continuity and commits each fixture block and checkpoint together. Restart in
this experiment means reopening the database after a clean checkpoint, not a
forced crash. The independently implemented ingestion loop compares its final
state to the fixture arithmetic. No independent author review is claimed.

From the root, Python 3.10+ (standard library only), no credentials or downloads:

```
python3 -B -m unittest research.cv09.test_replay -q
python3 -B -m research.cv09.replay
```

The committed receipt records 100 fictional blocks / 1,000 ordinary fixture
transactions / eight accounts and checkpoint 50. An uninterrupted run and a
resumed run agree with the fixture reference. Digests identify these inputs and
outputs only. No compiled Crust program or proof is provided by this slice.

Next: separate independently supplied ordinary metadata fixtures, documented
format mapping against pinned official schemas, full account metadata, native
client integration and recovery tests before any consideration of public
cluster observation. Never use the fixture observer as a transaction verifier.
