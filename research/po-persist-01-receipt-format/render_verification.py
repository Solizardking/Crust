"""Render VERIFICATION.md from results.json and the file digests on disk.

    python3 render_verification.py

The checksum table is recomputed here, so a reviewer can pin the exact bytes that
produced the recorded run. VERIFICATION.md itself is not in the table, because a
file cannot contain its own digest.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent

CHECKSUM_FILES = (
    "SPEC.md",
    "README.md",
    "receipt_core.py",
    "validate_receipt.py",
    "make_fixtures.py",
    "record_evidence.py",
    "render_results.py",
    "render_verification.py",
    "check_numbers.py",
    "test_receipt.py",
    "results.json",
    "fixtures/expected.json",
)

TEMPLATE = """# Verification

Everything below can be re-run from this directory on any machine with Python 3.8
or newer and no third-party packages. The commands are the ones that produced
[results.json](results.json); the expected numbers are read from that file, not
typed.

## Environment used for the recorded run

| | |
| --- | --- |
| Python | {python} |
| Architecture | x86_64 Linux |
| Third-party packages | none |
| Network access during the run | none |
| Runtime execution (validator, Agave, RPC) | none |

## Commands

```sh
# 1. Rebuild the fixtures and the receipts from fixed seeds.
python3 make_fixtures.py
# expected: {{"fixtures": {fixtures}}}

# 2. Validate every fixture and rewrite the recorded run.
python3 record_evidence.py
# expected totals: {fixtures} fixtures, {accepted} accepted, {rejected} rejected,
# {checks} checks ({passing} pass, {failing} fail, {not_run} not run),
# {matched} of {fixtures} fixtures matching their recorded expectation.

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
# expected: Ran {unit_tests} tests, OK

# 7. One receipt by hand.
python3 validate_receipt.py fixtures/synthetic-clean-restart; echo "exit=$?"
# expected: verdict ACCEPT, {checks_per_receipt} total, {checks_per_receipt} pass, 0 fail, 0 not run, exit=0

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
{checksums}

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
"""


def main() -> None:
    results = json.loads((HERE / "results.json").read_text())
    totals = results["totals"]
    import unittest

    loader = unittest.TestLoader()
    suite = loader.discover(str(HERE), pattern="test_receipt.py")
    unit_tests = suite.countTestCases()

    rows = []
    for name in CHECKSUM_FILES:
        data = (HERE / name).read_bytes()
        rows.append("| `%s` | `%s` | %d |" % (name, hashlib.sha256(data).hexdigest(), len(data)))

    body = TEMPLATE.format(
        python=results["environment"]["python"],
        fixtures=totals["fixtures"],
        accepted=totals["accepted"],
        rejected=totals["rejected"],
        checks=totals["checks"],
        passing=totals["pass"],
        failing=totals["fail"],
        not_run=totals["not_run"],
        matched=totals["expectations_matched"],
        checks_per_receipt=results["checks_per_receipt"],
        unit_tests=unit_tests,
        checksums="\n".join(rows),
    )
    (HERE / "VERIFICATION.md").write_text(body)
    print("wrote VERIFICATION.md")


if __name__ == "__main__":
    main()
