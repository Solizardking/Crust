# CL-05 clean-checkout onboarding evidence

## Scope and provenance

- Bounty: CL-05, Crust Client onboarding and developer experience.
- Pinned source revision: `0da10870f7006baf75f5c2c35e82e911b9ebaa64`.
- Reproduction date: 2026-12-26 SAST.
- Data: local checked-in synthetic piggy-bank fixture only.
- Excluded: live networks, peer messaging, wallets, credentials, signing, voting,
  deployment, exploitation, and real funds.
- License: this documentation contribution is submitted under the repository's
  Apache-2.0 contribution terms and Developer Certificate of Origin.
- AI assistance: an AI coding/writing agent helped inspect the public repository,
  run the commands, preserve evidence, and draft this documentation. Every factual
  result below comes from the recorded local executions; no result was invented.

## Platform and dependency matrix

| Item | Checkout 1 | Checkout 2 | Status |
|---|---|---|---|
| OS | macOS 26.5.2 / Darwin 25.5.0 | same | reproduced |
| Architecture | Apple arm64 | same | reproduced |
| Python | CPython 3.11.15 | same | reproduced |
| `jsonalias` | 0.1.1, hash-pinned lock | same | installed |
| `solders` | 0.29.0, hash-pinned lock | same | installed |
| `typing-extensions` | 4.16.0, hash-pinned lock | same | installed |
| `z3-solver` | 5.5.0.0, hash-pinned lock | same | installed |
| Linux | not run | not run | untested |
| Windows | not run | not run | untested |
| macOS x86_64 | not run | not run | untested |

## Clean checkout 1

The working tree was clean before and after execution. All commands returned exit 0.

### Environment setup

```console
$ git rev-parse HEAD
0da10870f7006baf75f5c2c35e82e911b9ebaa64

$ /opt/homebrew/bin/python3.11 --version
Python 3.11.15

$ uv venv --python /opt/homebrew/bin/python3.11 .venv
Using CPython 3.11.15 interpreter at: /opt/homebrew/opt/python@3.11/bin/python3.11
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate

$ uv pip install --python .venv/bin/python --require-hashes -r native/requirements-install.lock
Resolved 4 packages in 599ms
Downloading solders (21.8MiB)
Downloading z3-solver (44.8MiB)
 Downloaded solders
 Downloaded z3-solver
Prepared 4 packages in 15.05s
Installed 4 packages in 9ms
 + jsonalias==0.1.1
 + solders==0.29.0
 + typing-extensions==4.16.0
 + z3-solver==5.5.0.0
```

Setup timings: virtual environment 0.023 seconds; uncached dependency install
15.707 seconds.

### Replay

```console
$ export PATH="$PWD/.venv/bin:$PATH"
$ ./crust python research/crust-client/client.py replay
{
  "elf_bytes": 840,
  "elf_sha256": "8bd723dd56f475d969f7451ec06b06fdb3d383eddee01b564823468ef936e705",
  "final_account": {
    "cap": 100,
    "saved": 100
  },
  "limitations": [
    "local LiteSVM only",
    "signature verification disabled in SDK test VM",
    "not a ledger replay, consensus implementation, network client or validator",
    "no real funds, wallet, RPC, network connection or mainnet deployment"
  ],
  "proof_status": "proved",
  "reference_agreement": 6,
  "rules_proved": 2,
  "schema": "crust-client/local-replay/v1",
  "scope": "fixed synthetic accounting fixture",
  "source_sha256": "e7d2d2b437a1d190371c30fa5f2c1dfb8e0480ee43f9fb880da5375ab27b4c59",
  "steps": [
    {
      "accepted": true,
      "after": 60,
      "amount": "60",
      "before": 0,
      "data_sha256": "d020ac52c3b88fc9766225278a6860b283c20686bac19d1ac6c488fe2481edeb"
    },
    {
      "accepted": false,
      "after": 60,
      "amount": "50",
      "before": 60,
      "data_sha256": "d020ac52c3b88fc9766225278a6860b283c20686bac19d1ac6c488fe2481edeb"
    },
    {
      "accepted": true,
      "after": 100,
      "amount": "40",
      "before": 60,
      "data_sha256": "49172b128091e07814f0471b9917b5fc8710a43f892ae6d6c19af139c752bf22"
    },
    {
      "accepted": true,
      "after": 100,
      "amount": "0",
      "before": 100,
      "data_sha256": "49172b128091e07814f0471b9917b5fc8710a43f892ae6d6c19af139c752bf22"
    },
    {
      "accepted": false,
      "after": 100,
      "amount": "1",
      "before": 100,
      "data_sha256": "49172b128091e07814f0471b9917b5fc8710a43f892ae6d6c19af139c752bf22"
    },
    {
      "accepted": false,
      "after": 100,
      "amount": "18446744073709551615",
      "before": 100,
      "data_sha256": "49172b128091e07814f0471b9917b5fc8710a43f892ae6d6c19af139c752bf22"
    }
  ]
}
```

