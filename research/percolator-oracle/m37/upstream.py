"""Compiles M35, M36 and M37 together with upstream's own model, and then tries to break that.

    python upstream.py ENGINE > NEW.json

ENGINE is your own clone of aeyakovenko/percolator at the commit below. One file of it is read, and none is copied into this repository. Then
  1. the checkers of other authors look at the finished proofs again (see ../m36/kernels.py),
  2. single characters of upstream's model are changed, one at a time. Each time the proof has to fail. If it did not, it would say nothing about that model.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT, MODEL = "afdadecaf807ff6f39a7f752e35d0cc5b2042ae1", "proofs/aristotle/statements/Spec/KFModel.lean"
MINE = {"Schedules": HERE.parent / "m35", "Widths": HERE.parent / "m36", "Upstream": HERE}
NAMES = [f"Crust.Upstream.{n}" for n in ("fast_is_theirs", "wide_is_theirs", "snap_is_theirs", "panics_are_ruled_out", "ours_keeps", "contracts_give_the_model", "no_schedule_makes_money_by_contract")]
AXIOMS = ["propext", "Classical.choice", "Quot.sound"]
MISTAKES = {                                     # what, in which definition, the text there, and the text instead
    "the short way rounds a loss toward zero": ("sadRes", "Int.fdiv numerator (ADL_ONE", "Int.tdiv numerator (ADL_ONE"),
    "the short way takes the other branch": ("sadRes", "ADL_ONE ≠ 0", "ADL_ONE = 0"),
    "the contract of the payment rounds a loss toward zero": ("fl", "Int.fdiv", "Int.tdiv"),
    "the contract forbids a mark that is exactly now": ("carry_i", "s ≤ f_now", "s < f_now"),
    "the contract lets the mark go one too far": ("carry_ii", "< f_delta * den a + A", "≤ f_delta * den a + A"),
    "the contract allows a debt": ("carry_ii", "f_delta * den a ≤ A", "f_delta * den a - A ≤ A"),
    "the new mark is not rounded up": ("fsnapRes", "let mag := if r ≠ 0 then q + 1 else q", "let mag := q"),
    "a mark that is exactly now is refused": ("fsnapRes", "if next > f_now", "if next ≥ f_now"),
    "one whole atom may stay unpaid": ("subAtomRes", "gap * abs_basis < den a_basis", "gap * abs_basis ≤ den a_basis"),
}


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else Path(data).read_bytes()).hexdigest()


def call(folder, *args, cwd=None):
    return subprocess.run(args, cwd=cwd or folder, env={**os.environ, "LEAN_PATH": str(folder)}, capture_output=True, text=True, timeout=600)


def lean(folder, where, name):
    """-M keeps a proof that runs away from taking all the memory."""
    return call(folder, "lean", "-j", "1", "-M", "3000", "-DwarningAsError=true", "-o", f"{folder}/{name.replace('.', '/')}.olean", f"{name.replace('.', '/')}.lean", cwd=where)


def build(folder, model):
    """The model and our three files. Gives back what Lean says about axioms, or the first thing that fails."""
    source = folder / "source/Spec"
    source.mkdir(parents=True, exist_ok=True)
    (folder / "Spec").mkdir(exist_ok=True)
    (source / "KFModel.lean").write_text(model)
    for where, name in [(source.parent, "Spec.KFModel"), *((where, name) for name, where in MINE.items())]:
        done = lean(folder, where, name)
        if done.returncode:
            return name, done.stdout + done.stderr
    return None, done.stdout


def main(engine):
    found = call(engine, "git", "-C", engine, "rev-parse", "HEAD").stdout.strip()
    model = (Path(engine) / MODEL).read_text()
    if found != COMMIT or call(engine, "git", "-C", engine, "status", "--porcelain", MODEL).stdout:
        raise SystemExit(f"ENGINE must be at {COMMIT}, and is at {found or 'no commit'}")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        failed, said = build(folder, model)
        if failed:
            raise SystemExit(f"{failed} does not compile:\n{said}")
        used = dict(re.findall(r"'([\w.]+)' depends on axioms: \[([^\]]*)\]", said))
        if set(used) != set(NAMES) or any(set(a.split(", ")) - set(AXIOMS) for a in used.values()):
            raise SystemExit(said)
        out = {"lean": {"status": "accepted", "version": call(folder, "lean", "--version").stdout.strip(), "axioms": sorted({a for v in used.values() for a in v.split(", ")})}}
        data = folder / "proof.ndjson"
        if shutil.which("leanexport"):
            data.write_text(call(folder, "leanexport", "Upstream", "--", *NAMES).stdout)
        (folder / "nanoda.json").write_text(json.dumps({"export_file_path": str(data), "use_stdin": False, "permitted_axioms": AXIOMS, "unpermitted_axiom_hard_error": True, "nat_extension": True, "string_extension": True, "print_success_message": True}))
        for tool, args in (("nanoda_bin", ["nanoda.json"]), ("con-ron", [str(data)]), ("leanchecker", ["Upstream"])):
            if not shutil.which(tool) or (tool != "leanchecker" and not data.exists()):
                out[tool] = {"status": "not_run", "why": "not installed"}
                continue
            done = call(folder, tool, *args)
            count = re.search(r"(?:Checked|accepted) (\d+) declarations", done.stdout + done.stderr)
            out[tool] = {"status": "accepted" if done.returncode == 0 and (tool == "leanchecker" or count) else "REFUSED", **({"declarations": int(count[1])} if count else {})}
    noticed = {}
    for what, (inside, old, new) in MISTAKES.items():
        start = model.index(f"\ndef {inside} ")
        end = model.index("\n\n", start)
        if model[start:end].count(old) != 1:
            raise SystemExit(f"{what}: the text is there {model[start:end].count(old)} times")
        with tempfile.TemporaryDirectory() as folder:
            failed, said = build(Path(folder), model[:start] + model[start:end].replace(old, new) + model[end:])
        noticed[what] = {"changed": inside, "fails in": failed, "theorem": said and next((n for n in reversed(re.findall(r"^(?:theorem|def) (\w+)", "\n".join((HERE / "Upstream.lean").read_text().split("\n")[:int(said.split(":")[1])]), re.M))), None) if failed == "Upstream" else None}
    return {"schema": "crust/percolator-oracle-m37-upstream/v1", "upstream": {"repository": "aeyakovenko/percolator", "commit": COMMIT, "file": MODEL, "sha256": sha(model.encode()), "license": "Apache-2.0", "copied here": False},
            "sha256": {f"{where.name}/{name}.lean": sha(where / f"{name}.lean") for name, where in MINE.items()}, "theorems": NAMES, "checkers": out,
            "mistakes put into upstream's model, and where the proof fails": noticed, "upstream's own proofs": "not run by us"}


if __name__ == "__main__":
    print(json.dumps(main(os.path.abspath(sys.argv[1])), indent=1))
