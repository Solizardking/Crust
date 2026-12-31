"""Builds the three oracle programs of percolator-lean at three commits and tries the adapter before and after #464.

  python3 ab.py build --upstream DIR --lean-svm DIR --work DIR
  python3 ab.py try   --upstream DIR --work DIR --out receipt.json

`--upstream` is a clone of github.com/aeyakovenko/percolator-lean, `--lean-svm` a built clone of its compiler at the pin.
Nothing is sent anywhere: the programs run in LiteSVM.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import resource
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEAN_SVM = "8393f43f591e5caf7a0b4e68725d0d231bc7bc44"
COMMITS = {
    "pinned": "a6c7e9d12f5b183a3a4e83139a90475af8ca1416",
    "before": "081c049c",
    "after": "c1b05746",
}
PROGRAMS = {
    "oracle_adapter.so": ("Percolator.OracleAdapter", "Percolator.Oracle.Adapter.dispatch"),
    "ewma_oracle.so": ("Percolator.EwmaOracle", "Percolator.EwmaOracle.dispatch"),
    "propamm.so": ("Percolator.PropAmm", "Percolator.PropAmm.entry"),
}
CORE = {"percolator.so": ("Percolator.Core.Program", "Percolator.Core.program")}


def require(right, what):
    if not right:
        raise SystemExit(what)


def git(where, *words):
    return subprocess.run(["git", "-C", where, *words], check=True, capture_output=True, text=True).stdout.strip()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def timed(argv, log, cwd, env):
    """Runs one command; what it says goes to `log`."""
    begun, before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(log, "w") as out:
        code = subprocess.run(["/usr/bin/env", "time", "-f", "PEAK %M", *argv], cwd=cwd, env=env, stdout=out, stderr=out).returncode if shutil.which("time") \
            else subprocess.run(argv, cwd=cwd, env=env, stdout=out, stderr=out).returncode
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return code, {"seconds": round(time.monotonic() - begun, 1), "processor_seconds": round(used.ru_utime + used.ru_stime - before.ru_utime - before.ru_stime, 1)}


def build(args):
    require(git(args.lean_svm, "rev-parse", "HEAD") == LEAN_SVM, "another Lean-SVM than the pin")
    require(not git(args.lean_svm, "status", "--porcelain", "--untracked-files=no"), "a changed Lean-SVM")
    compiler = args.lean_svm / ".lake/build/bin/lean-svm"
    found = {}
    for name, commit in COMMITS.items():
        tree = args.work / name
        if not tree.exists():
            git(args.upstream, "worktree", "add", "--detach", tree, commit)
        require(git(tree, "rev-parse", "HEAD").startswith(commit) and not git(tree, "status", "--porcelain", "--untracked-files=no"), f"{tree} is not {commit}")
        pins = json.loads((tree / "lake-manifest.json").read_text())["packages"]
        require([p["rev"] for p in pins] == [LEAN_SVM], f"{name} pins another Lean-SVM")
        (tree / ".lake/packages").mkdir(parents=True, exist_ok=True)
        package = tree / ".lake/packages/lean-svm"
        if not package.exists():
            package.symlink_to(args.lean_svm)
        (tree / "build").mkdir(exist_ok=True)
        programs = PROGRAMS | (CORE if name == "after" else {})
        claimed = {p["file"]: p for p in json.loads((tree / "programs.json").read_text())}
        code, took = timed(["lake", "build", *[m for m, _ in programs.values()]], args.work / f"{name}-lake.log", tree, os.environ)
        require(code == 0, f"lake build failed: see {args.work}/{name}-lake.log")
        rows = {}
        for file, (module, entry) in programs.items():
            env = os.environ | {"LEAN_PATH": f"{package}/.lake/build/lib/lean:{tree}/.lake/build/lib/lean"}
            log = args.work / f"{name}-{file}.log"
            code, used = timed([str(compiler), "build", module, entry, "-o", f"build/{file}", "--certify"], log, tree, env)
            elf = tree / "build" / file
            rows[file] = {
                "bytes": elf.stat().st_size if elf.exists() else None, "sha256": sha256(elf) if elf.exists() else None,
                "upstream_says": {k: claimed[file][k] for k in ("size", "sha256")},
                "certify_exit": code, "certifier_said": log.read_text(errors="replace").replace(str(args.work), "").strip().splitlines()[-12:],
            } | used
            print(name, file, rows[file]["sha256"], code, used, flush=True)
        found[name] = {"commit": git(tree, "rev-parse", "HEAD"), "tree": git(tree, "rev-parse", "HEAD^{tree}"), "lean": (tree / "lean-toolchain").read_text().strip(), "lake_build": took, "programs": rows}
    (args.work / "built.json").write_text(json.dumps(found, indent=1) + "\n")


def rows_of(text):
    return [json.loads(line[line.index("ROW ") + 4:]) for line in text.splitlines() if "ROW {" in line]


def attempt(args):
    built = json.loads((args.work / "built.json").read_text())
    for commit in built.values():
        for file, row in commit["programs"].items():
            require(row["certify_exit"] == 0 and (row["bytes"], row["sha256"]) == tuple(row["upstream_says"].values()), f"{file} is not what upstream says")
    # the tests of #464 with one more file, in a copy; the checkouts stay as they are
    stage = args.work / "stage"
    if stage.exists():
        shutil.rmtree(stage)
    after, before = args.work / "after", args.work / "before"
    for part in ("svm-runner", "Percolator", "build"):
        shutil.copytree(after / part, stage / part, ignore=shutil.ignore_patterns("target"))
    (stage / "build/old").mkdir()
    shutil.copy(before / "build/oracle_adapter.so", stage / "build/old/oracle_adapter.so")
    shutil.copy(HERE / "ab464_tests.rs", stage / "svm-runner/src/ab464_tests.rs")
    lib = stage / "svm-runner/src/lib.rs"
    lib.write_text(lib.read_text().replace("mod adapter_old_price_tests;", "mod ab464_tests;\nmod adapter_old_price_tests;", 1))
    run = subprocess.run(["cargo", "test", "--offline", "--release", "--locked", "--manifest-path", stage / "svm-runner/Cargo.toml", "--",
                          "--nocapture", "--test-threads=1", "ab464_tests", "adapter_old_price_tests", "unfunded_companion_tests::oracle_adapter"],
                         capture_output=True, text=True)
    (args.work / "try.log").write_text(run.stdout + run.stderr)
    require(run.returncode == 0, f"a test failed: see {args.work}/try.log")
    passed, failed = map(int, re.search(r"test result: ok\. (\d+) passed; (\d+) failed", run.stdout).groups())
    rows = rows_of(run.stdout)
    receipt = {
        "schema": "crust/percolator-upstream-464-ab/v1",
        "what": "the oracle adapter of percolator-lean before and after its change #464, on the same Core, feeds and clock, in LiteSVM",
        "upstream": "https://github.com/aeyakovenko/percolator-lean", "lean_svm": LEAN_SVM,
        "built": built, "tests": {"passed": passed, "failed": failed}, "rows": rows,
        "sources_sha256": {n: sha256(HERE / n) for n in ("ab.py", "ab464_tests.rs")},
        "machine": {"arch": platform.machine(), "system": platform.system(), "processors": os.cpu_count(), "cargo": subprocess.run(["cargo", "--version"], capture_output=True, text=True).stdout.strip()},
        "reviewed_by_someone_else": False,
        "not_run": ["a check of these bytes in Lean's kernel", "read bounds", "ARM64", "Agave itself: LiteSVM only", "Devnet or any other public network", "Chainlink, Switchboard and custom feeds"],
    }
    args.out.write_text(json.dumps(receipt, indent=1) + "\n")
    print(passed, "passed,", len(rows), "rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("do", choices=("build", "try"))
    for name in ("upstream", "lean-svm", "work", "out"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    for name in ("upstream", "lean_svm", "work"):
        if getattr(args, name):
            setattr(args, name, getattr(args, name).resolve())
    {"build": build, "try": attempt}[args.do](args)
