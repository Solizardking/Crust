# STK-04 Pinned Z3 / Interpreter Replay Report

**Contributor:** afolabiii-apt
**Bounty:** STK-04 (#550)
**Purpose:** the exact pinned Z3 and interpreter replay, recorded verbatim so a
reviewer without Z3 installed can audit the same run. Everything below was
executed offline on a local checkout; no network, no deployment, no signing.

**Scope note (unchanged):** this is *interpreter evidence* — Z3 proofs over the
sBPF model in `verify/sbpf.py`, and fixture execution on that same pinned
interpreter. It is **not** measured validator CU.

## 1. Pinned environment

| Component | Pin |
|-----------|-----|
| Repository | `Solizardking/Crust`, contributor fork `afolabiii-apt/Crust` |
| Branch / head | `stk-04-measurement` @ `3f11548cc13b18b415540cb1d8fc31df17b3d5ab` |
| Python | 3.15.3 (CPython) |
| Z3 | `z3-solver==5.5.0` → `z3.get_version_string()` = `5.5.0` |
| sBPF interpreter | `verify/sbpf.py` (in-repo, pinned) |
| ABI serializer | `verify/abi.py` (`ACCOUNT_HEADER=88`) |
| OS / arch | Linux 7.3.10-300.fc45.x86_64, x86_64, glibc 2.44 |

### Artifact SHA-256 (verified by every script at startup)

| Artifact | Bytes | SHA-256 |
|----------|------:|---------|
| `stake_model.elf` | 1,704 | `a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952` |
| `stake_model.crust` | 1,162 | `69c52bc3137a20bc1f7f1ae5ac92217f13857307c5e27ec6919c1ef4c7e322e4` |
| `stake_model.py` | 6,694 | `6f7456305c0f0c52ec79129e4f88425de8f5e6c60223ef231b5a6006bbf5e9f3` |
| `stake_model.proof.json` | — | `53aa44bc15e7f1b4f8ddc337c5f32826e466f12ffe3473e0fe87b6ac6e400ac0` |

## 2. Exact commands (reproducible, in order)

```bash
# 0. environment
python3 -m venv .venv
.venv/bin/pip install z3-solver==5.5.0
.venv/bin/python -c "import z3, sys; print('z3', z3.get_version_string()); print('python', sys.version.split()[0])"

# 1. Z3 proof replay — re-prove all rules from source and compare with the
#    committed receipt (fails nonzero on any difference)
.venv/bin/python crust program research/crust-stake/stake_model.crust \
    --receipt research/crust-stake/stake_model.proof.json

# 1b. Z3 proof from scratch (writes nothing unless --out-dir/--receipt given)
.venv/bin/python crust program research/crust-stake/stake_model.crust

# 2. interpreter replay — pinned sBPF VM, 19 fixtures, Python vs ELF
cd research/crust-stake/stk04-evidence
../../../.venv/bin/python3 elf_harness.py

# 3. measurement checker (stdlib only) — nonzero exit on missing artifact,
#    pinned-hash drift, or any failed fixture check
python3 measure_stk04.py
echo $?    # 0 only if every check passed
```

## 3. Z3 replay — verbatim output

### 3a. Receipt replay (`--receipt`, command 1)

```
MATCHES: proved again, 10 rules, the same 1704 bytes
  program a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952
```

Exit status: **0**. `check_receipt` re-runs every proof from the source and
compares it with `stake_model.proof.json`; `wrong` was empty.

### 3b. Full proof from source (command 1b)

```
proved      the compiled bytes do what the source says
proved      open: ensure record.delegated == 0
proved      open: always delegated <= total (record: StakeRecord)
proved      delegate_units: ensure record.delegated == old(record.delegated) + units
proved      delegate_units: ensure record.total == old(record.total)
proved      delegate_units: always owner == old(owner) (record: StakeRecord)
proved      delegate_units: always delegated <= total (record: StakeRecord)
proved      release_units: ensure record.delegated == old(record.delegated) - units
proved      release_units: ensure record.total == old(record.total)
proved      release_units: always owner == old(owner) (record: StakeRecord)
proved      release_units: always delegated <= total (record: StakeRecord)
stake_model: PROVED. 10 of 10 rules, 1704 bytes, 6.8 s
```

Exit status: **0**. 10/10 rules proved (byte correspondence + 9 author rules),
1,704 bytes, 6.8 s wall-clock. The committed receipt additionally records
`paths: 80`, `queries: 1316`, toolchain `crust 0.1.0`, `z3 5.5.0`.

## 4. Interpreter replay — verbatim output (command 2)

```
STK-04: Crust ELF Execution Harness (verify/sbpf.py)
======================================================================

Pinned artifact verification:
  pinned hash OK: stake_model.elf a345411dfc02d1cc...
  pinned hash OK: stake_model.crust 69c52bc3137a20bc...
  pinned hash OK: stake_model.py 6f7456305c0f0c52...

ELF: stake_model.elf  size=1704 bytes  sha256=a345411dfc02d1cc5db6bcab27114fe87e3085a061e05314cd90a3c7a5ffe952
Shared fixtures from stake_model.py: 19

Correctness: Python reference vs compiled ELF
----------------------------------------------------------------------
  [OK ] open_total_0: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] open_total_1: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] open_total_100: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] open_total_1000: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] open_total_18446744073709551615: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] delegate_from_0: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] release_from_0_exceeds: py=reject(err=6005), elf=reject(err=6005)  [both_reject(6005)+state_unchanged]
  [OK ] delegate_from_1: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] release_from_1: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] delegate_from_50: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] release_from_50: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] delegate_from_99: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] release_from_99: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] delegate_from_100_exceeds: py=reject(err=6002), elf=reject(err=6002)  [both_reject(6002)+state_unchanged]
  [OK ] release_from_100: py=ok(err=0), elf=ok(err=0)  [state_match]
  [OK ] delegate_owner_mismatch: py=reject(err=6000), elf=reject(err=6000)  [both_reject(6000)+state_unchanged]
  [OK ] release_owner_mismatch: py=reject(err=6003), elf=reject(err=6003)  [both_reject(6003)+state_unchanged]
  [OK ] delegate_units_zero: py=reject(err=6001), elf=reject(err=6001)  [both_reject(6001)+state_unchanged]
  [OK ] release_units_zero: py=reject(err=6004), elf=reject(err=6004)  [both_reject(6004)+state_unchanged]

Timing: 3 warmup + 5 iterations per fixture
----------------------------------------------------------------------
  Python: median=0.015 ms  mean=0.016 ms  stdev=0.005 ms  n=95
  ELF:    median=4.166 ms  mean=4.344 ms  stdev=0.567 ms  n=95
  Ratio (ELF / Python): 270.9x

SUMMARY
======================================================================
Fixtures: 19
Matched:  19/19 (100.0%)
Failed:   0/19

Results saved to: elf_results.json
Results SHA-256: 07805c76a29da05a44d7fd7bb27d3ba907336a3b84f6362c7063a7fd79a7fb95
```

Exit status: **0**.

**What each rejection row proves.** A `require` in `stake_model.crust` fires
before any write, so a rejected call must leave the account data byte-for-byte
unchanged. The harness therefore compares **three** things on every fixture,
including the six rejections:

1. accept/reject bit,
2. the require error code (6000–6005) on both sides,
3. the post-state — on a rejection this is the *unchanged input record* on
   both sides (`both_reject(600X)+state_unchanged`).

Coverage: 6/6 require paths (6000, 6001, 6002, 6003, 6004, 6005).

**The rejection comparison was fault-injected to prove it is not vacuous.**
`compare()` was called directly with crafted pairs; each mutation must fail:

| Crafted pair | Result |
|--------------|--------|
| rejection, ELF mutated `delegated` (100 → 99) | **FAIL** `STATE MISMATCH` |
| rejection, ELF changed `owner` | **FAIL** `STATE MISMATCH` |
| rejection, ELF post-state empty (faulted VM) | **FAIL** `STATE MISMATCH` |
| rejection, ELF raised an exception | **FAIL** `ELF execution error` |
| rejection, wrong error code (6001 vs 6002) | **FAIL** `ELF ERROR MISMATCH` |
| acceptance, post-state mismatch | **FAIL** `STATE MISMATCH` |
| rejection, both sides unchanged | **PASS** `both_reject(6002)+state_unchanged` |

So a rejection can only pass when the error code matches *and* the post-state
is byte-identical to the input record on both sides.

Timing is wall-clock on this machine, n=95 per side, stdev reported. The ELF
figure is **sBPF interpreter** time from `verify/sbpf.py`, not native sBPF and
not validator CU.

## 5. Measurement checker replay (command 3)

```
Size Measurements:
  stake_model.elf: 1704 bytes (sha256: a345411dfc02d1cc...)
  stake_model.crust: 1162 bytes (sha256: 69c52bc3137a20bc...)
  stake_model.py: 6694 bytes (sha256: 6f7456305c0f0c52...)

  Pinned hash verification:
    OK   stake_model.elf: a345411dfc02d1cc...
    OK   stake_model.crust: 69c52bc3137a20bc...
    OK   stake_model.py: 6f7456305c0f0c52...

  Generated 19 fixtures
  Python execution: 19 passed, 0 failed

  Python: 0.234 ms median   (small workload, 100 ops/iter)
  Python: 2.370 ms median   (large workload, 1000 ops/iter)
  ELF load time: 0.041 ms median   (file I/O only, NOT execution)

Results saved to: measurement_results.json
Results SHA-256: 021fc7d4eb8ec3edceb8db6ef7fc9defd32cc76b97eef24bf7c1582501f641a5
MEASUREMENT SUITE COMPLETE
```

Exit status: **0**.

### Exit-code contract (verified by fault injection, both harnesses)

A checker that cannot run its checks must not report success. Every path
below was exercised by injecting the fault, observing the output, and
restoring the artifact — none of these are asserted-only claims.

**`measure_stk04.py`** — exits `1` on any missing/failed check:

| Injected fault | Observed output | Exit |
|----------------|-----------------|-----:|
| `stake_model.elf` renamed away | `MISSING: stake_model.elf` → `FATAL: required artifact(s) missing` | 1 |
| `stake_model.py` modified (pinned hash left stale) | `FAIL stake_model.py: 26bc1b90…` → `FATAL: pinned hash mismatch — artifacts have drifted.` | 1 |
| error code mutated (6001 → 9999) | `FAIL: delegate_units_zero` → `FATAL: 1 fixture check(s) failed` | 1 |
| none (clean run) | `MEASUREMENT SUITE COMPLETE` | 0 |

**`elf_harness.py`** — same contract, `2` for an artifact problem, `1` for a
failed fixture:

| Injected fault | Observed output | Exit |
|----------------|-----------------|-----:|
| `stake_model.elf` renamed away | `FATAL: required artifact missing: stake_model.elf` (other two hashes still verified) | 2 |
| one byte appended to `stake_model.elf` | `FATAL: stake_model.elf hash mismatch / expected a345411d… / actual 3c71282e…` | 2 |
| none (clean run) | `Matched: 19/19 (100.0%)` | 0 |

Previously the ELF harness raised an uncaught `FileNotFoundError` traceback
on a missing artifact; it now reports the same clean `FATAL` line as the
measurement checker and still exits nonzero. A Python exception during ELF
execution is never counted as a match (`compare()` returns
`ELF execution error: …`), and a rejection with an empty/un-decodable
post-state fails as `STATE MISMATCH` rather than passing on the error code
alone.

## 6. Receipt hashes from these runs

| Receipt | SHA-256 |
|---------|---------|
| `elf_results.json` | `07805c76a29da05a44d7fd7bb27d3ba907336a3b84f6362c7063a7fd79a7fb95` |
| `measurement_results.json` | `021fc7d4eb8ec3edceb8db6ef7fc9defd32cc76b97eef24bf7c1582501f641a5` |
| `stake_model.proof.json` | `53aa44bc15e7f1b4f8ddc337c5f32826e466f12ffe3473e0fe87b6ac6e400ac0` |

Timing values are wall-clock and will vary per machine; fixture outcomes,
sizes, error codes, post-states and hashes are deterministic.

## 7. Limitations

1. Z3 proofs are over the sBPF model in `verify/sbpf.py`, not the Solana
   runtime; the interpreter replay executes the same ELF bytes on that model.
2. **No measured validator CU** — CU requires on-chain execution; not performed.
3. Interpreter timing ≠ native sBPF speed; Python timing is CPython overhead.
4. Synthetic bookkeeping only — no real stake, epochs, rewards, or lamports.
5. Offline research only — no deployment, signing, or real funds.

## 8. AI assistance

AI assistance used for drafting, running the pinned commands, and assembling
this report; all commands, outputs and hashes above are reproduced verbatim
from local runs.
