# PO-EVID-02 · M14 evidence review

[Assignment #1146](https://github.com/Solizardking/Crust/issues/1146) ·
[PR #1144](https://github.com/Solizardking/Crust/pull/1144) ·
[reviewed tree 28456e01fe3a3532253e2c4de7ed8dba7476768a](https://github.com/Solizardking/Crust/tree/28456e01fe3a3532253e2c4de7ed8dba7476768a/research/percolator-oracle)

**No cross-platform M14 runtime verdict.** The two available archive pins identify
different versions and targets. Only Linux has a recorded M14 genesis result.
A missing observation means unknown, not failure. A reported observation comes
from an existing receipt. Corroboration below covers bytes or agreement between
records, never a new execution.

| Check | Apple Silicon Mac | Linux x86-64 |
| --- | --- | --- |
| Public bytes corroborated | [Agave 4.3.2](https://github.com/anza-xyz/agave/releases/tag/v4.3.2), asset 662965373, arm64 Mach-O | [Agave 4.5.2](https://github.com/anza-xyz/agave/releases/tag/v4.5.2), asset 920149779, x86-64 ELF |
| Runtime identity | macos-15 canary and lifecycle workflows pin 4.3.2. No Mac 4.5.2 runtime identified in scope. | M14 requires 4.5.2 for both CLI and RPC. The compatibility note reports CLI 4.5.2. RPC version missing. |
| Failed | [Canary job 162637434160](https://github.com/Solizardking/Crust/actions/runs/52563737434/job/162637434160) failed before start per GitHub annotation. It targets checked-debit, not M14. | M14 reports validator startup blocked by `io_uring` before RPC. No raw startup log in M14. |
| Genesis and loaded program | M14 receipt missing | Ledger-tool match of Program, ProgramData, wrapper and four accounts reported only |
| RPC and simulated crank | Missing | Missing, including health, loaded image, accounts, CU, resulting profile and non-persistence |

[Manifest](manifest.json) records exact filenames, byte counts, full release commits,
targets and SHA-256s. Both compressed files matched the public release digests
and Crust pins. Both validators and ledger tools were hashed as archive members
and their machine headers checked. Linux validator bytes also match
`native/AGAVE-4.5.2.md`. These are release identities, not proof of what ran.
The separate 232-byte canary and M8 Mac observations cannot stand in for M14.

## Receipt checks

- M12 and M13 report Solders LiteSVM 0.29.0. The wrapper build record names
  Linux x86-64 tools v1.52, Rust 1.101.0, cargo-build-sbf 4.6.0 and
  percolator-prog `121d73ae4320e5539832b96e4b8eb1d0f6c7965d`. M12's
  1,456,680-byte wrapper digest agrees with M13 and M14. The executable is absent
  from the pin, so neither its bytes nor the reported ProgramData match can be
  independently verified. The M12 protocol vector and payload hashes cover a
  separate fixture. Checking those hashes establishes no signature or provider trust.
- Decoded capture hashes match their metadata and M13's ordered inputs.
  Slots 487451898 and 487454792 yield targets 59.615628 and 59.493092 USD.
  M14 seeds index 0, generation 1 with the full **first** profile.
  M13 reports 50,827 CU for its unsigned crank, an unchanged duplicate watermark,
  stale rejection and wrong-owner rejection. These are LiteSVM observations only.
- Re-encoding the fixed public fixture addresses and comparing the four keys
  reconciles three filenames plus the separately added receiver. The 82-byte
  zero-supply mint reproduces its digest. Market and portfolio post-state bytes
  are missing. The fourth hash differs from both captures. The launcher rewrites
  bytes 93–108 of the second capture with startup-relative timestamps. Without
  the saved rebased bytes or exact timestamp, that hash remains unverified.
- `market.json` records a genesis hash and `rpc_verified: false`.
  The pinned launcher writes `fixtures_prepared` or `agave_rpc_verified`,
  not the checked-in `agave_genesis_verified` status. Treat this as a separate
  recorded ledger observation. The raw genesis and ledger-tool transcript are
  absent. Fresh launches would have different genesis identities.

## Offline reproduction

Use Python 3.10+ and Git from the Crust root. Have the exact PR head in the local
object database first (a main-only shallow clone may omit it). The checker disables
Git transports and reads raw blobs, independent of checkout line endings.
For full verification pre-stage these unmodified public archives in one directory:

- [solana-release-aarch64-apple-darwin.tar.bz2](https://github.com/anza-xyz/agave/releases/download/v4.3.2/solana-release-aarch64-apple-darwin.tar.bz2)
- [solana-release-x86_64-unknown-linux-gnu.tar.bz2](https://github.com/anza-xyz/agave/releases/download/v4.5.2/solana-release-x86_64-unknown-linux-gnu.tar.bz2)

```sh
python -B research/po-evid-02/verify.py
python -B research/po-evid-02/verify.py --archives /path/to/archives
python -B -m unittest discover -s research/po-evid-02 -v
```

The first command checks 20 source hashes and receipt comparisons only. The
second additionally requires both archives and checks all six members. Missing
required inputs or mismatches exit nonzero. The qualitative matrix and GitHub
job annotation are manual review findings. No source program is imported,
no executable is run from either archive and no network access is needed.
No market, oracle, validator or security tests, signing, deployment or live activity.
No production-readiness conclusion.

**AI disclosure.** OpenAI Codex assisted with source comparison, the checker,
tests, documentation and submission. Independent human review requested before acceptance.
