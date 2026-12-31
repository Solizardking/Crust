# M7: shared fictional sample correspondence (offline only)

Replays the same 32 ordinary nonfinancial lab readings in two separate local paths: standard Ed25519 host verification and the exact compiled M3 record running in LiteSVM 0.29.0. One initialization and 32 valid record updates match the expected fictional values; both fresh receipts are byte-identical. The M3 ELF remains 952 bytes and its digest matches the existing receipt. The host is not a trusted oracle adapter and the program does not verify signatures or infer provenance.

From the pinned base with Python, solders 0.29.0 and cryptography 50.0.0:
`PYTHONPATH=. python -B research/percolator-oracle/m7/replay.py`
Compare output to receipt.json. All deterministic keys and accounts are fictional fixtures, not real identities. No external RPC, assets, prices, deployment, Percolator interface or market execution.

Separate independent review of the preceding exact PR head (75fac626e487e5a952ce40fff75472bbb57a35d6) reproduced M0 (6,144 / 12,288), M1 (1,336 bytes, 10 rules), M3 (952 bytes, seven rules), M4 (80 local updates), and M6 (32 off-chain signatures); the recorded evidence remains scoped. Seven hosted workflows were not green. M7 is new AI-assisted local evidence and needs separate independent review.

Production oracle/source authentication: NOT IMPLEMENTED. Market connection, funding and risk-engine release: NO-GO until independently qualified. This research fixture is not an integration interface.
