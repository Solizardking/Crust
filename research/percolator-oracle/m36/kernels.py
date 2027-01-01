"""Lets checkers that other people wrote look at the finished proof again.

    python kernels.py > NEW.json

Lean checks a proof with its own kernel. A mistake in that kernel would pass unseen. So this writes the proof out as plain data and gives it to nanoda (in Rust,
by another author), to con-ron, and back to Lean's leanchecker. The first two read only the data, not our files. All of them came with the Lean 4.36.0 toolchain
here. Where one is missing it says not_run.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ["Crust.Widths.fixed_is_model", "Crust.Widths.fixed_answers", "Crust.Widths.run_fixed_is_model", "Crust.Widths.no_schedule_makes_money_fixed", "Crust.Widths.too_far_refuses",
         "Crust.Schedules.nothing_new", "Crust.Schedules.two_schedules", "Crust.Schedules.no_schedule_makes_money", "Crust.Schedules.little_is_left"]
AXIOMS = ["propext", "Classical.choice", "Quot.sound"]


def main():
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "LEAN_PATH": folder}

        def call(*args, cwd=folder):
            return subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
        said = ""
        for where, name in ((HERE.parent / "m35", "Schedules"), (HERE, "Widths")):
            done = call("lean", "-DwarningAsError=true", "-o", f"{folder}/{name}.olean", f"{name}.lean", cwd=where)
            if done.returncode:
                raise SystemExit(done.stdout + done.stderr)
            said += done.stdout
        used = {a for line in said.splitlines() if "[" in line for a in line.split("[")[1].rstrip("]").split(", ")}
        if used - set(AXIOMS):
            raise SystemExit(f"other axioms: {used}")
        out = {"lean": {"status": "accepted", "version": call("lean", "--version").stdout.strip(), "axioms": sorted(used)}}
        data = Path(folder) / "proof.ndjson"
        if shutil.which("leanexport"):
            data.write_text(call("leanexport", "Widths", "--", *NAMES).stdout)
        config = {"export_file_path": str(data), "use_stdin": False, "permitted_axioms": AXIOMS, "unpermitted_axiom_hard_error": True, "nat_extension": True, "string_extension": True, "print_success_message": True}
        (Path(folder) / "nanoda.json").write_text(json.dumps(config))
        for tool, args in (("nanoda_bin", ["nanoda.json"]), ("con-ron", [str(data)]), ("leanchecker", ["Widths"])):
            if not shutil.which(tool) or (tool != "leanchecker" and not data.exists()):
                out[tool] = {"status": "not_run", "why": "not installed"}
                continue
            done = call(tool, *args)
            found = re.search(r"(?:Checked|accepted) (\d+) declarations", done.stdout + done.stderr)
            good = done.returncode == 0 and (tool == "leanchecker" or found)
            out[tool] = {"status": "accepted" if good else "REFUSED", **({"declarations": int(found[1])} if found else {})}
    return {"schema": "crust/percolator-oracle-m36-kernels/v1", "theorems": NAMES, "sha256": {f: hashlib.sha256((HERE.parent / f).read_bytes()).hexdigest() for f in ("m35/Schedules.lean", "m36/Widths.lean")}, "checkers": out}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
