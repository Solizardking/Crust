# Percolator × Crust — Append-Only Milestone Ledger

Rules:
- **Append-only:** never overwrite or rewrite historical rows; add new timestamped entries at the bottom.
- **Status values:** `NOT_RUN`, `PARTIAL`, `NO-GO`, `REVIEW_PENDING`, or evidence-backed `GO (scoped: ...)`.
- **Evidence hygiene:** separate author-reported results from independently reproduced results; hosted GitHub Actions billing lock is never a test pass; merged ≠ deployed.

---

## Ledger Entries

| Timestamp (ET) | Milestone | Status | Exact Refs / Pins | Independently Reproduced Evidence | Not Run / Blocking Gates |
|---|---|---|---|---|---|
| 2026-12-30 21:44 ET | Section 0 (Baseline Reality Check) | `GO (scoped: read-only baseline recorded)` | `main`=`98ccebb565a6`; `#1341`=`d4385419a904`; `#1343`=`01b1708371a4`; `#1347`=`9bae51374e1b`; `#1344`=CLOSED; `#1332`/`#1333`=community-owned | Read-only Devnet check confirmed program `65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC` (ProgramData `BSS3nPj7kaG5n9eMAN3e5F5un53ueKbPhcLSNWmrci3E`, slot `538884985`, `1,361,688` B, authority `EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe`) matches exact M27 ELF SHA-256 `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63`. Clean replay of `#1347`: 69/69 offline tests PASS, 27/27 SHA256SUMS OK. | Live keeper service untouched; live web surface HTTP version audit deferred to M33. |
| 2026-12-30 21:52 ET | M29 (Durable Keeper Qualification — P0) | `PARTIAL` / `REVIEW_PENDING` (Migration: `NO-GO`) | Branch `research/m29-durable-keeper-qualification` on `#1347` (`9bae51374e1b`); Python 3.13.5; `solders==0.29.0`; Agave `4.3.2` (x86_64); M27 ELF `0b123066e78e` | 78/78 offline tests PASS (69 original + 9 new M29 corruption/crash/flock/RPC-disagreement/pending-balance/min-floor tests); 30/30 SHA256SUMS OK; LiteSVM exact-ELF `keeper_replay.py` (40 rounds x 4 seeds): good=100.0% (0.202 test SOL/day), 5% late/2% lost=99.71% (0.217 test SOL/day), 20% late/10% lost=79.99% (0.238 test SOL/day); loopback Agave 4.3.2 `agave_replay.py` PASS (exact `meta.fee` 10,000 lamports parity across 1 succeeded + 1 failed M27-ELF tx, restart continuity verified). | `NOT_RUN`: ARM64/Mac Agave 4.5.2 lab, pinned Docker build & `--network none` run (Docker absent on cloud box), hosted CI (billing-locked), genuine owner DCO, independent human reviewer, and live migration (NO-GO until two-provider archival finalized history & owner approval). |
