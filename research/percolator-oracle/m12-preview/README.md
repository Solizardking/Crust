# Crust Oracle research workspace — M12 preview

Stacked on #1137 at `0df2e45e6a240a2781a5a1098e4440009c731646`. Open index.html locally; no server, external scripts, API requests or credentials are needed. Each count is a historical evidence snapshot, not live market data.

## Data research and provider boundaries

- Pyth: owner reports 22 real_time entitlements. Confirm actual plan, symbols, and display/redistribution rights, separately from signed payload and instrument verification. The key remains server-side. Pyth Pro and Core are distinct; the Pro signing key rotation is documented for Jan 7, 2027. See https://docs.pyth.network/pro/subscribe-to-prices and https://docs.pyth.network/pro/contract-addresses.
- Birdeye: owner reports an API key on Railway. Its documented token/pair market data can complement the inventory, not authenticate oracle prices. Perpetual-specific coverage, quota, and rights remain unknown. See https://birdeye.so/data-api and https://birdeye.so/data-api/terms-of-service.
- Backpack M8: 193 historical catalog entries; 104 perpetuals and 89 spot. Raydium / Sunrise direct mapping is still under review. Distinguish underlying security, issued asset, spot pool and derivative.
- The initial public view should display only synthetic data and public evidence metadata. No raw licensed price data until provider permissions are confirmed. A separate, access-controlled operator-only read-only pilot can be proposed after owner approval of provider use and quota.

## Proof Passport for fictional market qualification

A receipt should identify specification revision and digest, exact compiler and toolchain pins, compiled artifact digest, Lean theorem identifiers and theorem statement scope, kernel/checker records, ordinary local replay counts, and limitations. Record independent review and the exact reviewed revision. A model proof is not a proof of an ELF; a compiled proof is not a proof of market economics. A passport is evidence metadata and must not grant execution or release authorization. Preserve the existing Proof Passport format/version, and treat extensions as proposals rather than retrospective claims.

Suggested release review milestones (not deployment instructions):
1. Document fictional market specification and its assumptions, including oracle provenance, accounting, and unit conventions. Identify what the Lean model claims and what remains outside it.
2. Obtain independent compatibility review of the pinned upstream interfaces. Keep real provider data isolated from program execution.
3. Reproduce the ordinary fictional local compiled artifact and Lean scope; record reproducible hashes. Review the model-to-artifact correspondence separately.
4. Independent review of release readiness and operational controls before any human-authorized Devnet rehearsal. Mainnet, real markets and funds stay out of scope until separately assessed.

## Observer and validator roadmap

- Observer: maintain a read-only Devnet service, visible liveness versus freshness, explicit gap history, provider availability and provenance. Retain a durable checkpoint, publish dated operational receipts, and do not confuse RPC finality with consensus verification.
- Validator: freeze the CV-15 bounded evidence and review CV-16's claimed 111/113 v3 instruction coverage. Independently reproduce the ordinary positive corpus on Linux and macOS. Report missing runtime categories and coverage denominators instead of claiming complete execution. Full independent bank state, reference parity and private consensus review remain distinct release gates; voting remains off.
- Proof passports can link these evidence runs to the exact source and artifact without changing validator consensus.

No live provider requests, API keys, public price redistribution, on-chain program, deployment, signing, market execution, or payment are included.
