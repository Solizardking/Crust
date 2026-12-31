# M5: source and compatibility qualification checklist (review draft)

Status: NO-GO for market-connected use. The M3 record's numeric label is not source authentication, and M4 proves only ordinary fictional record replay.

## Source qualification

Use an established independently reviewed price provider and its documented validation mechanism, not arbitrary caller-supplied numbers, a router's displayed mark, or a numeric label. Distinguish public refresh submission from evidence authenticity. Maintain explicit source identity, units, freshness and confidence policy, documented failure behavior, and reviewed custody and economic assumptions before accepting a price for financial decisions. Require independent review of the exact program artifact and provider/version selection.

Primary reference: [Pyth Solana documentation](https://docs.pyth.network/pro/use-prices-on-blockchain/solana), [Pyth best practices](https://docs.pyth.network/pro/best-practices). Provider documentation describes verified data and public refresh operation; it does not certify this Crust artifact. No provider chosen or integrated.

## Percolator compatibility

Reference: independent research fork [percolator-crust](https://github.com/Solizardking/percolator-crust/tree/d6e83486a78cfcb5e3d3f676efd2c1ac2c3616d8); existing opt-in lifecycle lane [PR 21](https://github.com/Solizardking/percolator-crust/pull/21). That lane concerns bounded existing lifecycle research, not oracle ABI conformance. Do not claim support from it. Review the pinned documented interface, version, expected units and intended behavior; record gaps rather than extrapolating.

| Gate | Evidence |
| --- | --- |
| Local fictional observation code | M0/M1 |
| Abstract fixed configuration and bound | M2 |
| Scoped compiled fictional record rules | M3 |
| Ordinary signed local replay | M4 |
| Actual authenticated source | NOT IMPLEMENTED |
| Actual Percolator interface correspondence | NOT RUN |
| Independent final review | PENDING, PO-CONF-01 |
| Market display | Separate read-only preview only after review |
| Market execution or funding | NO-GO |

Imperial's read-only directory returned 124 distinct Phoenix-facing symbols on 2026-12-29; that is a catalog observation only, not validated price evidence or a Percolator market mapping. No live market endpoint is part of these fixtures. No transaction construction, real keys, live deployment, funding or financial decision path.
