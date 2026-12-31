# M29 Durable Keeper Qualification — Operator Runbook & Migration Dry-Run Worksheet

**Status:** `PARTIAL` / `REVIEW_PENDING` (x86_64 offline suite, LiteSVM exact-ELF replay, and local Agave 4.3.2 replay PASS; ARM64/Mac Agave 4.5.2, pinned Docker build/run, independent human review, genuine DCO, and owner migration reconciliation remain `NOT_RUN` / `NO-GO`).

**Live keeper rule:** Do **not** modify, restart, or switch the live Devnet keeper (#1327) while running qualification commands. All commands below are offline or loopback-only with disposable fixture keys and synthetic test SOL.

---

## 1. Pinned Artifacts & Verified Read-Only Devnet Baseline

- **Repo `main` at mission start:** `98ccebb565a604d6ca99f77be626fbe9430a7d79`
- **Stacked fee-journal PRs:** `#1341` (`d4385419a904`) → `#1343` (`01b1708371a4`) → `#1347` (`9bae51374e1b`)
- **Exact M27 wrapper ELF:** `1,361,688` bytes, SHA-256 `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63`
- **Devnet M28 read-only verification (finalized):**
  - Cluster genesis: `EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG`
  - Program ID: `65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC`
  - ProgramData: `BSS3nPj7kaG5n9eMAN3e5F5un53ueKbPhcLSNWmrci3E` (last deployed slot `538884985`, `1,361,688` bytes, authority `EVDV9jkJx3E7U2vfsZkKdYjKv7TFBZGUv7ekZQdjnJCe`)
  - Read-only program dump SHA-256 matches exact M27 ELF: `0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63`
  - Market account: `2TrkqjTDqkVNbaCiBrh1AfAqYq5mKG3VuonJnVofBuAj`
- **Hard invariants preserved:** 30-second price freshness rule; `400,000,000` lamports (0.4 test-SOL) daily cap; `5,000,000` lamports wallet floor; exact-message atomic batch reservations; unknown submissions never refunded on missing RPC response; no automatic write-off or invented expiry.

---

## 2. Deterministic Verification Commands (Linux x86_64 — Executed)

```sh
# From a clean checkout of this branch:
python3 -m venv /tmp/m29-venv
/tmp/m29-venv/bin/python -m pip install solders==0.29.0 cryptography==50.0.0 pycryptodome==3.23.0
export PYTHONPATH="$PWD/research/percolator-oracle/m28/keeper:$PWD/sdk/python:$PWD"

# 1) Manifest checksums (expected: 30/30 OK)
(cd research/percolator-oracle/m28 && sha256sum -c SHA256SUMS)

# 2) Full offline unit + M29 qualification suite (expected: 78/78 OK)
/tmp/m29-venv/bin/python -B -m unittest -v \
  research/percolator-oracle/m28/test_m28.py \
  research/percolator-oracle/m27/test_m27.py \
  test_fees test_keeper test_migration_review test_m29_qualification

# 3) Exact M27 ELF LiteSVM network fault-model replay (40 rounds x 4 seeds)
/tmp/m29-venv/bin/python -B research/percolator-oracle/m28/keeper/keeper_replay.py \
  --elf /absolute/path/to/patched_v3.so --rounds 40 --seeds 4

# 4) Controlled loopback Agave validator replay (synthetic test SOL only)
/tmp/m29-venv/bin/python -B research/percolator-oracle/m28/keeper/agave_replay.py \
  --elf /absolute/path/to/patched_v3.so
```

---

## 3. Owner-Only ARM64 / Mac Lab (Agave 4.5.2) & Pinned Docker Commands (`NOT RUN` on Cloud Box)

Run these on the owner's ARM64 Mac with pinned Agave 4.5.2 and Docker installed. Do **not** mount `/data`, production secrets, or the Docker socket.

```sh
# A) Clean checkout + Python 3.13 offline suite on ARM64
git clone --filter=blob:none --no-checkout https://github.com/Solizardking/Crust m29-arm64-review
cd m29-arm64-review
git fetch origin research/m29-durable-keeper-qualification
git switch --detach origin/research/m29-durable-keeper-qualification
uname -sm; python3 --version; solana-test-validator --version; git rev-parse HEAD

python3 -m venv .venv && . .venv/bin/activate
python -m pip install solders==0.29.0 cryptography==50.0.0 pycryptodome==3.23.0
export PYTHONPATH="$PWD/research/percolator-oracle/m28/keeper:$PWD/sdk/python:$PWD"
(cd research/percolator-oracle/m28 && shasum -a 256 -c SHA256SUMS)
python -B -m unittest -v \
  research/percolator-oracle/m28/test_m28.py \
  research/percolator-oracle/m27/test_m27.py \
  test_fees test_keeper test_migration_review test_m29_qualification

# B) Exact M27 ELF LiteSVM + Agave 4.5.2 loopback replay on ARM64
python -B research/percolator-oracle/m28/keeper/keeper_replay.py \
  --elf /absolute/path/to/patched_v3.so --rounds 40 --seeds 4
python -B research/percolator-oracle/m28/keeper/agave_replay.py \
  --elf /absolute/path/to/patched_v3.so

# C) Pinned Docker build & airgapped read-only container test (expected: 46 keeper/journal/migration/m29 tests)
docker info --format '{{.Architecture}}'
docker build -f research/percolator-oracle/m28/keeper/Dockerfile -t crust-keeper-review:m29 .
docker image inspect crust-keeper-review:m29 --format '{{.Id}} {{.Architecture}}'
docker run --rm --network none --read-only --tmpfs /tmp:rw,mode=1777 \
  --mount type=bind,source="$PWD/research/percolator-oracle/m28/keeper",target=/review/m28/keeper,readonly \
  --workdir /review/m28/keeper --env PYTHONPATH=/review/m28/keeper:/app \
  --entrypoint python crust-keeper-review:m29 -B -m unittest -v \
  test_fees test_keeper test_migration_review test_m29_qualification
```

---

## 4. Migration Dry-Run Worksheet (`NO-GO` — Human Review & Approval Required)

**No live migration command is executed or authorized here.**

| Field | Value / Requirement |
|---|---|
| Target wallet | Existing dedicated Devnet fee-payer `8WmanrF7WhxgmchRc18smXyC5cEYneqe2hnkNN2ZdsiN` (never create a new wallet to reset daily spend) |
| Cluster genesis | `EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG` |
| Current deployed revision | Live keeper `#1327` (`3285ab5f89fb`); verify exact running container/git SHA before maintenance window |
| Earlier observed counter floor (01:14 UTC snapshot) | `8,575,000 + 3,145,000 = 11,720,000` lamports (`0.01172` test SOL) |
| Updated observed counter floor (02:37:45 UTC snapshot) | `8,575,000 + 12,215,000 = 20,790,000` lamports (`0.02079` test SOL) — lower bound only, still rising while live keeper runs |
| Authoritative carry-in source | Exhaustive finalized `getSignaturesForAddress` + `getTransaction` (`meta.fee`, including failed txns) from **two independently operated archival RPC providers**, captured after writer quiescence |
| Unresolved reservations permitted by initializer | `0` (any unresolved prior-day or same-day submission aborts migration; never invent a safe expiry) |
| Rollback considerations | Preserve existing persistent volume untouched before any change; never delete or recreate `fees.sqlite3`; if migration aborts or faults after cutover, halt writes and keep the journal intact for owner archival reconciliation |

Dry-run offline validation command (no RPC, no journal writes, prints `migration_authorized: false`):

```sh
python -B research/percolator-oracle/m28/keeper/migration_review.py \
  --day YYYY-MM-DD \
  --min-floor 20790000 \
  --first /path/capture-a.json \
  --second /path/capture-b.json \
  --legacy /path/legacy.json
```
