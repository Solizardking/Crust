# M18: current Core receiver observation and proof-policy candidate

Separate source evidence from market state. M17 demonstrated persistent state on an isolated Agave fixture with rebased timestamps. This milestone observes the real sponsored Core SOL/USD account without modification. Public read-only JSON-RPC getAccountInfo (finalized), then getBlockTime at the exact returned context slot. At 487618149 the account's full-verification tag, owner, discriminator, feed, mantissa/exponent and 24-second capture-time age match our scoped policy; E6 price 59,493,092. The account bytes and original replies are included. The endpoint is a trust assumption; this does not independently replay the receiver's cryptographic verification or prove chain inclusion. The observation is historical, not eligible for execution at a later time.

Run from this directory:

    python3 check_core.py
    python3 -m unittest -v

Six focused tests passed locally. PricePolicy.lean and ExecutablePolicy.lean passed Linux x86-64 Lean 4.36.0 kernel checking (warning as error): five projection theorems with no axioms; Boolean-evaluator/model equivalence and concrete capture-model acceptance use only propext. See lean-audit.txt. The equivalence covers the Lean evaluator only, not the Python parser or ELF. Model inputs are abstract predicates, not proof of provider authenticity or bytecode equivalence. No runtime transaction was run.

Imperial/Phoenix reference: the read-only Imperial router returned 124 catalog rows, 124 Imperial mark rows and 124 Phoenix midpoint rows. Of 121 symbol pairs present in both returned views, 116 numerical values matched (not necessarily identical observation time). The source shares Phoenix orderbook data; these are not independent attestations. Eight examples and provider-reported fetch timestamps are in venue-reference.json, including SOL, BTC, ETH, equities, FX and metal symbols. They are a reference-only observation, not settlement data, not independently authenticated or an instrument qualification. Missing mapping, stale or unavailable price yields no acceptance. No historical M17 fixture should be recertified using venue quotes.

Authoritative source references:
- https://docs.pyth.network/pro/sponsored-feeds
- https://docs.pyth.network/pro/contract-addresses
- https://docs.pyth.network/pro/pyth-core-upgrade
- https://docs.pyth.network/pro/use-prices-on-blockchain/solana
- https://api.imperial.trade/api/v1/docs

Next: independently pin the actual deployed receiver implementation and its verification evidence, confirm source provenance and licensing, build the model on the pinned Lean toolchain, independently check correspondence to the wrapper, replay the unmodified captured bytes under a historical isolated clock (not as a current price), then qualify the complete test-only persisted path and run a second-host replay. Pro/Lazer requires its distinct supported verifier and independently established signer state, including Jan 7 rotation; do not substitute an unsigned mark. Devnet comes after those gates and owner approval. No production or public-chain signing, no live configuration, real funds or deployment.

Receiver version evidence: receiver-image-observation.json records read-only finalized RPC observations of the upgradeable program and linked ProgramData at different context slots. The payload SHA-256 includes loader padding after its 45-byte metadata header. An upgrade authority is present; source-to-binary equivalence and receiver signature verification are not established. Raw executable bytes retained privately.
