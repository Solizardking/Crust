# Benchmark and market freshness

The benchmark dashboard and `crust_benchmarks` MCP tool report the
latest *published* benchmark receipt separately from the latest main-branch
benchmark workflow. The static comparison rows remain recorded results;
check `recorded_rows_only` and `loop_status` before quoting them.
A matching successful workflow and receipt no more than seven hours old
are required for current status. Missing, malformed or mismatched evidence
is unavailable or stale; the old recorded pass never becomes a new pass.

GET /api/benchmark-status uses a shared 120-second process cache.
GET /api/market-overview and `crust_market_overview` use a 15-second
process cache. Both are read-only, rate-limited and use fixed upstreams.
The dashboard refreshes observations rather than re-running benchmarks;
the existing six-hour benchmark schedule is unchanged.

Market observations distinguish:
- Percolator Devnet test state and oracle freshness. Price is withheld
  when the source is stale, refused, unavailable, or outside the 30-second limit.
- Devnet AMM test-token reserves as reported by the existing RPC adapter,
  after checking the Devnet genesis hash. Not independently proved state.
- Imperial external market observations, not an oracle input, trading
  quote, or affiliation. Stale order-book samples are withheld.

No wallet access, signing, execution, fund movement, or deployment is
introduced. Neither synthetic benchmark results nor this read-only
monitor establish mainnet readiness or continuous uptime.
