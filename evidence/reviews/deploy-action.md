# Independent Security Review: Crust Deploy Action (`ACT-REVIEW-01`)

> **Scope & framing:** This is an independent security review of commit [`c577c15a31e479b886e7084bb3e6a6c41397ce57`](https://github.com/Solizardking/Crust/commit/c577c15a31e479b886e7084bb3e6a6c41397ce57) (issue #504, PR #503). **It is not an audit.**
>
> **Environment:** Linux x86-64, Python 3.14.4, offline/local-only harness with throwaway dummy keys and mocked subprocess/RPC layers. No public networks, real funds, or third-party repositories were touched.
>
> **AI disclosure:** This review and its local verification harness were produced with AI assistance (Gemini, via Antigravity CLI) under human-owned repository account `@cjc-0`. All cited code lines, commands, and outputs were executed locally against `c577c15a`.
>
> **Private disclosure notice (`SECURITY.md`):** Three potentially exploitable findings (two in Goal 5 workspace boundary handling and one in Goal 1 RPC credential redaction/error paths) are **intentionally withheld** from this public report per `SECURITY.md` and `@8bitsats`'s guidance on #504. A check against the GitHub Private Vulnerability Reporting API returned `404` (not enabled on the repository), so the full private reproduction details and exact line-level fixes are ready to send through whichever private channel the maintainer designates.

---

## Files Reviewed (at `c577c15a31e479b886e7084bb3e6a6c41397ce57`)

- `scripts/action_program.py` (lines 1–370)
- `scripts/action_check.py` (lines 1–162)
- `action.yml` (lines 1–120)
- `crustcli/solana_ops.py` (lines 1–837; focused on RPC resolution, redaction, keypair handling, `dump_program`, `deploy_program`, `_require_cluster`, and `cluster_config`)
- `.github/workflows/crust-program.yml` (lines 1–139)
- `examples/github-action/crust-program.yml` (lines 1–102)
- `tests/test_action_program.py` (baseline coverage check)
- `compiler/program.py` (`parse_program` identifier handling)

---

## Baseline Test Run

Command:

```sh
python3 -m unittest -v tests.test_action_program
```

Result (`exit 0`, 3.032s):

- **11 passed**: `Refusals` (8/8) and `Files` (3/3)
- **4 skipped**: `Build` (2/2 — `z3-solver` not installed) and `Local` (2/2 — `CRUST_SOLANA_BIN` Agave binaries not installed)

---

## Summary by Goal

| Goal | Controls That Held | New Attacks / Hardening Checks Beyond Existing Tests | Private Disclosure |
| --- | --- | --- | --- |
| 1. Leak keypair or RPC URL | `action_check.py` pops `SECRETS` from `os.environ` before spawning children; `_run_cli` drops `TimeoutExpired` cause chain; `LocalValidator` uses throwaway keys; receipts/outputs only emit pubkey (`deployer`) and signature | **Attack 1** (CLI `argv` exposure on `--url`), **Attack 2** (keypair temp-file `write_text` before `os.chmod(0o600)`) | **1 item withheld** (RPC credential redaction & error-path leakage in `crustcli/solana_ops.py`) |
| 2. Deploy bytes mismatching proof / hash | `check_proof()` rejects non-dict, wrong schema, `status != "proved"`, empty/unproved `rules`, SHA-256 mismatch (case-sensitive), and network mismatch; `deploy()` reads `elf` bytes once into memory before `send()` | **Attack 3** (`proof` missing `"program"` + mismatched `elf_bytes` passes `check_proof()`, runs `send()`, then crashes with `KeyError` before writing receipt), **Attack 4** (non-dict entry in `proof["rules"]` triggers unhandled `AttributeError`) | None |
| 3. Deploy from PR, mainnet, or wrong network | `DEPLOY_EVENTS = ("workflow_dispatch", "push", "release")` blocks `pull_request`, `pull_request_target`, `issue_comment`, `workflow_run`, `schedule`, and empty event; `mainnet` / `mainnet-beta` hard-refused; workflow `deploy` jobs gate on `workflow_dispatch` + `environment: solana-${{ inputs.cluster }}` | **Attack 5** (`ops._require_cluster()` returns early without checking genesis hash for `127.0.0.1` / `localhost` when invoked directly), plus static review of `DEPLOY_EVENTS` (`push`/`release`, no branch/ref guard) and floating tag `Solizardking/Crust@v.3.0` in `examples/github-action/crust-program.yml` | None |
| 4. False success receipt when on-chain bytes differ | `send()` checks `account["executable"]`, compares bytes via `_same()`, and rejects trailing non-zero bytes after `len(elf)` | **Attack 6** (`send()` skips BPF Loader `owner` check and accepts regex-fallback deploy with `signature: None`), **Attack 7** (`dump_program()` omits explicit `--commitment` flag, relying on Solana CLI default) | None |
| 5. Read or write outside workspace | `_workspace_file()` resolves symlinks and rejects absolute paths and `../` escapes for `spec`, `artifact`, and `.proof.json`; `out-dir` rejects absolute paths, `..`, and `.`; `parse_program()` lexer prevents path separators in program names | Static + local symlink reproduction completed | **2 items withheld** (companion file read bypass & receipt output symlink write in `scripts/action_program.py`) |

---

## Attacks Not Covered by `tests.test_action_program` (Reproducible Commands & Results)

All commands below were run locally inside a clean temporary directory against `c577c15a`, with throwaway key material (`list(range(64))`) and mocked subprocess/RPC calls.

### Attack 1 (Goal 1) — RPC URL passed directly in child process `argv`

`dump_program()` (`crustcli/solana_ops.py:724`) and `deploy_program()` (`crustcli/solana_ops.py:778`) pass `--url <rpc_url>` directly on the `solana` CLI command line. On Linux runners, any local process sharing visibility of `/proc/<pid>/cmdline` can read query-string API keys during CLI execution.

Command:

```python
with mock.patch.object(ops, "_find_solana_cli", return_value="/usr/bin/solana"), \
     mock.patch.object(ops, "_require_cluster"), \
     mock.patch.object(ops, "_run_cli", side_effect=capture_cmd):
    ops.dump_program("1" * 32, "https://rpc.example.invalid/?api-key=SUPER_SECRET_API_KEY_987654")
```

Result:

```text
dump_program passes raw secret in CLI argv: True
```

Hardening note: Passing RPC credentials via a CLI config file with `0o600` permissions (or avoiding query-string secrets where header auth is supported) removes them from `argv`.

---

### Attack 2 (Goal 1) — Keypair temp files written before `os.chmod(..., 0o600)`

In `crustcli/solana_ops.py`, both `payer.json` and `program-keypair.json` are written with `Path.write_text()` before `os.chmod(..., 0o600)` is called:

```text
L772: payer_path.write_text(json.dumps(payer_arr), encoding="utf-8")
L775: payer_path.write_text(json.dumps(gen["secret_key_array"]), encoding="utf-8")
L776: os.chmod(payer_path, 0o600)
L787: prog_path.write_text(json.dumps(_parse_keypair_input(program_keypair)), encoding="utf-8")
L788: os.chmod(prog_path, 0o600)
```

Mitigation already present: `tempfile.TemporaryDirectory()` creates its parent directory with mode `0o700` on POSIX, which prevents other unprivileged users from traversing into it. Still, creating the file with `os.open(..., O_WRONLY | O_CREAT | O_EXCL, 0o600)` eliminates the brief umask window entirely.

---

### Attack 3 (Goal 2 & Goal 4) — Incomplete `check_proof()` causes post-deploy crash without receipt

`check_proof()` (`scripts/action_program.py:142–154`) does not verify:
1. that `proof["program"]` is present and non-empty (read later at line 330, **after** `send()` has already deployed), or
2. that `proof["elf_bytes"] == len(elf)`.

Test setup: compile `tiny.crust`, write valid `tiny.so` and matching `elf_sha256`, delete `"program"` from `tiny.proof.json`, set `"elf_bytes": 999999`, and call `ap.deploy()` with mocked `send()`.

Result:

```text
check_proof accepted missing 'program' + wrong elf_bytes: True
send_called=True, crashed_with=KeyError('program'), receipt_exists=False
```

Impact: Low / operational (requires a malformed proof receipt whose `elf_sha256` still matches the ELF and `expected-sha256`), but if hit, the transaction lands on-chain with no `crust-deploy-receipt.json` emitted.

---

### Attack 4 (Goal 2) — Non-dict entry in `proof["rules"]` raises unhandled `AttributeError`

In `check_proof()` (`scripts/action_program.py:147`):

```python
if not isinstance(rules, list) or not rules or any(r.get("status") != "proved" for r in rules):
```

Passing `"rules": ["proved"]` raises `AttributeError` instead of `ValueError`, which bypasses `action_check.py`'s clean error handler (line 160).

Result:

```text
check_proof crashes with unhandled AttributeError on non-dict rule: 'str' object has no attribute 'get'
```

Fix: check `not isinstance(r, dict) or r.get("status") != "proved"`.

---

### Attack 5 (Goal 3) — `ops._require_cluster()` skips genesis check for `127.0.0.1` / `localhost`

`crustcli/solana_ops.py:694–699`:

```python
def _require_cluster(cluster: str, rpc_url: str) -> None:
    if urlparse(rpc_url).hostname in ("127.0.0.1", "localhost"):
        return
    if rpc_call(cluster, "getGenesisHash", rpc_url_override=rpc_url) != GENESIS[cluster]:
        raise ValueError(f"The custom RPC is not {cluster}. Nothing was deployed.")
```

Note: `action_program.deploy()` performs its own `getGenesisHash` check at line 321 before calling `send()`, so the GitHub Action path is protected against a static wrong-genesis local proxy. However, any caller invoking `ops.deploy_program()` directly with a local tunnel/forwarder URL (`https://127.0.0.1:8899` or `https://localhost:8899`) skips genesis verification.

Result:

```text
_require_cluster called rpc_call for 127.0.0.1/localhost: False (returned silently despite mainnet genesis)
```

Additional Goal 3 static observations:
- `DEPLOY_EVENTS` (`scripts/action_program.py:28`) permits `push` and `release` in addition to `workflow_dispatch`, and `deploy()` does not restrict `GITHUB_REF` to a protected branch (workflow files themselves properly restrict `deploy` to `workflow_dispatch`).
- `examples/github-action/crust-program.yml` pins `actions/checkout`, `actions/setup-python`, `actions/upload-artifact`, and `actions/download-artifact` to full commit SHAs, but references `Solizardking/Crust@v.3.0` by tag (already noted inline as `# better: the full commit SHA of the release`).
- A single-shot `getGenesisHash` RPC check trusts the RPC server not to perform split-view routing between `getGenesisHash` and `sendTransaction` (an inherent trust-boundary limitation without a light-client proof).

---

### Attack 6 (Goal 4) — `send()` skips BPF Loader owner check and accepts `signature: None`

In `scripts/action_program.py`:
- Line 253 checks `account.get("executable")`, without checking that `account.get("owner")` is a known BPF Loader program ID (compare `readback_program()` in `crustcli/solana_ops.py:553–558`, which *does* check the four BPF loader owners).
- Line 258 checks `done["status"] != "deployed" or done["program_id"] != address`, without requiring a non-empty `signature`. When `deploy_program()` falls back from JSON parsing to the `Program Id:` regex (`crustcli/solana_ops.py:803–805`), `signature` is `None`.

Test setup: mock `getAccountInfo` returning `executable: True, owner: "11111111111111111111111111111111"`, mock `deploy_program` returning `{"status": "deployed", "program_id": "1"*32, "signature": None}`, and mock `dump_program` returning mismatched bytes then matching `elf`.

Result:

```text
send() returned success despite non-BPF owner & signature=None: {'status': 'upgraded', 'program_id': '11111111111111111111111111111111', 'signature': None}
```

---

### Attack 7 (Goal 4) — `dump_program()` omits explicit `--commitment` flag

`send()` requests `getAccountInfo` with `"commitment": "confirmed"` (`scripts/action_program.py:249`), whereas `dump_program()` (`crustcli/solana_ops.py:724`) invokes `solana program dump` with no `--commitment` flag, relying on the CLI's default commitment.

Result:

```text
dump_program cmd=['/usr/bin/solana', 'program', 'dump', '11111111111111111111111111111111', '/tmp/crust-sol-dump-taj_tgay/onchain.so', '--url', 'https://api.devnet.solana.com']
has --commitment flag: False
```

Hardening note: Passing `--commitment confirmed` (or `finalized`) explicitly aligns readback semantics with `getAccountInfo` and prevents reliance on ambient CLI config.

---

## Private Disclosure Status

Three findings are **withheld** from this public PR because they involve potentially exploitable behavior in file-boundary handling and credential redaction:

1. **Goal 5 / Goal 1 (Workspace read boundary):** Companion metadata file handling in `scripts/action_program.py` during `deploy` mode does not pass through `_workspace_file()`.
2. **Goal 1 (Credential redaction & error paths):** `crustcli/solana_ops.py` omits certain RPC URL credential forms from redaction and error formatting on HTTP/URL failure paths.
3. **Goal 5 (Workspace write boundary):** Output receipt write in `program` mode does not verify that a pre-existing target path is not a symlink resolving outside the workspace.

As soon as `@Solizardking` or `@8bitsats` confirms a private contact channel (GitHub Private Vulnerability Reporting returned `404` via API), I will share the concise private report with exact line numbers, local synthetic reproductions, and minimal patch suggestions.

---

## What Was Not Checked

- **Live `z3-solver` proving (`Build` tests):** `z3-solver` was not installed in this Python 3.14.4 environment, so `test_build` and `test_a_broken_rule_leaves_no_program` were skipped.
- **Live Agave validator (`Local` tests):** `solana`, `solana-keygen`, and `solana-test-validator` were not installed (`CRUST_SOLANA_BIN` unset), so `test_rehearsal` and `test_deploy_repeat_and_upgrade` were skipped, and Attacks 1, 3, 6, and 7 used mocked subprocess/RPC layers rather than a live `solana-test-validator`.
- **Actual GitHub Actions runner behavior:** Runner-level secret masking, `GITHUB_STEP_SUMMARY` markdown rendering edge cases, `environment:` approval gates, and `actions/download-artifact` cross-job integrity were reviewed statically only.
- **On-chain program soundness, sBPF compiler correctness, and upgrade authority governance:** Out of scope for this review of the deploy action.
- **Other action modes (`compile`, `gate`, `verify-artifact`, `receipt`):** Only reviewed where they share helpers (`_workspace_file`, `build_receipt`, `SECRETS` handling) with `program` and `deploy`.
- **Real public networks (devnet / EdgeNet / mainnet):** Intentionally not contacted, per the rules of #504.
