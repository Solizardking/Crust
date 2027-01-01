# Lean Indexer M0 — offline, evidence-first block/transaction index

This is a separate lane from crustDAS #1370 (asset/account queries). The existing Observer transaction parser, CrustSDK address decoder, checked Crust functions and CV-STATE-01 captured Agave 4.5.2 blocks are reused; no new RPC, transaction submission, signing, database, service or credentials.

## Run from the repository root

```sh
PYTHONPATH=.:sdk/python python -B research/lean-indexer/replay.py
PYTHONPATH=.:sdk/python python -B -m unittest discover -s research/lean-indexer -p 'test_*.py' -v
lean research/lean-indexer/Index.lean  # Lean 4.36.0
```

The actual capture is a private local Agave node's confirmed data, slots 5–72. The capture.py getBlock query used confirmed commitment, not finalized, and the preserved blocks.json omitted previousBlockhash and parentSlot. M0 therefore does not assert verified parent linkage for those records. The fixture separates 162 actual included transactions from 6 attempted simulations that never landed; rejected on-chain transactions remain included. Transaction positions are zero-based within block; the first parsed wire signature is its identity (hex, not base58); the SHA-256 of full wire bytes is retained. No signature validation here. No independent execution replay is invoked in this lane. The replay verifies both file digests against the fixed capture pins before projection.

The separate synthetic fixture in the tests models an explicitly declared finalized-reported scope and parent anchor, including a skipped slot. It rejects parent mismatches; it does not demonstrate real-world finalized Solana observations. Future ingestion must bind raw finalized getBlock/getBlocks source responses and provenance, authenticate ancestry, and distinguish skipped slots from unavailable/pruned slots; it must never upgrade RPC finality reports into a local consensus proof.

The typed read-only SDK entry point is `crust_sdk.indexer.Index` with immutable Block, Scope and Transaction records. Scope is keyed by genesis, blocks by slot and transactions by slot/ordinal/first-signature. Scope-wide counts and order are checked. Repeated identical block ingestion is idempotent; conflicting duplicate slot or signature fails closed. The API returns a block or transaction position; missing lookup is scoped only, not global absence. The receipt is an index commitment, not bank hash; the declared source hash is just a scope declaration except when an adapter independently checks the named source bytes. Query receipts must be reproduced against the same capture and rules, never trusted solely by their own hash.

`rules.crust` uses checked u64 arithmetic for strictly advancing slots and ordinal bounds. The Python SDK invokes the real Crust reference interpreter, not a mock. Lean 4.36.0 checks nine abstract model statements for new reads, preservation of other keys, repeat idempotence, disagreement rejection, strict parent/child slots and hash agreement, and membership coverage relative to declared keys. No sorry, native_decide, or custom axioms. No theorem connects the Python/Crust executable to this model or proves SHA-256/authenticity. The finite tests are separate empirical evidence; they do not turn the runtime into a proven implementation.

## Next milestones
1. Preserve read-only finalized getBlock/getBlocks captures and raw manifest, with explicit genesis and predecessor hash. Record unavailable/pruned/skipped status instead of inventing continuity.
2. Connect CV-17 runtime receipts to exact captured block and transaction identity, without assuming whole-bank hash agreement.
3. Add durable checkpoint/index storage, cross-RPC disagreement evidence, restart integrity and reorg handling; bound resources and add independent reproduction.
4. Extend Lean correspondence to the exact executable projection and prove the receipt serialization/refinement; then layer on DAS asset evidence, account/program indexing and opt-in MCP read methods.
5. Mainnet shadow follows separate review. No deployment or real-money action implied.

AI-assisted research. Maintainer DCO review/sign-off and independent reproduction must precede merge.

