# M4: ordinary local runtime replay

On pinned base 51cc5d198bd567d684ab4f23488f94421ef79a0d with Solders 0.29.0, rebuild the M3 ELF and match its SHA-256 before running. One local initialization and 80 ordinary signed local updates agreed with the independent expected record. Two fresh receipts matched byte for byte. The test uses preallocated fictional accounts and an in-memory LiteSVM; no external RPC or asset use. It does not authenticate a source, establish real oracle semantics, test Percolator parity, or qualify a market.

Reproduce from repository root: `PYTHONPATH=. python -B research/percolator-oracle/m4/replay.py > /tmp/m4-local.json`; compare to `receipt.json`.

Next qualification gates: independently review the existing evidence and specification, establish authoritative source identity and trusted provenance via documented interfaces, assess runtime and operational assumptions through separate review, and require an explicit go/no-go before any market-connected implementation. No live deployment, real prices, transactions or funds.
