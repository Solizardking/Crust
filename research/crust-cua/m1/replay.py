# SPDX-License-Identifier: Apache-2.0
"""Finite static panel model, no device, website, or agent control."""
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else HERE.parents[2]
sys.path.insert(0, str(ROOT))
from compiler.interp import call, load_module
from compiler.version import compiler_sha256


def run():
    src = HERE / "task.crust"
    mod = load_module(src.read_text())
    sha = lambda data: hashlib.sha256(data).hexdigest()
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp) / "generated.py"
        subprocess.run([sys.executable, str(ROOT / "crust"), "compile",
                        str(src), "--target", "python", "--out", str(out)],
                       check=True, stdout=subprocess.DEVNULL)
        spec = importlib.util.spec_from_file_location("generated_task", out)
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        for start, goal, actions in itertools.product(
                (0, 1, 2), (0, 1, 2), itertools.product((0, 1, 2), repeat=3)):
            ref = interpreted = generated = start
            for action in actions:
                ref = 1 if ref in (0, 1) and action == 1 else ref
                interpreted = call(mod, "next_panel", interpreted, action)
                generated = gen.next_panel(generated, action)
                if not ref == interpreted == generated:
                    raise AssertionError("panel mismatch")
            expected = ref in (0, 1) and goal in (0, 1) and ref == goal
            observed = call(mod, "task_complete", interpreted, goal)
            emitted = gen.task_complete(generated, goal)
            if not expected == observed == emitted:
                raise AssertionError("goal mismatch")
            rows.append([start, goal, list(actions), ref, expected])
        return {
            "schema": "crust/cua-m1/v1",
            "scope": "fictional static two-panel model",
            "sequences": len(rows),
            "backend_comparisons": len(rows) * 8,
            "mismatches": 0,
            "reference_goal_matches": sum(r[-1] for r in rows),
            "compiler_sha256": compiler_sha256(),
            "source_sha256": sha(src.read_bytes()),
            "generated_python_sha256": sha(out.read_bytes()),
            "fixture_sha256": sha(json.dumps(rows, separators=(",", ":")).encode()),
            "browser_control": "not_run",
            "screenshot_fidelity": "not_measured",
            "formal_proof": "not_run",
            "upstream_driver": "not_integrated",
            "authorization": False,
        }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
