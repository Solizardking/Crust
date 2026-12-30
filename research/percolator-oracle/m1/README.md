# M1: compiled fictional observation report

This small local demonstration stores the summaries of fictional unsigned integer readings in a program-owned teaching record. The three M0 helper definitions are included unchanged, checked by the replay script. No market or asset semantics, publisher authentication, real prices, oracle integration, settlement or deployment.

Reproduce from the pinned base compiler and verification trees in receipt.json, with Z3 5.5.0:

```sh
PYTHONPATH=. python3 -B research/percolator-oracle/m1/prove.py > receipt-local.json
cmp research/percolator-oracle/m1/receipt.json receipt-local.json
```

The scoped exact compiled-byte proof and 10 declared rule checks passed; ELF 1,336 bytes. Two fresh receipts were byte-identical. The receipt deliberately omits variable timing. The verifier byte check is separate from the rule count. M0 host replay is separate. No LiteSVM or Agave execution has been performed for this artifact, no full runtime conformance or Percolator parity, no production price-oracle qualification. Do not use it for protocol decisions or connect it to real markets.

AI-assisted original research; independent review and owner DCO required.
