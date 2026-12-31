# Keeper reconciliation qualification (draft, not a rollout)

## Evidence from exact #1341

A fresh detached sparse checkout of d4385419a904d481da2d7ee47cc693d7024de488 on Linux x86_64 ran 55/55 offline tests in 22.480 seconds, with 24/24 M28 committed checksums and no tracked worktree changes. Docker and Podman were absent. This is a clean replay, not independent human review, ARM64 execution, a Docker result, or evidence about the deployed keeper.

## Owner replay on ARM64 Mac or Linux lab

Use a new folder, existing supported Python 3.13 (or 3.12), no production volumes or environment secrets. Review the source before running. These commands exercise local fixture keys only.

```sh
git clone --filter=blob:none --no-checkout https://github.com/Solizardking/Crust keeper-independent
cd keeper-independent
git fetch origin refs/pull/1341/head
git switch --detach d4385419a904d481da2d7ee47cc693d7024de488
test "$(git rev-parse HEAD)" = d4385419a904d481da2d7ee47cc693d7024de488
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install solders==0.29.0 cryptography==50.0.0 pycryptodome==3.23.0
python -m pip freeze > /tmp/keeper1341-deps.txt
export PYTHONPATH="$PWD/research/percolator-oracle/m28/keeper:$PWD/sdk/python:$PWD"
uname -sm; python --version; git rev-parse HEAD
python -B -m unittest -v research/percolator-oracle/m28/test_m28.py research/percolator-oracle/m27/test_m27.py test_fees test_keeper
(cd research/percolator-oracle/m28 && if command -v sha256sum >/dev/null; then sha256sum -c SHA256SUMS; else shasum -a 256 -c SHA256SUMS; fi)
git status --porcelain --untracked-files=no
```

If Docker is already installed, use the exact checkout above (the image build may download pinned package wheels). Never use the default command, mount /data, mount the Docker socket, or supply a key or token. The replay process has no network and no writable source mount:

```sh
docker info --format '{{.Architecture}}'
docker build -f research/percolator-oracle/m28/keeper/Dockerfile -t crust-keeper-review:1341 .
docker image inspect crust-keeper-review:1341 --format '{{.Id}} {{.Architecture}}'
docker run --rm --network none --read-only --tmpfs /tmp:rw,mode=1777 \
  --mount type=bind,source="$PWD/research/percolator-oracle/m28/keeper",target=/review/m28/keeper,readonly \
  --workdir /review/m28/keeper --env PYTHONPATH=/review/m28/keeper:/app \
  --entrypoint python crust-keeper-review:1341 -B -m unittest -v test_fees test_keeper
```

Expected 23 keeper/journal tests; report actual output, architecture, image ID and build failure, if any. Docker base and wheel hashes remain untouched. Test count does not include the 32 other M27/M28 tests.

For the reconciled LiteSVM network simulation, use an already rebuilt M27 exact v3 ELF (1,361,688 bytes, SHA-256 0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63); otherwise reproduce the pinned build in m27/README.md. No substituted ELF, no live keeper.

```sh
python -B research/percolator-oracle/m28/keeper/keeper_replay.py --elf /absolute/path/to/patched-v3.so --rounds 40 --seeds 4
```

Record input hash and stdout. It models synthetic finality and fees, not public-network uptime. The historical availability numbers do not apply to the changed implementation.

## Existing wallet, migration NO-GO until owner review

The existing keeper is already operating a public Devnet test fee wallet. Do not copy or display its key. A reported legacy counter of 8,575,000 lamports at 01:10:41 UTC and a post-rollout reset counter of 3,145,000 sum to **at least 11,720,000 lamports** (0.01172 test SOL) observed on 2026-12-31 UTC. These counters are not authoritative fee metadata, and may not cover all interval activity. They are not an approved carry-in.

1. Obtain specific owner approval for a maintenance window, then quiesce every writer to the existing dedicated wallet. Stopped means no process can submit again. This will temporarily let the market close; preserve the 30-second rule. Do not take these actions as part of replay.
2. Record cutoff UTC instant, finalized slot and block height, Devnet genesis, public fee-payer address and artifact/source revisions. Preserve the existing persistent volume and any fee journal; if a journal already exists, reconcile read-only rather than initializing it. Never create a new wallet to reset spend.
3. Have the owner capture the complete finalized fee-paying history for the UTC day, including successful and failed transactions, from two independently operated archival RPC providers. Paginate `getSignaturesForAddress` with `before`, commitment finalized, and retain all pages through an independently demonstrated day boundary (do not accept a truncated or null-time page as complete). Retrieve `getTransaction` at finalized, including supported transaction versions, verify signature, slot, timestamp, execution error, fee payer as first static message account, and actual `meta.fee`. Include fee-paying signatures irrespective of program and count each signature once. Exclude non-fee-payer entries only with documented metadata. A fee-payer-only normalized export cannot independently prove that capture coverage is exhaustive.
4. Reconcile the complete legacy submission/reservation inventory against both captures, including sends that timed out, retries, and failed transactions. For each missing signature, require documented original recent-blockhash validity and finalized block height beyond its last valid height, together with absence from archival finalized history and proof that no durable nonce was used; if an old process cannot provide this evidence, remain NO-GO. Prior-day in-flight reservations must also be conclusively resolved. If any live reservation is unknown, the current carry-only initializer cannot safely represent it across UTC days. Do not write off missing signatures.
5. Normalize the two captures and legacy inventory using the schemas illustrated by `test_migration_review.py` (synthetic data only). Keep raw source receipts, evidence of pagination/cutoff, source identities, and legacy reconciliation alongside the normalized files. Run offline:
```sh
python -B research/percolator-oracle/m28/keeper/migration_review.py --day 2026-12-31 --first /path/capture-a.json --second /path/capture-b.json --legacy /path/legacy.json
```
It prints only a candidate carry-in and SHA-256 identities for private inputs; all authorization and independent-coverage flags remain false. It is deliberately day-specific. It cannot prove operator assertions or independent provider identity; a reviewer must validate raw evidence. Do not publish keys or security-sensitive operational data.
6. Have the owner and a reviewer validate the evidence and same UTC day before any separate rollout authorization. Carry-in must include all actual fees, not merely the observed lower bound, fit the 0.4 test-SOL/day cap, and account for every unresolved reservation (none permitted by this initializer). If the UTC day rolls over, reconstruct the new day's coverage and reevaluate rather than running yesterday's amount or resetting.
7. Only after explicit separate authorization, use the exact reviewed artifact and persistent single-writer volume with the conservative approved carry-in and its explicit UTC day; remove both one-time arguments after initialization. Verify state continuity after restart and monitor budget commitment, pending/settled, price age and failure count; halt on any inconsistency, unexpected fault, missing journal, unknown reservation or cap breach. Never clear a fault or delete/recreate the journal automatically. Do not use mainnet. No command to execute a live migration is provided here.

## Current gates

- Exact #1341 clean x86_64 unit replay: PASS.
- ARM64, pinned Docker build/run, and reconciled exact-byte network model: pending.
- Exhaustive legacy fee metadata, provider capture coverage, unresolved submission finality/expiry, persistent volume continuity and owner approval: pending.
- Independent reviewer, genuine DCO, hosted CI and separate deployment decision: pending.

For the consolidated follow-up, repeat the same clean checkout procedure at its reviewed exact head, including test_migration_review in the host and Docker test lists. Historical #1341 test counts and #1344 model results are not qualification of the consolidation.
