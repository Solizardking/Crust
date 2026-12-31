# M13 · SOL/USD market wiring

An empty, single-asset Percolator v16 market now has a runnable local wiring test. The market authority initializes the market and configures asset 0 in hybrid mode with the original Pyth Core SOL/USD receiver. An unrelated fee payer cranks the market with a second finalized capture of the same receiver account.

| Step | Observed result |
| --- | --- |
| ConfigureHybridOracle | Source slot 487451898, target **59.615628 USD**, 6,336 CU |
| PermissionlessCrank | Source slot 487454792, target **59.493092 USD**, 50,827 CU |
| Repeat the second observation | Price, publish time and last-good oracle slot remained unchanged |
| Stale observation | `OracleStale` at 31 seconds while inside the configured soft-stale window |
| Same bytes under alternate receiver owner | `IllegalOwner` |

The configured and updated post-states were decoded by the same pinned wrapper source used to build the ELF. Both fixtures are read-only finalized-RPC captures and carry data hashes. The runner checks the exact M12 Linux build hash before starting. It sets the simulation clock to each capture's block time, uses consecutive local slots, and imports successful setup post-accounts into the fixture bank. The receipt measures a local empty market, including test budget instructions. It does not establish live update cadence, exposed-market behavior, or equivalence to the executable at any deployed program address.

## Replay

Build the M12 wrapper and host probe as described in the [M12 README](../m12/README.md). From the Crust checkout, with M12's Python environment active and `work` set to the wrapper build directory used there, run:

```bash
m13="$PWD/research/percolator-oracle/m13"
cp "$m13/market_probe.rs" "$work/wrapper/examples/m13_market_probe.rs"
(
  cd "$work/wrapper" || exit
  cargo build --locked --example m13_market_probe
)
PYTHONPATH=".:research/percolator-oracle/m12" \
  python "$m13/replay_market.py" \
  "$work/wrapper/target/deploy/percolator_prog.so" \
  "$work/wrapper/target/debug/examples/m13_market_probe"
```

The runner requires the hash in the M12 receipt. A build with a different hash needs its own explicitly reviewed receipt before this runner can use it.

## Target market preflight

For an existing market, obtain the cluster, wrapper program ID, market-group address, asset index and the public oracle-authority address. Inspect the deployed ProgramData and confirm the intended ABI. Read the market's current asset generation, authority epoch and next oracle observation sequence from the account state. The local market's generation, epoch and sequence are fixture values. Check that the market is eligible for reconfiguration and verify the receiver owner and SOL/USD feed ID on the target cluster.

Use those target values and a fresh receiver update in an unsigned `ConfigureHybridOracle` simulation. Decode the returned market account and check the target price, publish time and feed ID before requesting authorization to apply the change. For the keeper, simulate `PermissionlessCrank` with a compatible portfolio account. Confirm freshness and confidence limits against the target feed's observed availability. This replay uses a 30-second age limit, 50 bps confidence limit and 60-slot soft-stale window for the local fixture.
