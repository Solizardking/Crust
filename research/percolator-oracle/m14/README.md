# M14 · Our local Percolator SOL/USD market

| Field | Value |
| --- | --- |
| Cluster | Agave 4.5.2 localnet at `http://127.0.0.1:18999` when launched |
| Percolator program ID | `5oEzAP4izB65uRm2yDAEf9oALGwHpWkDfyKb8zBY3euC` |
| Market-group address | `5sAHJgXjaUPK3X1YQWV9x2ZvaS9VVaS3ENzFCNE8nzDu` |
| Asset index | `0` |
| Market generation | `1` |

The addresses are fixed local fixtures. Each invocation creates a fresh ledger and genesis hash. The market has one SOL/USD hybrid oracle leg, an empty portfolio, and a zero-supply collateral mint. The launcher turns the M13 post-accounts into genesis inputs and loads the exact M12 wrapper ELF. Its initial market target is the archived **59.615628 USD**.

## Launch on the replay host

From the Crust root, reuse the wrapper ELF and `m13_market_probe` executable used for the [M13 replay](../m13/README.md). Set these three paths to the ones on your machine, then run:

```bash
PYTHONPATH=".:research/percolator-oracle/m12:research/percolator-oracle/m13" \
  python research/percolator-oracle/m14/local_market.py \
  --validator "$AGAVE_VALIDATOR" \
  --elf "$PERCOLATOR_ELF" \
  --probe "$PERCOLATOR_MARKET_PROBE" \
  --output "$HOME/Crust-replays/percolator-local"
```

The launcher leaves the validator running in the foreground after the smoke check. Use Ctrl-C to stop it. Add `--check-only` to stop after verification or `--prepare-only` to generate the market and portfolio fixtures without starting Agave. The final `market.json` records the actual genesis hash and distinguishes a prepared fixture from a verified RPC run.

The local crank smoke check uses the second M13 capture with its publication timestamps rebased to validator startup. This supplies a temporary synthetic fresh update on localnet. Its price does not persist because the crank is an unsigned RPC simulation, and the seed ages out after 30 seconds. Restarting this launcher creates a fresh ledger and fixture. For the two historical, unmodified account captures, use the M13 receipt.

## Recorded verification

Agave 4.5.2 wrote the local genesis. Its ledger tool decoded the expected Program and ProgramData accounts, confirmed the exact **1,456,680-byte** ELF, and matched all four seeded accounts byte-for-byte. The recorded genesis and account hashes are in [market.json](market.json). The Linux execution sandbox rejected `io_uring`, so Agave stopped before RPC came online. The M13 market and crank still replayed successfully in LiteSVM. The launcher’s RPC crank remains to be checked on the replay host.
