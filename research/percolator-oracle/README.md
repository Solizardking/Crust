# Percolator × Crust: fictional oracle observation module (M0)

Independent research in support of #1097. This original module is an offline teaching model, not a port of Percolator's oracle or an actionable price feed. No upstream affiliation is claimed.

`observation.crust` implements three bounded, pure functions for fictional integer observations: freshness relative to a supplied clock, median of three samples, and display spread. The values have no asset, unit conversion, market, or transaction semantics. Nothing here authenticates a publisher, verifies or consumes real feed data, prices financial positions, or authorizes settlement. It must not be connected to live markets or used for a protocol decision.

## Reproduce

From a Crust checkout with compiler tree `4467c37ea2eedf34245cd89f1fc4f0cf65f2201b` (base `51cc5d198bd567d684ab4f23488f94421ef79a0d`):

```sh
python3 -B -m compiler check research/percolator-oracle/observation.crust
PYTHONPATH=. python3 -B research/percolator-oracle/replay.py > receipt-local.json
cmp research/percolator-oracle/receipt.json receipt-local.json
```

6,144 fictional cases in the bounded corpus, 12,288 corresponding interpreter/generated-Python comparisons against independent Python expressions. Fresh repeated receipts matched byte for byte. Type-checking passed. This is host execution only; no formal proof, compiled sBPF replay, Percolator parity, market safety, public deployment, or consensus is established.

Next review: establish the intended observation specification, independently check the allowed scope, and retain a separate evidence receipt for any future local compiled-artifact correspondence. Do not infer production oracle readiness from these helpers.

Original Apache-2.0 research contribution; AI-assisted implementation and local replay, with maintainer review required.
