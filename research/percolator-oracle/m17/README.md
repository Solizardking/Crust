# M17 local persistent-state canary

A separate, test-only harness reuses M14's exact program image and fixture setup, starts a fresh isolated loopback test validator, signs one ordinary fictional crank using a new ephemeral genesis-funded test key, waits for finalized status, records before and after account hashes, stops the process and reopens the same ledger without reset. No wallet files, network selection, public RPC URL or funds. It must run on a supported isolated host with no other test validator on gossip port 8000. It checks the exact image and genesis identity before submitting the local-only fixture transaction. The restored state must equal finalized post-state bytes. No production/authentication claim: price timestamps are rebased exactly as in M14.

The original source passed Python syntax compilation. The owner subsequently ran the exact pinned harness on Linux ARM64, finalized the local fixture transaction, restarted the same ledger, and recovered identical post-state bytes. See [owner receipt and independent archive checks](owner-linux-arm64-dec29/README.md). The owner Linux ARM64 host has the pinned Agave, ELF and probe. Run from Crust root at the original M17 harness pin with the M12/M13/M14 paths on PYTHONPATH; script located in this folder. Use the original fixture-only test environment, not a wallet-enabled or public cluster environment. Capture the complete receipt and logs, independently check before/after/restart hashes and review any errors. No real funds, no public-chain signing or transactions.

Example (on the isolated Linux lab):

```sh
lab="$HOME/crust-linux-lab"
PYTHONPATH=".:research/percolator-oracle/m12:research/percolator-oracle/m13:research/percolator-oracle/m14" "$HOME/crust-cv15-venv/bin/python" research/percolator-oracle/m17/persistent_market.py \
  --validator "$lab/agave-v4.5.2-source/target/release/solana-test-validator" \
  --elf "$lab/m14-percolator-prog.so" \
  --probe "$lab/m14-wrapper/target/debug/examples/m13_market_probe" \
  --output "$lab/m17-persistent-receipts" --rpc-port 19099
```

The owner run demonstrates persistent local fixture state; independent transaction execution on another host is a separate gate. Fresh authenticated source and production qualification remain open.
