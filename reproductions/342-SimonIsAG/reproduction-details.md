# Independent reproduction: Crust PR #342 (draft)

Pinned head: `17afe7d155339ca95a1f9168bf4b64516e4b22b5`. This draft is read-only inspection plus pure-Python checks. **No Lean, lake, node or bitcoind run was made, so no theorem is confirmed here.**

## Evidence inventory

Scope: files changed between `16d2de2308e62a5ba80e41470aeba426d6c3a7f1` and the pinned head, taken to be the PR's four commits (the PR base was not checked on GitHub). The head commit on its own changes only `bitcoin/README.md`. Lines are newline counts.

| file | lines | sha256 |
|---|---|---|
| `bitcoin/BitcoinPolicy.lean` | 541 | `63bfaa5453f6db090ecb6668fb63b9877b48f314794d3c579d1b19ecbea93224` |
| `bitcoin/README.md` | 86 | `0cca28efb2a67d29a6992c3a8b3ec50f0d49174740ba0f1d8c901c791774cb76` |
| `bitcoin/__init__.py` | 1 | `40f1c255d43d95112376d19bf36bffd2914fb21cdf75321ea5ca68117ce06386` |
| `bitcoin/core-comparison.json` | 79 | `77497ae0e30da8a74fad369121771f727382e8c3efffdbe20222996d4e2147d8` |
| `bitcoin/core_check.py` | 413 | `4e25d12bfdb10cfa81d074392aebd46370778a8e9706e5e7b5e9e331f3757242` |
| `bitcoin/policy.py` | 265 | `4b6c1c62af8eabe6c3a04d8f3ddf47eafbfab613b06ff7f3075b024fa7312893` |
| `bitcoin/prove.py` | 82 | `c5824003296b5d4f6ef116414f49c69f33ff168ff211b8cfdbfd6a4a05061ea5` |
| `svm-notes/research/clarity-capped-counter/.gitignore` | 1 | `fde850d24186b6e99c8c0debd641fb3ab85198b109eb66f71a1fea02bd6ea1b3` |
| `svm-notes/research/clarity-capped-counter/CappedCounter.lean` | 140 | `a3966e7a7fa2686e181f6defd927885f63fdd17fcb7a7e93fdfcf65a7dfb8ab6` |
| `svm-notes/research/clarity-capped-counter/README.md` | 66 | `fb10f42eb568a585001e5d61bfd7bb987362cfe7271a016dee76d008bd9e2a6e` |
| `svm-notes/research/clarity-capped-counter/capped-counter.clar` | 9 | `ec77806f331b43252f869d35af518f9f070ebb6baed73c53af53293427162c0a` |
| `svm-notes/research/clarity-capped-counter/clarity-counter.mjs` | 16 | `7e06b132d219c62250fcfa543c816b335da6be72601393c504e4815f9316e66f` |
| `svm-notes/research/clarity-capped-counter/compare_crust.py` | 29 | `7bb1f3707d5b8153152d5abc03f7f91abfffa35ebb129d5c824fe1ddeb1079b5` |
| `svm-notes/research/clarity-capped-counter/compare_traces.py` | 102 | `85ba3200c80de059df4d7a68a6ab62b52f139065aba6cd85f1d744453f957b86` |
| `svm-notes/research/clarity-capped-counter/lake-manifest.json` | 16 | `f91bc9abc0da22bbd2ac90f979f06e791c346a02555808e8ef467a89b7979bae` |
| `svm-notes/research/clarity-capped-counter/lakefile.toml` | 18 | `dd8fd9ef8da5011cfd3ecdf821535f592e0294cd5012f1661592474ff60ecff4` |
| `svm-notes/research/clarity-capped-counter/lean-toolchain` | 1 | `8fb7c58358b1b6d48fcc33c9b1346e0b3e1e0fca517e1e3c0f8d36860b75c205` |
| `svm-notes/research/clarity-capped-counter/receipt.json` | 54 | `7002ed92955259bd43e720ba856c4764f33f57af952f49291a533d29c6cf0ed2` |
| `svm-notes/research/clarity-capped-counter/record-counter.mjs` | 19 | `bffa3b295a3c38aa8da0f9dfe04800a3b86ed7de41babeb0309a70b5a4fea825` |
| `svm-notes/research/clarity-capped-counter/trace-receipt.json` | 39 | `fb994885c9cfc6a5a6aca0d69f579bc16933164f08cd8dec97a5faf0bc9af794` |

