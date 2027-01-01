# Where these bytes come from

A throwaway `solana-test-validator` 4.5.2 (`cc3309b5`) ran on this machine only, on 30 December 2026, for another test. One validator, keys made for that run. It was started without a word about finality evidence, and its ledger was kept.

On 1 January 2027 the ledger was read with the release's own `agave-ledger-tool blockstore shred-meta`, and `capture.py` turned the printed shreds into `blocks.jsonl` and `certificates.jsonl`. `genesis.bin.xz` is the ledger's `genesis.bin`. No node was started for it and nothing was signed.

Left out: slot 0, which has no header that names a parent, and slot 107, where the node was stopped. Block 106 has no certificate, because the next block would have carried it.

The raw ledger is 29 MB as text and is not in the repository. To make these files from a ledger of your own, see `capture.py`.
