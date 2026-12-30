# Crust client on Apple Silicon

At 06ecbc76 the native client can replay synthetic data offline. CV-05
checks journal persistence across process restarts. It has no public
cluster participation path. Keep its receipts separate from the Agave run.

## Local reference test

Use a clean checkout, native arm64 shell, Python 3.12 and macOS command line
tools. Run `bash scripts/mac_agave_canary.sh` from the root. The script
downloads the CI-pinned Agave 4.3.2 test validator and Python dependencies.
It checks the archive digest before extraction and installs into a temporary
environment. The harness uses only loopback unsigned simulations. No wallet
or Solana CLI configuration is needed. Keep the printed temporary directory
for logs, revision and ELF digest. Require a byte match and all 141 cases.
A startup failure leaves the reference test incomplete.

## Public devnet decision

Hold deployment. A passing reference run exercises one Crust ELF under
Agave. The independent client still needs a local single-node lifecycle,
real ledger replay, peer discovery, block and transaction processing,
state comparison against a pinned reference, recovery and monitoring.
Record unsupported interfaces and separate host timings from cluster TPS.
Require an independent compatibility review, current cluster version check,
resource budget, rollback plan and explicit authorization before joining
devnet. Keep voting and signing disabled during planning.

Read-only cluster check from a Mac with Solana CLI installed

```sh
solana --url https://api.devnet.solana.com genesis-hash
solana --url https://api.devnet.solana.com cluster-version
```

These queries identify the remote cluster only. See [Solana clusters](https://solana.com/docs/references/clusters)
and [Agave operator requirements](https://docs.anza.xyz/operations/requirements).

## Optional local comparisons

For an installed 4.4.2 validator run `bash scripts/mac_agave_canary.sh 4.4.2`.
This records a separate result and cannot satisfy the 4.5.2 check.

The [4.5.2 release](https://github.com/anza-xyz/agave/releases/tag/v4.5.2) lists
Linux binaries only. On Apple Silicon, use a trusted local build of the exact
version. Run `bash scripts/mac_agave_canary.sh 4.5.2` with solana-test-validator
on PATH or set AGAVE_VALIDATOR to its absolute path. The script records the
binary digest for comparison. This does not authenticate the local build.
The harness checks both CLI and loopback RPC versions. A remote cluster
version does not establish which executable is installed on the Mac.
Compare replay.txt, elf.sha256 and validator.sha256 from separate runs.
