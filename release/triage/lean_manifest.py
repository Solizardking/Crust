#!/usr/bin/env python3
"""Builds the Lean files of a tree from their sources, without Lake and without a cache, and lists every theorem and the axioms it rests on.

    python3 release/triage/lean_manifest.py TREE WORK OUT.csv [--lean DIR] [--jobs 3]

The names and axioms come from the compiled file, through prover/lean_audit.lean, so a comment or a source file cannot leave one out.
A file that needs a package this tree does not hold, such as Mathlib, is written down as NOT RUN with the package it needs.
"""
import argparse
from collections import Counter
import csv
from graphlib import TopologicalSorter
import json
import os
from pathlib import Path
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

STANDARD = {"propext", "Classical.choice", "Quot.sound"}
OWN = ("Init", "Std", "Lean", "Lake")
#: Written by a program, not by a person. Counted apart.
GENERATED = re.compile(r"Ctc1ByteModel|ByteModel\.lean$|/generated/")


def imports(path):
    text = re.sub(r"/-.*?-/|--[^\n]*", "", path.read_text(errors="replace"), flags=re.S)
    return re.findall(r"^\s*(?:public\s+|meta\s+)*import\s+(?:all\s+)?([\w.«»]+)", text, re.M)


def find(module, file, files):
    """The file that an import names, looked up from the nearest folder above. Also gives that folder."""
    for root in file.parents:
        if (found := root / (module.replace(".", "/") + ".lean")) in files:
            return found, root
    return None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tree", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--lean", default="lean")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    tree, out, table_file = args.tree.resolve(), args.work.resolve(), args.out.resolve()
    os.chdir(tree)
    files = {f.relative_to(tree) for f in tree.rglob("*.lean") if f.name not in ("lakefile.lean", "lean_audit.lean")}
    roots, missing, after = {}, {f: [] for f in files}, {f: set() for f in files}
    for f in files:
        for m in imports(f):
            if m.split(".")[0] not in OWN:
                other, root = find(m, f, files)
                if other:
                    after[f].add(other)
                    roots[other] = root     # a file is named the way others import it
                else:
                    missing[f].append(m.split(".")[0])
    done, rows = {}, []

    def one(f):
        bad = sorted(set(missing[f])) or [str(d) for d in after[f] if done.get(d) != "built"]
        if bad:
            done[f] = "not run"
            return f, "NOT RUN", "needs " + ", ".join(bad), []
        root = roots.get(f, f.parent)
        place, name = out / root, ".".join(f.relative_to(root).with_suffix("").parts)
        olean = place / f.relative_to(root).with_suffix(".olean")
        olean.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "LEAN_PATH": ":".join(str(out / p) for p in (root, *root.parents)), "LEAN_NUM_THREADS": "1"}
        try:
            got = subprocess.run([args.lean, "--root=" + str(tree / root), "-o", str(olean), str(tree / f)], cwd=tree / root, env=env, capture_output=True, text=True, timeout=1500)
            if got.returncode or not olean.exists():
                done[f] = "failed"
                return f, "FAILED", next((x for x in (got.stdout + got.stderr).splitlines() if "error" in x), "no reason given").replace(str(tree) + "/", "")[:200], []
            done[f] = "built"
            said = subprocess.run([args.lean, "--run", str(tree / "prover/lean_audit.lean"), name, "--all"], cwd=place, env=env, capture_output=True, text=True, timeout=600)
            return (f, "built", "", json.loads(said.stdout)) if not said.returncode else (f, "FAILED", "the audit said: " + said.stderr[:150], [])
        except subprocess.TimeoutExpired:
            done[f] = "failed"
            return f, "NOT RUN", "stopped after its time limit", []

    order, running = TopologicalSorter(after), {}
    order.prepare()
    with ThreadPoolExecutor(args.jobs) as pool:
        while order.is_active():
            running.update({f: pool.submit(one, f) for f in order.get_ready()})
            f = next((f for f, job in running.items() if job.done()), None) or next(iter(running))
            rows.append(running.pop(f).result())
            order.done(f)
    lines = []
    for f, state, why, found in sorted(rows, key=lambda r: str(r[0])):
        source = set(re.findall(r"\b(?:theorem|lemma)\s+([^\s:({\[]+)", (tree / f).read_text(errors="replace")))
        source = {n.split(".")[-1].strip("«»") for n in source}
        if not found:
            lines.append({"file": f, "kind": "", "state": state, "name": "", "axioms": "", "beyond_the_standard_three": "", "note": why or "no theorem in it"})
        for c in found:
            # A name that the source does not declare was made by Lean itself, for a definition or a match.
            kind = "made by Lean" if c["name"].split(".")[-1].strip("«»") not in source else "in a generated file" if GENERATED.search(str(f)) else "written"
            more = sorted(set(c["axioms"]) - STANDARD - ({c["name"]} if not c["theorem"] else set()))
            lines.append({"file": f, "kind": kind, "state": state if c["theorem"] else "AXIOM", "name": c["name"], "axioms": " ".join(c["axioms"]), "beyond_the_standard_three": " ".join(more), "note": ""})
    with table_file.open("w", newline="") as f:
        table = csv.DictWriter(f, lines[0], lineterminator="\n")
        table.writeheader()
        table.writerows(lines)
    print(Counter(r[1] for r in rows), "files", Counter((x["kind"], x["state"]) for x in lines if x["name"]), "beyond", [x["name"] for x in lines if x["beyond_the_standard_three"]])
    for r in rows:
        if r[1] != "built":
            print(r[1], r[0], r[2])


if __name__ == "__main__":
    main()