Related files changed in the same range, outside the two dirs:

| file | lines | sha256 |
|---|---|---|
| `examples/bitcoin/family.crust` | 16 | `8f48fd763b219c3f79d5a900d745ade0f95988dbfbd683138c23bd290188917b` |
| `examples/bitcoin/vault.crust` | 14 | `5a0d37f6fd3e5d7865954fbb45ba4d45438fa2f625578067c21733723c30359c` |
| `tests/test_bitcoin_policy.py` | 155 | `781fdc43e18ebac7d21c8bdd8b64afe1b910db7449498ef02ccd3b26d0717ef8` |

## Bitcoin side — what is compiled and proved

### What `./crust bitcoin <file> --network regtest --key NAME=PUBKEY ... [--out-dir DIR]` produces
(from `crustcli/main.py::_cmd_bitcoin`, `bitcoin/policy.py`, `bitcoin/prove.py`)

- Language: `key` declarations and 1 to 8 `spend` blocks, each `signed by a` or `signed by N of (...)` (at most 15 keys), optionally `after 1..65535 blocks`. Any one way suffices. Unused keys, duplicate keys and private-key-looking input are refused. Only `regtest` is accepted.
- Script bytes: a version 0 witness script. Ways are nested `IF <way> ELSE <rest> ENDIF`. A way is an optional `<blocks> CHECKSEQUENCEVERIFY DROP`, then `<key> CHECKSIG` or `N <keys...> M CHECKMULTISIG`. Limits: 3600 bytes, 201 operations.
- Address: BIP 173 (`bcrt1...`) of SHA-256(script). `script_pubkey` is `0020` + that hash.
- Per-spend witness templates, bottom first: an empty item (multisig only), the signatures in the key order, the branch selectors (`01` to take a way, empty to pass), then the script. With a wait, `transaction_version` is 2 and `sequence` is the block count; without one both are null.
- `<policy>.bitcoin.json` (`crust/bitcoin-policy/v1`): source hash, keys, script, address, spends. `<policy>.proof.json` (`crust/bitcoin-policy-proof/v1`): status, reason, theorem names with axioms, Lean version, hashes of the script, theory and generated Lean file, and a `limits` list.
- If not proved, old files are removed and only the proof receipt is written. Exit codes: 0 proved, 1 not proved, 2 bad input, 3 no Lean or unreadable file. The script and address are written only when proved.

### The four theorems
`BitcoinPolicy.lean` proves general theorems about a model of the opcodes (`exact`, `safe`, `live`). The four names below are generated per script by `prove.py::lean_source`.

- `compiled`: the given bytes decode to exactly Lean's own `compile` of the policy; there is at least one way; each way has 1 <= need <= keys <= 15 and wait < 65536; keys are 33 bytes starting 02 or 03 (curve membership is not checked in Lean); size <= 3600 and operation count <= 201. Proved with `decide` / `decide +kernel`.
- `only_these_spends`: if the bytes accept a witness, and BIP 68 is enforced (assumption `Enforced t age`), then some way has enough of its keys signing and the coin's real age is at least its wait.
- `each_way_works`: for any way in the policy, if the transaction claims enough age (`ripe`) and enough keys signed, some witness is accepted.
- `exactly_these_witnesses`: for every spend and every witness, the bytes' verdict equals the policy predicate `allowed`. No hypotheses.