Replay timing: 3.367 seconds. SHA-256 of the exact stdout bytes:
`9877a457256d792d1dc13e70507d5f785139e7aabac6d6c72bb3d63fd34008f4`.

### Receipt check and tests

```console
$ ./crust python research/crust-client/client.py check
PASS: the fixed local replay matches the receipt

$ ./crust python research/crust-client/test_client.py
....
----------------------------------------------------------------------
Ran 4 tests in 0.707s

OK

$ ./crust python research/crust-client/test_transcripts.py
....
----------------------------------------------------------------------
Ran 4 tests in 0.315s

OK
```

Timings: receipt check 0.194 seconds; client tests 0.822 seconds; transcript tests
0.402 seconds. The three user-facing tutorial commands (`replay`, `check`, client
tests) took 4.384 seconds together.

## Clean checkout 2

A separate detached worktree was created at the same pinned revision, with a new
`.venv`. The dependency manager reused its package cache; the checkout itself had
no state from checkout 1. The working tree was clean before and after execution.
All commands returned exit 0.

```console
$ git rev-parse HEAD
0da10870f7006baf75f5c2c35e82e911b9ebaa64

$ /opt/homebrew/bin/python3.11 --version
Python 3.11.15

$ uv venv --python /opt/homebrew/bin/python3.11 .venv
Using CPython 3.11.15 interpreter at: /opt/homebrew/opt/python@3.11/bin/python3.11
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate

$ uv pip install --python .venv/bin/python --require-hashes -r native/requirements-install.lock
Resolved 4 packages in 0.70ms
Installed 4 packages in 1ms
 + jsonalias==0.1.1
 + solders==0.29.0
 + typing-extensions==4.16.0
 + z3-solver==5.5.0.0

$ export PATH="$PWD/.venv/bin:$PATH"
$ ./crust python research/crust-client/client.py check
PASS: the fixed local replay matches the receipt

$ ./crust python research/crust-client/test_client.py
....
----------------------------------------------------------------------
Ran 4 tests in 0.717s

OK

$ ./crust python research/crust-client/test_transcripts.py
....
----------------------------------------------------------------------
Ran 4 tests in 0.314s

OK
```

The second `replay` command printed byte-for-byte identical JSON to checkout 1.
Its exact stdout SHA-256 was again
`9877a457256d792d1dc13e70507d5f785139e7aabac6d6c72bb3d63fd34008f4`.
Timings: replay 1.851 seconds; receipt check 0.193 seconds; client tests 0.804
seconds; transcript tests 0.403 seconds. The three tutorial commands took 2.848
seconds together.

## Observed friction and proposed improvements

| Observation | User cost | Proposed improvement |
|---|---|---|
| The original replay section assumed an existing environment and did not show a clean install. | A new contributor must infer Python compatibility, environment creation, and the hash-pinned install command. | Document the clean install; later add `crust client doctor` with exact remediation. |
| The executable examples used `crust`, but a fresh checkout does not install a global command. | A newcomer may receive `command not found` despite having a valid checkout. | Use `./crust` in checkout documentation; later add a supported install/alias path. |
| The first command exposes an internal Python script path. | It leaks implementation structure and is harder to remember. | Add `crust client replay` and `crust client check` aliases. |
| The receipt fields were not explained next to the replay steps. | A successful run is visible, but its exact claim boundary is easy to overstate. | Add a receipt field guide and later a `receipt explain` command. |
| A mismatch reports only `receipt differs from a fresh local replay`. | The failure is safe but does not identify the first divergent field. | Print the first differing JSON path and values while retaining exit 1. |

## Limits

This reproduction establishes that the pinned local client fixture ran twice on one
macOS arm64 machine with the stated dependencies and produced identical replay
stdout. It does not establish portability to untested platforms, validator
correctness, network compatibility, ledger replay, consensus safety, formal
verification of the Python/SDK runtime, or production readiness.
