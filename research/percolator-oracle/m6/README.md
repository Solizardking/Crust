# M6: provenance qualification canary (offline only)

Small, nonfinancial fictional lab fixture: 32 ordinary Ed25519-signed instrument messages verified using the standard cryptography library (50.0.0); two deterministic receipts match. The public deterministic fixture key is for this local test only and cannot establish any real source identity.

Reproduce with Python and cryptography 50.0.0: `python -B research/percolator-oracle/m6/canary.py` and compare to receipt.json.

This verifies ordinary signatures in a separate host canary, not the compiled program or a live feed. A numeric label, valid fixture signature, and bounded adjustment do not establish market truth. No actual provider identity, signed price payload, on-chain signature enforcement, market integration or Percolator parity is provided.

The preferred path for a real provider is an established, independently reviewed authentication mechanism rather than custom cryptography. See the official [Pyth Solana guide](https://docs.pyth.network/pro/use-prices-on-blockchain/solana) and [contract version information](https://docs.pyth.network/pro/contract-addresses). We reviewed the documentation summaries; direct downloads returned HTTP 403, so no claims of byte-pinned current documentation or actual provider integration are made. The current Percolator upstream describes itself as educational research, not safe for real funds: https://github.com/aeyakovenko/percolator.

Next review: identify the exact supported provider contract and reference interface, obtain independent confirmation of provenance and version, and establish a documented nonfinancial local correspondence experiment with reviewed fixtures. Production use remains NO-GO.