### How `prove.py` checks the compiled bytes with Lean
1. `build()` parses the source and compiles the bytes in Python.
2. `lean_source()` writes a Lean file that imports `BitcoinPolicy` and holds the keys, the `policy` list, the `script` byte list and the four theorems.
3. `prover/lean_audit.py::audit` (timeout argument 180 s), in a temporary directory with `LEAN_PATH` set to it: (a) `lean -o X.olean X.lean` for `BitcoinPolicy` and then the generated module `CrustAuditSubject`; (b) `leanchecker` replays both through the kernel; (c) `lean --run prover/lean_audit.lean CrustAuditSubject <four full names>` reports each theorem's axioms. It is accepted only if all four exist, are theorems of that file, and use no axioms beyond `propext`, `Classical.choice`, `Quot.sound`.

Lean is located by `CRUST_LEAN`, then `~/.elan/bin/lean`, then `PATH`.

### Trust boundary observed while reading
- Lean checks bytes against the policy **as Python parsed it**. Lean does not read the `.crust` source, so the parser and key-name mapping are trusted. The README's "The Python compiler is not trusted" applies to the byte generation.
- The address, `script_pubkey`, witness templates, version and sequence in the artifact are Python output and are not covered by the four theorems.
- The model's fidelity to consensus, signature checking, SHA-256 and BIP 68 are assumed.

### Recorded Bitcoin Core comparison (`core-comparison.json`; not re-run)
Core `/Satoshi:32.1.0/`, Lean 4.36.0, seed 1, 31 policies, 1550 spends, 412 accepted, 1138 rejected, 0 mismatches, plus 10 vault steps. The README's 4,650 spends / 93 policies covers three runs; only the seed 1 file is committed. `core_check.py` only takes examples with waits <= 256, so `family.crust` (12960) is not in the Core comparison.

## Clarity side — what is proved and recorded

Contract `capped-counter.clar`: `cap` = 100, `saved` = 0; `save(amount)` asserts `amount <= u64 max` and `amount <= cap - saved`, else `(err u1)`.

`CappedCounter.lean` (on lean-clarity rev `f4f01b410cbc3572e0e991d2dff43357bb061458`, Lean 4.37.1):
- `save_exact`: from any well-typed state with `saved <= cap <= u64 max`, for every caller context and every `uint` amount, `save` returns `(ok true)` and stores the sum, or returns `(err u1)` and leaves the state unchanged, as `step` says.
- `never_over_cap`: from such a state, after any list of `save` calls by any callers, `saved <=` the original cap, the cap is unchanged and `saved` has not decreased.
- `step_is_crust_rule`: if `saved <= cap <= u64 max`, `step` equals "if `saved + amount <= cap` then the sum, else refuse". This is arithmetic about the `require` line as the authors read it; Lean does not read Crust source.
- Also present: `starts_within` (a freshly deployed counter is in that state with cap 100 and saved 0). The file runs `check_axioms` on all four.

Recorded evidence (as claimed by the README and receipts; not re-run):
- `receipt.json`: 8 synthetic calls, 8 matches, 2 Crust rules proved, 840-byte sBPF ELF. `clarity-counter.mjs` sets epoch 3.3.
- `trace-receipt.json`: 2000 calls, 670 accepted, 1330 refused, 1606 sent to Crust, 394 above 64 bits, 0 mismatches, seeds 1-4, epoch 4.1. The raw traces are not committed, so these counts can only be checked by re-recording.
- Planted faults (README claim): four altered contracts (cap ignored, wrong sum, no 64-bit check, different starting cap) fail to build; a trace with one altered value is rejected; a Crust program with `<` for `<=` is rejected. No committed script or log for these planted-fault runs was found in the folder.
- Stated limits: no theorem joins the Clarity proof and the Crust sBPF proof; the comparison is a sample over 64-bit amounts.

## Pure-Python checks run

Python 3.15.2, `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.`, from the repo root.

