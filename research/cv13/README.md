# CV-13 M0: local Agave empty-block envelope ingestion

The owner exported one finalized **empty** block from their own loopback Agave
4.5.2 test validator on December 28. Slot 32, parent 31. The exact 236-byte
JSON (including newline) reproduced the owner-reported SHA-256. It is a console
capture, not an authenticated remote source. The `getBlock` result does not
carry its requested slot, which the owner recorded separately.

The offline parser supports only empty successful RPC envelopes, projects the
observed fields and persists them in a new local SQLite observation database.
A clean reopen matches and an ordinary duplicate observation is idempotent.
No network access, signatures, transaction execution or nonempty block parsing.
There is no claim of Solana bank hashes, fork choice, consensus, real account
reconstruction or a validator. The next step is contiguous independently
exported empty blocks and a separately reviewed ordinary nonempty local fixture.

    python3.12 -B -m unittest research.cv13.test_ingest -q
    python3.12 -B -m research.cv13.ingest

Use `--block PATH --slot N` for another owned local empty capture. Compare the
pinned fixture's stdout to `receipt.json`. The original file remains unchanged.
