# M2: fictional share-accounting starter (Marinade-inspired)

Independent implementation of single-owner educational unit accounting, not Marinade ABI or source compatibility. It supports initial 1:1 shares, fixture reward credits, proportional floored deposit shares and complete ledger reset. The owner controls fictional unit credits; it cannot hold assets or mint tokens. No multi-user exchange or financial product. Reference source: https://github.com/Solizardking/liquid-staking-program/tree/ee498aa559e9def323ea87d8f84c2e7a3b5ccca2

13/13 scoped compiled-byte rules; 3,536-byte ELF. Ten successful local transactions match the independent integer ledger. Two repeats match receipts exactly. Deposit costs 147 CU in this constrained accounting-only workload. No matched Anchor build; cannot claim a performance win. No live cluster.

Replay from the compiler checkout with Z3 5.5.0 and Solders 0.29.0:
```sh
python3 crust program research/defai/promise-stake/share/share_model.crust --out-dir /tmp/crust-share
python3 research/defai/promise-stake/share/replay.py /tmp/crust-share > /tmp/crust-share.json
cmp /tmp/crust-share.json research/defai/promise-stake/share/receipt.json
```

Devnet readiness: independently rebuild and verify source/ELF/proof, show a matching local receipt, explicitly confirm test-only account and network, and obtain developer signature through Studio. Until then the status is LOCAL ONLY. A full protocol requires additional independently reviewed design and runtime conformance work; do not claim Anchor replacement or accept real funds.