1. `python3 -B bitcoin/core_check.py --help`: failed, `ImportError: attempted relative import with no known parent package` (it must be run as a module).
2. `python3 -B -m bitcoin.core_check --help`: exit 0.
```
usage: python3.15 -m bitcoin.core_check [-h] --bitcoind BITCOIND
                                        [--policies POLICIES] [--cases CASES]
                                        [--seed SEED] [--out OUT]
```
(followed by the module docstring and option list). No offline self-check mode exists.

3. `python3 -B svm-notes/research/clarity-capped-counter/compare_traces.py`: exit 1, `ModuleNotFoundError: No module named 'z3'` (from `verify/program.py`). No comparison ran.

4. A scratch script (`../pycheck.py`, outside the repo) calling `policy.build` and hashing committed files:
```
README keys: bytes 78 script 63210279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798ac67029000b2752102c6047f9441ed7d6d3045406e95c07cd85c778e4b8cef3ca7abac09b95c709ee5ac68
address bcrt1qrwxu5ac0rg0qjqtcjx8ewu7rc20802taykav8ag9xrx540hjv9esk2vjx2
script_sha256 1b8dca770f1a1e090178918f9773c3c29e77a97d25bac3f50530cd4abef26173
 spend now version None sequence None witness ['<signature 1>', '01', '<script>']
 spend recover version 2 sequence 144 witness ['<signature 1>', '', '<script>']
test-key address bcrt1q9gdfhv64ag5np9p2qvqlhx059aylr5qa79cf9ccv02xvnde9f7pqyne3vw matches core-comparison.json: True
theory_sha256 matches: True
contract_sha256 matches: True
piggy source_sha256 matches: True
counts consistent: True
receipt.json sha256 in README: True
8 recorded rows follow the written rule: True 8
```
The address in item 4 is from Python only and is **not** a proof result. The row check covers only that the 8 recorded rows agree with the written rule.

Skipped:
- `./crust bitcoin ...` and `tests/test_bitcoin_policy.py`: need Lean runs, outside this pass.
- `core_check.py` comparison: needs `bitcoind` and Lean.
- `compare_traces.py` comparison: needs z3, LiteSVM bindings and four recorded traces.
- `compare_crust.py`, `clarity-counter.mjs`, `record-counter.mjs`: need Crust native dependencies, node and a lean-clarity checkout.
- `lake build`: not run by instruction.

## Claims to independently verify with Lean

- Clarity proof (README: Lean 4.37.1, this folder as working directory):
```sh
cd svm-notes/research/clarity-capped-counter && lake build --wfail
```
- Bitcoin vault proof (README: Lean 4.36.0, repo root; public example keys):
```sh
./crust bitcoin examples/bitcoin/vault.crust --network regtest \
  --key owner=0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798 \
  --key backup=02c6047f9441ed7d6d3045406e95c07cd85c778e4b8cef3ca7abac09b95c709ee5 \
  --out-dir build
```
  Expect `PROVED`, and a `vault.proof.json` with `theory_sha256` `63bfaa5453f6db090ecb6668fb63b9877b48f314794d3c579d1b19ecbea93224`. Use an `--out-dir` outside the repo to keep it clean.
- Trace recording and lean-clarity replay, from a lean-clarity checkout after copying `record-counter.mjs` and `capped-counter.clar` into `harness/`. The README shows seed 1; repeat with seeds 2-4 and outputs `t2`-`t4`:
```sh
node harness/record-counter.mjs harness/capped-counter.clar 1 25 20 /tmp/t1.json
lake build replay && .lake/build/bin/replay /tmp/t1.json
```
- Then from the Crust checkout; output should equal `trace-receipt.json`:
```sh
PYTHONPATH=. python3 svm-notes/research/clarity-capped-counter/compare_traces.py /tmp/t1.json /tmp/t2.json /tmp/t3.json /tmp/t4.json
```
- Bitcoin Core comparison (not a Lean proof build, but runs the Lean model):
```sh
python3 -m bitcoin.core_check --bitcoind /path/to/bitcoind --policies 30 --cases 50 --seed 1
```
- Planted faults: no command is given in either README; a reviewer has to alter copies by hand.
