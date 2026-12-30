# M10: isolated provider qualification plan

Candidate underlying instruments: AAPL, NVDA, META. The official [Pyth Terminal documentation](https://docs.pyth.network/pro/pyth-terminal) lists these in the package discussed for Polymarket; this does not mean a general free trial includes these instruments. Coverage and permitted usage depend on the provider agreement. No authenticated account, subscription, key, price capture or commercial entitlement has been established.

Review gates:
1. Obtain the provider's written access and permitted-use information for an offline research evaluation. No API key or credential should appear in the repository, evidence files, or chat.
2. Review issuer identity against M8 and distinguish tokenized representations from the underlying securities. Document differences in hours, corporate actions, redemption/access terms and data semantics.
3. Have a qualified independent reviewer assess supported provider verification, exact release version and signing-key lifecycle. Do not equate documentation with a successful integration.
4. Preserve a separately reviewed evidence record of what was checked, missed or unavailable. No prices used for decisions, no market execution, no release until qualification is complete.

References: [Pyth access guide](https://docs.pyth.network/pro/acquire-api-key), [Pyth usage limitations](https://docs.pyth.network/pro/faq), [contract versions](https://docs.pyth.network/pro/contract-addresses).

Status: pending provider access and usage rights; compiled authentication not implemented; no production claim.
