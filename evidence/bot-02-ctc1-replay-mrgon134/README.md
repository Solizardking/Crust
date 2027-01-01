# BOT-02 offline CTC1 replay evidence bundle

Independent offline reproduction of the CTC1 Rust developer preview for
[Solizardking/Crust issue #665](https://github.com/Solizardking/Crust/issues/665).
This folder contains the actual `receipt.json`, the 880-byte ELF, redacted logs,
source and toolchain pins, and a SHA-256 manifest.

- **Issue:** https://github.com/Solizardking/Crust/issues/665
- **Activation:** https://github.com/Solizardking/Crust/issues/665#issuecomment-8099864809
- **Delivery review request:** https://github.com/Solizardking/Crust/issues/665#issuecomment-8111647695
- **Contributor:** `Mrgon134` (GitHub ID `268247612`)
- **Fork:** `Mrgon134/Crust`
- **Scope:** strictly offline / synthetic. No wallet, RPC, public cluster,
  signing, deployment, credentials, or real funds.

A passing LiteSVM receipt is runtime evidence for the fixtures that ran. It is
not a Lean kernel check, a security audit, or a deployment.

## 1. Pinned revision and clean status

Recorded **before** any preview command:

```text
git rev-parse HEAD
fb7b280972e45027cd8baeeda3a9b907497d1bf0

git status --short
(empty)
```

The tree was clean at pin time. `receipt.json` records
`source_revision.git_sha = fb7b280972e45027cd8baeeda3a9b907497d1bf0`,
`dirty: false`, and `status: clean`.

No existing Crust source or docs files were modified. This bundle only adds
files under `evidence/bot-02-ctc1-replay-mrgon134/`.

### Source file SHA-256 pins (at the pinned revision)

| File | SHA-256 |
| --- | --- |
| `stdlib/token.crust` | `46721bdd932db6a4650bfb8b6818a59cb1f18da4a832abda62fcf2b9e4d830aa` |
| `sdk/ctc1-rs/Cargo.lock` | `eb95fb54b50b193f801221216fa06dfeb011d35d0f3d37f8e8279e2d50b74df2` |
| `sdk/ctc1-rs/rust-toolchain.toml` | `3003a09987459e5921dcddde94f8ea929b2d5e66efbbc30160e9d78de7ff010a` |
| `native/ctc1_developer_preview.py` | `4781a643ec876527550aaa20cdd4eb1e37977e03724a62617189eba618fed15e` |

`sdk/ctc1-rs/rust-toolchain.toml` pins channel `1.97.1`. The repository
`lean-toolchain` pin is `leanprover/lean4:v4.36.0`.

## 2. Toolchain pins

Preflight was recorded with `RUSTUP_AUTO_INSTALL=0` in
[`logs/preflight-doctor.log`](logs/preflight-doctor.log).

| Tool | Preflight result |
| --- | --- |
| OS | Ubuntu 24.04.5 LTS, Linux 6.12.120+ x86_64 |
| `git` | `2.43.0` |
| `python3` | `3.12.3` |
| `rustc` | `1.83.0 (90b35a623 2024-11-26)` (below 1.89.0; pinned `1.97.1` not installed) |
| `cargo` | `1.83.0 (5ffbef321 2024-10-29)` |
| `rustup` | `1.29.3 (edbc831ce 2026-11-02)` |
| `elan` | not installed |
| `lean` | not installed |
| `lake` | not installed |
| `solana-test-validator` | not installed |
| `z3` | not installed |

After the failed first attempt, the pinned toolchain was installed with
`rustup toolchain install 1.97.1 --profile minimal`, as documented in
`docs/ctc1-rust-quickstart.md`. The passing run used:

| Tool | Passing-run version |
| --- | --- |
| `rustc` | `1.97.1 (8bab26f4f 2026-07-14)` via `rustup run 1.97.1` / preview `RUSTUP_TOOLCHAIN=1.97.1` |
| `cargo` | `1.97.1 (c980f4866 2026-06-30)` |
| `rustup` | `1.29.4 (373310ae7 2026-12-15)` after rustup self-update during the toolchain install |
| Lean 4.36.0 | not installed; exact-ELF certificate **not run** |
| Agave / `solana-test-validator` | not installed; localnet replay **not run** |

Installing Rust `1.97.1` and fetching locked Cargo crates used network access to
the Rust distribution and crates.io. No Solana RPC or public cluster was
contacted.

## 3. Commands run

All preview commands used `RUSTUP_AUTO_INSTALL=0`. Optional `--agave` and
`--lean` flags were omitted because those tools were not installed.

### Attempt 1 (failed; preserved)

```sh
RUSTUP_AUTO_INSTALL=0 python3 -m crustcli ctc1-preview --out-dir /tmp/ctc1-out
```

- Exit code `1`.
- The 880-byte ELF built and matched SHA-256
  `3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793`.
- `ctc1-client` tests failed because toolchain `1.97.1-x86_64-unknown-linux-gnu`
  was not installed (`RUSTUP_AUTO_INSTALL=0`).
- No `receipt.json` and no LiteSVM log were written.
- Failed-attempt log: [`logs/ctc1-preview-attempt1-failed.log`](logs/ctc1-preview-attempt1-failed.log).

### Passing run (fresh `/tmp/ctc1-out`)

```sh
rustup toolchain install 1.97.1 --profile minimal
rm -rf /tmp/ctc1-out
RUSTUP_AUTO_INSTALL=0 python3 -m crustcli ctc1-preview --out-dir /tmp/ctc1-out
```

- Exit code `0`.
- `receipt.json` schema `crust/ctc1-developer-preview/v1`, `dirty: false`.
- Typed client unit tests: **5/5 passed**.
- LiteSVM: **14/14 passed** (2 success, 12 expected rejections, 0 failed).

Optional stages **not run**:

```sh
# not run: solana-test-validator was not installed
# python3 -m crustcli ctc1-preview --out-dir /tmp/ctc1-out-agave --agave

# not run: Lean 4.36.0 was not installed
# bash native/check_ctc1_certificate.sh stdlib/token.crust /tmp/ctc1-out/ctc1-transfer.so /tmp/ctc1-lean
```

## 4. Passing-run artifacts

`receipt.json` and `ctc1-transfer.so` in this folder are the exact bytes written
by the passing `ctc1-preview` run. Client and LiteSVM logs were copied from
`/tmp/ctc1-out/` with no path edits.

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `ctc1-transfer.so` | 880 | `3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793` |
| `receipt.json` | 8769 | `2a8b1fd904e13e08526a9e024d54ea1912b8236f1604ab91b4fcab18bc2b6475` |
| `logs/ctc1-client-tests.log` | 1608 | `ab5d1111d5549128776ceef882e7fb1ac3faa3515030d43cae87f4d34e4da73a` |
| `logs/litesvm-fixtures.log` | 6515 | `0a2caa3ef0a577188be3f841804cf6b9bba74359ccced3b820b7f1e7228fcba3` |
| `logs/preflight-doctor.log` | 1991 | `ac615b779cd17d77302f6a3af64193afd206b9430b88c8886548d4d17f840410` |
| `logs/ctc1-preview-attempt1-failed.log` | 1123 | `cd2931b7f6c3b9ca2cd047ad7cd13c386995a7c550f24573ed05be7f996fcd05` |

`receipt.json` records:

- `binary.size_bytes`: `880`
- `binary.sha256`: `3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793`
- `runtime_tests.runner`: `litesvm`
- `runtime_tests.passed`: `true`
- `agave.ran`: `false`
- `lean_proof.binary_matches_certificate_hash`: `true`
- `lean_proof.lean_installed`: `false`
- `lean_proof.kernel_checked`: `false`
- `lean_proof.status`: `unverified`
- `deployed`: `false`

The matching certificate hash only means the ELF SHA-256 equals the pinned
certificate image. It is not a Lean kernel check.

### Path redaction notes

- `logs/preflight-doctor.log`: VM hostname replaced with `<redacted-host>`.
- `logs/ctc1-preview-attempt1-failed.log`: `ls` owner/group username replaced
  with `<redacted-user>`.
- `logs/ctc1-client-tests.log` and `logs/litesvm-fixtures.log`: no private home
  directory or username paths were present; files are byte-identical to
  `/tmp/ctc1-out/`.
- `receipt.json`: exact preview bytes; `binary.path` is `/tmp/ctc1-out/ctc1-transfer.so`.
- No credentials, wallet files, keypairs, or signing material are included.

Verify the bundle from this directory:

```sh
sha256sum -c SHA256SUMS
```

## 5. Typed client unit tests (5/5)

From `logs/ctc1-client-tests.log`:

| Test | Result |
| --- | --- |
| `tests::account_metas_match_abi_order` | ok |
| `tests::cell_roundtrip_and_balances` | ok |
| `tests::maps_custom_one_to_rejected` | ok |
| `tests::rejects_zero_amount_and_epoch` | ok |
| `tests::transfer_bytes_match_abi` | ok |

`test result: ok. 5 passed; 0 failed`.

## 6. LiteSVM replay (14 cases)

From `receipt.json` / `logs/litesvm-fixtures.log`. Every case `passed: true`.
Every rejection decoded as `Rejected` and left balances unchanged.

| # | Case | Kind | Result | Detail |
| ---: | --- | --- | --- | --- |
| 1 | `transfer_ok` | success | passed | source 100→70, dest 50→80, nonce 0→1 |
| 2 | `transfer_ok_second_nonce` | success | passed | source 70→60, dest 80→90, nonce 1→2 |
| 3 | `stale_nonce` | rejection | expected reject | `stale_nonce`; balances unchanged |
| 4 | `replayed_nonce` | rejection | expected reject | `stale_nonce`; balances unchanged |
| 5 | `insufficient_balance` | rejection | expected reject | `insufficient_balance`; balances unchanged |
| 6 | `unauthorized_authority` | rejection | expected reject | `unauthorized`; balances unchanged |
| 7 | `missing_signer` | rejection | expected reject | `missing_signer`; balances unchanged |
| 8 | `account_alias` | rejection | expected reject | `account_alias`; balances unchanged |
| 9 | `wrong_mint` | rejection | expected reject | `mint_mismatch`; balances unchanged |
| 10 | `wrong_owner` | rejection | expected reject | `wrong_owner`; balances unchanged |
| 11 | `readonly_destination` | rejection | expected reject | `not_writable`; balances unchanged |
| 12 | `malformed_instruction` | rejection | expected reject | `malformed_instruction`; balances unchanged |
| 13 | `zero_amount` | rejection | expected reject | `zero_amount`; balances unchanged |
| 14 | `epoch_mismatch` | rejection | expected reject | `epoch_mismatch`; balances unchanged |

Summary: **2 success, 12 expected rejections, 0 failed**.

## 7. Four-stage separation

These stages are independent. A later stage is not implied by an earlier pass.

| Stage | Status | What this bundle shows |
| --- | --- | --- |
| **Build** | passed | `stdlib/token.crust` compiled to the 880-byte `ctc1-transfer.so` with SHA-256 `3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793`. |
| **Runtime replay (LiteSVM / Agave)** | LiteSVM passed; Agave **not run** | LiteSVM executed all 14 fixtures. Agave localnet was not run because `solana-test-validator` was not installed (`agave.ran: false`). |
| **Scoped proof (Z3 / Lean 4.36.0 exact-ELF)** | **not run** | Z3 was not installed and is outside this preview command. Lean 4.36.0 was not installed, so `native/check_ctc1_certificate.sh` was not run (`lean_proof.status: unverified`, `kernel_checked: false`). |
| **Deployment** | **not run** | Out of scope. `receipt.json` records `deployed: false`. No public cluster, wallet, or funds were used. |

## 8. Limitations

- The LiteSVM receipt is runtime evidence for the 14 fixtures that ran. It is
  not a Lean bytecode proof, a security audit, or a deployment.
- A matching ELF SHA-256 (`binary_matches_certificate_hash: true`) is a hash
  comparison against the pinned certificate image. It is not a Lean kernel
  check.
- Agave localnet replay, Z3 compiled-byte checks, and the Lean 4.36.0 exact-ELF
  certificate were not run in this environment.
- LiteSVM fixtures use synthetic local accounts. They do not establish public
  cluster behavior, fees, SPL compatibility, mint, or burn.
- Crust is unaudited and must not be trusted with real funds.
- Attempt 1 failed on the missing pinned Rust toolchain; that failure is
  preserved rather than omitted.

## 9. DCO

```
Signed-off-by: Mrgon134 <268247612+Mrgon134@users.noreply.github.com>
```

## 10. Crust Bot run disclosure

- **Assistant:** Crust Bot (https://x.ai/bot/ndRfSS3Jj4l3F8qHm-5KO)
- **Session date:** 27 December 2026, Asia/Jakarta (UTC+7)
- **Contributor:** `Mrgon134` (GitHub ID `268247612`)
- **Human review:** Mr gon reviewed the BOT-02 reproduction summary and
  explicitly authorized submitting this evidence-bundle PR on 27 December 2026
  (Asia/Jakarta, UTC+7).
