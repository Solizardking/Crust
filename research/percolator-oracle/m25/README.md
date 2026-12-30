# M25: Devnet read-only qualification before deployment

Stacked on M24, Crust commit `46bb4254517437f31db1a5b63e71b71bcbe3d624`. **NO-GO for a live market, including Devnet; read-only qualification only.** No keys, transactions, account creation, trading, spending, or deployment.

## Independent checks
- M24 stored-receipt tests: 9/9, Python 3.12.16, Linux x86-64. Recomputes model hashes, not a fresh executable/validator replay.
- M23 historical signature and negative-control tests: 10/10, Solders LiteSVM 0.29.0 and PyCryptodome 3.23.0. Source provenance remains a separate gate.
- M25 preflight tests: 9/9 including replay of the recorded RPC bytes and freshness boundaries. The checker never reports a deployment-ready result.

## Real Devnet observation
The public Devnet RPC returned genesis `EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG`, Agave 4.5.2, and finalized context slot 538799954. The official receiver, verifier and Pro program accounts exist and are executable. The SOL/USD receiver account has the expected owner and full feed ID; its publish time was 1798643804, whereas the runtime Clock read 1798646007. Age 2203 seconds; M22's 30-second limit refuses it (6004). No caller timestamp rebasing. This is one RPC view, not independently authenticated signer state or a posted fresh update.

The minimum rent-exempt balance for the reported 1,456,680-byte M24 ELF plus 45-byte upgradeable ProgramData metadata was 3,751,396,475 lamports (3.751396475 test SOL), excluding temporary buffer, other accounts, and fees. This is a read-only estimate, not permission to spend.

## Reproduce
```sh
python3 -m unittest discover -s research/percolator-oracle/m25 -p 'test_*.py'
python3 research/percolator-oracle/m25/preflight.py --output /tmp/m25-new-receipt.json
```
The new snapshot must be unique. Avoid reusing the recorded value as a current quote.

## Required gates before Devnet deployment or market operation
1. Rebuild the locked wrapper at `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`, cargo-build-sbf 4.6.0/platform tools v1.52. Confirm the 1,456,680-byte ELF SHA `f6316ec6b4d5c1d57c7ac109aaf49be33fd56539bf02d6ed5be21be528345a8c` or record and independently qualify any different bytes.
2. Run the M24 `local_run.py` and `compare.py` commands from its README on the isolated Linux lab with the new ELF, pinned Agave 4.5.2, fresh output and no other local validator. Match errors, fees, per-account byte digests and persistence, not just successful instructions.
3. Independently establish Pyth receiver/verifier source-to-deployed-program correspondence, signer state and current configurations using at least two independent Devnet observations. Use supported Pyth update publishing with the official receiver; capture original signed payload and finalized receiver-produced account. Do not reuse the local genesis fixtures or their keys on Devnet.
4. Integrate M22 fail-closed freshness and source checks into the actual market update path; exercise fresh, stale, future, wrong owner/feed, replay, insufficient verification and failed-state immutability. A successful crank alone is not evidence of fresh data; require market freshness watermark and exact state evidence. Do not loosen the 30-second gate just to make the public feed pass.
5. Independently qualify a populated test-only market with deposits, position accounting, funding, settlement, liquidation and rollback; no real value. Verify compatible wrapper account initialization and authority rather than trying to transplant local genesis.
6. Owner-controlled deployment: new isolated Devnet-only keys, explicit Devnet RPC, verified cluster and ELF, sufficient test SOL, approved authority and rollback plan. Save program ID, ProgramData digest, deployment signature, market group and asset index only after actual successful deployment. No Mainnet use or production claim.

Official references:
- https://docs.pyth.network/pro/contract-addresses
- https://docs.pyth.network/pro/use-prices-on-blockchain/solana
- https://solana.com/developers/docs/programs/deploying
