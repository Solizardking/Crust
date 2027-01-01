# SPDX-License-Identifier: Apache-2.0
"""Crust CUA M0: compare a finite fictional policy against two backends.
Not a computer-use driver, real authorization mechanism, or proof.
"""
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE.parents[1]
sys.path.insert(0, str(ROOT))
from compiler.interp import call, load_module
from compiler.version import compiler_sha256


def run():
    source = HERE / "policy.crust"
    module = load_module(source.read_text())
    digest = lambda b: hashlib.sha256(b).hexdigest()
    rows = []
    with tempfile.TemporaryDirectory() as work:
        emitted = Path(work) / "policy.py"
        subprocess.run([sys.executable, str(ROOT / "crust"), "compile",
                        str(source), "--target", "python", "--out", str(emitted)],
                       check=True, stdout=subprocess.DEVNULL)
        spec = importlib.util.spec_from_file_location("generated_policy", emitted)
        generated = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generated)
        for task, fixture, consent, remaining in itertools.product(
            (0, 1, 2, 3, 4, 255, 2**64 - 1), (False, True),
            (False, True), (0, 1, 2, 3, 10, 2**64 - 1)
        ):
            expected = 0
            if fixture and consent and remaining:
                expected = {0: 1, 1: 1, 2: 2}.get(task, 0)
            args = (task, fixture, consent, remaining)
            a = call(module, "disposition", *args)
            b = generated.disposition(*args)
            if a != expected or b != expected:
                raise AssertionError(("disposition", args, expected, a, b))
            after = remaining - 1 if expected else remaining
            ar = call(module, "remaining_after", remaining, expected)
            br = generated.remaining_after(remaining, expected)
            if ar != after or br != after:
                raise AssertionError(("budget", args, after, ar, br))
            rows.append([*args, expected, after])
        result = {
            "schema": "crust/cua-m0/v1",
            "scope": "fictional task dispositions only",
            "fixture_cases": len(rows),
            "backend_comparisons": 4 * len(rows),
            "mismatches": 0,
            "source_sha256": digest(source.read_bytes()),
            "generated_python_sha256": digest(emitted.read_bytes()),
            "compiler_sha256": compiler_sha256(),
            "fixture_sha256": digest(json.dumps(rows, separators=(",", ":")).encode()),
            "browser_control": "not_run",
            "desktop_control": "not_run",
            "upstream_driver": "not_integrated",
            "formal_proof": "not_run",
            "authorization": False,
        }
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
