# Verification

Everything below can be re-run from this directory on any machine with Python 3.8
or newer and no third-party packages. The commands are the ones that produced
[results.json](results.json); the expected numbers are read from that file, not
typed.

## Environment used for the recorded run

| | |
| --- | --- |
| Python | 3.10.12 |
| Architecture | x86_64 Linux |
| Third-party packages | none |
| Network access during the run | none |
| Runtime execution (validator, Agave, RPC) | none |

## Commands

```sh
# 1. Rebuild the fixtures and the receipts from fixed seeds.
python3 make_fixtures.py
# expected: {"fixtures": 26}

# 2. Validate every fixture and rewrite the recorded run.
python3 record_evidence.py
# expected totals: 26 fixtures, 2 accepted, 24 rejected,
# 702 checks (577 pass, 31 fail, 94 not run),
# 26 of 26 fixtures matching their recorded expectation.

# 3. Render the readable report from the recorded run.
python3 render_results.py
# expected: wrote RESULTS.md

# 4. Check that the numbers in the prose match the recorded run.
python3 check_numbers.py
# expected: 13 claims checked, 0 mismatched

# 5. Render this file.
python3 render_verification.py
# expected: wrote VERIFICATION.md

# 6. Run the unit suite.
python3 -m unittest -v test_receipt
# expected: Ran 37 tests, OK

# 7. One receipt by hand.
python3 validate_receipt.py fixtures/synthetic-clean-restart; echo "exit=$?"
# expected: verdict ACCEPT, 27 total, 27 pass, 0 fail, 0 not run, exit=0

python3 validate_receipt.py fixtures/synthetic-torn-restart; echo "exit=$?"
# expected: verdict REJECT, failed: restart.byte_equality, exit=1
```

Steps 1 to 5 rewrite `fixtures/`, `results.json`, `RESULTS.md` and this file.
Nothing else in the tree is modified.

## What to check independently

1. `git status` after steps 1 to 5: the fixture bytes, `fixtures/expected.json`,
   `results.json`, `RESULTS.md` and this file are byte-identical to the committed
   versions, so the builder and the validator are deterministic, not merely
   re-runnable.
2. `grep -n "import" receipt_core.py validate_receipt.py record_evidence.py`:
   standard library and local modules only.
3. Pick any fixture directory and change one byte of any state file, then run
   step 7 on it. The verdict must flip to reject and name the digest check for
   that state.
4. Copy any fixture directory somewhere else and run step 7 there. The verdict
   must be identical, because the verdict carries no absolute path.
5. Take `fixtures/synthetic-simulation-transition/receipt.json`, set
   `evidence_class` to `persistence_restart` and
   `claims.persisted_across_process_restart` to `true`, then run step 7. It must
   reject with `restart.class_requirement` and `restart.byte_equality`. That is
   the M14-as-persistence case.

## Self-found defects during construction

These were found and fixed before submission; they are listed because a reviewer
should know where the fragile joints are.

1. `receipt.required_fields` treated the nested `not_run.entry` shape as a node
   that must exist once, so every receipt failed with a phantom missing field.
   Fixed by separating template shapes from required nodes.
2. The first fixture builder wrote shared byte files at the fixture root while the
   receipts used relative paths, so a negative control would have hashed another
   fixture's bytes. Fixed by making every fixture directory self-contained.
3. A wrapper-offset control was expected to fail both `wrapper.embedded_segment`
   and `wrapper.embedded_unique`. The unique check legitimately passed, because
   the shifted window still occurs once. The expectation was corrected and a
   separate duplicate-segment fixture now fails `wrapper.embedded_unique` for the
   right reason.
4. The stdlib-only audit counted this package's own modules as third-party, so the
   recorded run said `stdlib_only: false`. Fixed to allow local module names.
5. One unit test asserted a specific check id for a malformed `not_run` entry that
   the type check catches first. The test now asserts the rejection without
   pinning which of the two layers reports it.
6. `check_numbers.py` first claimed a SPEC.md phrase that does not exist, so it
   reported a mismatch against a document with no drift. The claim now points at
   the sentence the specification actually contains.

## File digests at this commit

| File | SHA-256 | Bytes |
| --- | --- | --- |
| `SPEC.md` | `0c91a75719ed7a3c46a0f3886ee0c7fa265908c3d1dbecc0b893004cbb25215e` | 8874 |
| `README.md` | `071e74cf65e7c899cc1867775ef172c007957eb2b9833a0b92fd462c836e7821` | 7304 |
| `receipt_core.py` | `226d8ca7be5b92dd5f48b9eae5cf7b302e30720660887b80839ec68e31257568` | 31874 |
| `validate_receipt.py` | `48f64770879af63b1c8970ef588bfdc532276ee22da278ce6d863fe793a30b95` | 2452 |
| `make_fixtures.py` | `b5ead53562a1481c4d74bae73f17c39ee9028ab418b4ee0b6c46f88eaa8cff8b` | 17876 |
| `record_evidence.py` | `760c42dcdb9477acd92a62751627e91a6b8e5590ccd8de4e7646ab6a6a0e9aa8` | 4571 |
| `render_results.py` | `29afc33eb6872db0e7980a114a71c76e03ccbd58930e917cca125c7c87a2324c` | 3453 |
| `render_verification.py` | `4744f7df263794ef0c4b11b07b8df7a66ea7027728ef6f85133c300dd4152eac` | 6971 |
| `check_numbers.py` | `b33e49974106de7394e12ea9674e8e16f54e8e69f9ece2a7e5f260710867a40b` | 3154 |
| `test_receipt.py` | `74d08d68e1093df90e06b0e92e268e8dd405758cb2224a2308a9f0d890eb0ee0` | 13112 |
| `results.json` | `ddcdc92c14bbafd5b899f99d7dabd525b2f3fc7e9451ef0493015e92ac6cb778` | 23804 |
| `fixtures/expected.json` | `ec87a4d76dcf976064355b3b0df9f6783f6af51f2c556fedb9aafd7a2aa4d549` | 7688 |

`fixtures/expected.json` pins every receipt's SHA-256, so a change to any receipt
shows up in both that file and this table.

## Not verified here

- No Agave validator was started and no RPC was queried. `not_run.live_rpc_finality`
  says so in every receipt.
- The owner's M17 archive is private and is not part of this package. Its receipt
  is read as a document, not re-validated byte for byte.
- No second host executed anything, so `not_run.independent_second_host_execution`
  stands.
- Account bytes are not decoded. `not_run.account_layout_decode` stands.
