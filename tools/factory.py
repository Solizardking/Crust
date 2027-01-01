#!/usr/bin/env python3
"""The factory line: take one example from its source to a passport, with the tools that Crust already has.

    python3 tools/factory.py make counter OUT     build, prove, replay and package it. Seconds to a minute
    python3 tools/factory.py check OUT            do it all again and compare every byte
    python3 tools/factory.py write                make all 25 again and write site/factory-runs/. Minutes
    python3 tools/factory.py list                 write site/factory.json again, after docs/factory-lines.json changed. Nothing runs
    python3 tools/factory.py verify               compare site/factory-runs/ with the files it names. Seconds, and nothing runs

make, check and write need z3-solver and solders. Without one of them that step says not_run, and never passes.
This is not a compiler, a prover or a registry. It calls compiler/, verify/ and examples/catalog/, and writes down
what they said in one shape: crust/factory-manifest/draft-1. The shape is described in docs/factory.md.
No network, no wallet, no real key.
"""
import argparse
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sdk/python"), str(ROOT / "examples/catalog")]
SITE = ROOT / "site/factory-runs"
CATALOG = ROOT / "site/crust-example-catalog.json"
SCHEMA = "crust/factory-manifest/draft-1"
AUTHOR = "Solizardking"
STATIONS = ("build", "verification", "replay", "performance", "passport", "review")
# What a machine did, and what we know because of it, are two lists on purpose.
PROCESS = ("queued", "running", "completed", "failed", "blocked", "not_started")
FACTS = ("checked_by_author", "repeated_by_someone_else", "failed", "not_run", "blocked", "unsupported", "observed", "simulated")
KNOWN = ("checked_by_author", "repeated_by_someone_else")
HEX = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[a-z][a-z0-9_]{0,39}")
NOT_COVERED = [
    "a rule that nobody wrote",
    "the loader, the network, fees, signatures, and who holds a key",
    "that Z3, the sBPF model and the local test VM are right",
    "a security review",
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(value):
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode()


def rows():
    return {row["id"]: row for row in json.loads(CATALOG.read_text())["programs"]}


def not_run(why, process="not_started"):
    return {"process": process, "fact": "not_run", "why": why}


def line(name):
    """Returns the files of one example. The manifest names the other files, and measured.json is not part of it."""
    from compiler.program_sbpf import compile_program
    from verify.proof_passport import make_passport
    row, clock, seconds = rows()[name], time.perf_counter(), {}

    def lap(what):
        nonlocal clock
        now = time.perf_counter()
        seconds[what], clock = round(now - clock, 2), now
    source = (ROOT / row["source_path"]).read_bytes()
    made = compile_program(source.decode(), "both", True)
    if compile_program(source.decode(), "both", True).elf != made.elf:
        raise SystemExit(f"{name}: two builds gave different bytes")
    lap("build twice")
    files = {"program.crust": source, "program.so": made.elf}
    stations = {"build": {"process": "completed", "fact": "checked_by_author", "what": "the same source gave the same bytes twice", "elf_sha256": sha(made.elf), "elf_bytes": len(made.elf), "optimized": True}}
    properties = []
    try:
        from verify.program import prove_program
        proof = prove_program(source.decode(), made, jobs=1, optimize=True)
    except ImportError:
        proof = None
    if proof:
        proof.pop("seconds")
        good = proof["status"] == "proved" and proof["bytes"]["status"] == "proved" and all(r["status"] == "proved" for r in proof["rules"])
        properties = [{"id": f"{name}/{n}", "instruction": r["instruction"], "rule": r["rule"], "line": r["line"], "result": r["status"]} for n, r in enumerate(proof["rules"], 1)]
        files["proof.json"] = dump(proof)
        stations["verification"] = {"process": "completed", "fact": "checked_by_author" if good else "failed", "what": "each rule in the source holds for every input, on the compiled bytes", "checker": f"Z3 {proof['toolchain']['z3']}",
                                    "proved": sum(r["status"] == "proved" for r in proof["rules"]), "stated": len(proof["rules"]), "paths": proof["bytes"].get("paths"), "proof_sha256": sha(files["proof.json"]), "assumptions": proof["limits"]}
    else:
        stations["verification"] = not_run("z3-solver is not installed")
    lap("prove")
    fixture = None
    try:
        import books
        import lives
        known = name in books.BOOKS or name in lives.PROGRAMS
        got = lives.one((name, True, lives.LIVES)) if known else None
    except ImportError:
        got, known = None, True
    if got:
        if got["elf_sha256"] != sha(made.elf):
            raise SystemExit(f"{name}: the replay used other bytes")
        fixture = {"what": f"{lives.LIVES} random lives of {lives.CALLS} calls, the same ones each time", "sha256": {f: sha((ROOT / f).read_bytes()) for f in ("examples/catalog/books.py", "examples/catalog/lives.py")}}
        files["replay.json"] = dump(got)
        stations["replay"] = {"process": "completed", "fact": "failed" if got["different"] else "checked_by_author", "what": "after each call the whole account is what a separate Python model says", "reference": "a Python model by the same author, and the LiteSVM test machine. Not Agave, and not a network",
                              "calls": got["calls"], "taken": got["taken"], "refused": got["refused"], "different": len(got["different"]), "reasons_never_seen": got["reasons_in_the_source_not_seen"], "replay_sha256": sha(files["replay.json"])}
        stations["performance"] = {"process": "completed", "fact": "checked_by_author", "what": "compute units of the accepted calls in the same local run. No comparison with another program", "compute_units": got["compute_units"]}
    else:
        why = "solders is not installed" if known else "this example has no separate model in examples/catalog yet"
        stations["replay"], stations["performance"] = not_run(why), not_run(why)
    lap("replay")
    if proof:
        files["passport.json"] = dump(make_passport(source, made.elf, files["proof.json"]))
        stations["passport"] = {"process": "completed", "fact": "checked_by_author", "what": "a list of which files belong together. Not a proof by itself", "schema": "crust/proof-passport/draft-1", "passport_sha256": sha(files["passport.json"])}
    else:
        stations["passport"] = not_run("there is no proof to name")
    stations["review"] = {"process": "not_started", "fact": "not_run", "why": "nobody else has repeated these exact bytes and sent a result yet", "receipts": []}
    manifest = {
        "schema": SCHEMA, "program": name, "title": row["title"], "summary": row["summary"], "group": row["group"], "label": "LOCAL, TEST ONLY, NOT AUDITED",
        "inputs": {
            "source": {"path": row["source_path"], "sha256": sha(source), "bytes": len(source), "license": "Apache-2.0", "revision": json.loads(CATALOG.read_text())["evidence_revision"]},
            "properties": properties,
            "toolchain": {f: sha((ROOT / f).read_bytes()) for f in ("compiler/program.py", "compiler/program_sbpf.py", "verify/program.py", "verify/proof_passport.py")},
            "fixture": fixture,
        },
        "stations": {s: stations[s] for s in STATIONS},
        "not_covered": NOT_COVERED,
        "provenance": {"made_by": AUTHOR, "with": "tools/factory.py", "network_used": False, "files": {n: {"sha256": sha(raw), "bytes": len(raw)} for n, raw in files.items()}},
    }
    complain(manifest)
    files["manifest.json"] = dump(manifest)
    files["measured.json"] = dump({"about": "one run on one machine. Times differ everywhere, so the manifest does not name this file", "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores", "python": platform.python_version(), "seconds": seconds})
    return files


def complain(m):
    """Refuses a manifest whose words say more than its evidence."""
    def no(why):
        raise ValueError(f"{m.get('program')}: {why}")
    if set(m) != {"schema", "program", "title", "summary", "group", "label", "inputs", "stations", "not_covered", "provenance"} or m["schema"] != SCHEMA:
        no("not a factory manifest")
    if not ID.fullmatch(m["program"]) or tuple(m["stations"]) != STATIONS or "NOT AUDITED" not in m["label"] or not m["not_covered"]:
        no("a part is missing")
    at = m["stations"]
    for name, s in at.items():
        if s.get("process") not in PROCESS or s.get("fact") not in FACTS:
            no(f"{name}: unknown state")
        if s["fact"] in KNOWN and s["process"] != "completed":
            no(f"{name}: nothing finished, so nothing is known")
        if s["fact"] not in KNOWN and s["fact"] != "failed" and not s.get("why"):
            no(f"{name}: say why")
        if s["fact"] == "repeated_by_someone_else" and name != "review":
            no(f"{name}: only the review can say that")
    proof, replay, files = at["verification"], at["replay"], m["provenance"]["files"]
    rules = m["inputs"]["properties"]
    if proof["fact"] in KNOWN and not (rules and proof["proved"] == proof["stated"] == len(rules) and all(r["result"] == "proved" for r in rules)):
        no("a rule is not proved")
    if replay["fact"] in KNOWN and not (replay["calls"] and replay["different"] == 0 and replay["taken"] + replay["refused"] == replay["calls"]):
        no("the replay has a difference, or did not run")
    if at["passport"]["fact"] in KNOWN and proof["fact"] not in KNOWN:
        no("a passport without a proof")
    for station, key, file in (("build", "elf_sha256", "program.so"), ("verification", "proof_sha256", "proof.json"), ("replay", "replay_sha256", "replay.json"), ("passport", "passport_sha256", "passport.json")):
        if at[station]["fact"] in KNOWN and (not HEX.fullmatch(at[station].get(key, "")) or files.get(file, {}).get("sha256") != at[station][key]):
            no(f"{station}: another file")
    if files.get("program.crust", {}).get("sha256") != m["inputs"]["source"]["sha256"]:
        no("another source")
    review = at["review"]
    for r in review.get("receipts", ()):
        if set(r) != {"by", "where", "elf_sha256", "url", "accepted_by"} or r["elf_sha256"] != at["build"]["elf_sha256"]:
            no("a review of other bytes")
        if r["by"].lower() in (m["provenance"]["made_by"].lower(), "claude") or not r["accepted_by"] or r["accepted_by"].lower() == r["by"].lower():
            no("nobody can review their own work, or accept their own review")
    if (review["fact"] == "repeated_by_someone_else") != bool(review.get("receipts")):
        no("a review needs a receipt")


LINES = json.loads((ROOT / "docs/factory-lines.json").read_text())


def index(manifests):
    """What the page needs for its list, and the hash of each manifest."""
    return {
        "schema": "crust/factory-index/draft-1", "label": "PREVIEW. Recorded results. Nothing on this page runs a program",
        "revision": json.loads(CATALOG.read_text())["evidence_revision"], "lines": LINES["lines"],
        "programs": [{"id": n, "title": m["title"], "summary": m["summary"], "group": m["group"], "manifest_sha256": sha(dump(m)), "facts": {s: m["stations"][s]["fact"] for s in STATIONS}} for n, m in manifests.items()],
    }


def write(names):
    SITE.mkdir(exist_ok=True)
    old = {n: json.loads((SITE / f"{n}.json").read_text()) for n in rows() if (SITE / f"{n}.json").is_file()}
    with multiprocessing.get_context("spawn").Pool(3) as pool:
        for name, files in zip(names, pool.imap(line, names), strict=True):
            fresh = json.loads(files["manifest.json"])
            if any(fresh["stations"][s]["fact"] == "not_run" and "installed" in fresh["stations"][s]["why"] for s in STATIONS):
                raise SystemExit("install z3-solver and solders first")
            # An accepted review stays only if it is about exactly these bytes.
            kept = old.get(name, {}).get("stations", {}).get("review", {})
            if kept.get("receipts") and all(r["elf_sha256"] == fresh["stations"]["build"]["elf_sha256"] for r in kept["receipts"]):
                fresh["stations"]["review"] = kept
            complain(fresh)
            (SITE / f"{name}.json").write_bytes(dump(fresh))
            (SITE / f"{name}.crust.txt").write_bytes(files["program.crust"])
            print(name, {s: fresh["stations"][s]["fact"] for s in ("verification", "replay")}, json.loads(files["measured.json"])["seconds"], flush=True)
    relist()


# A test compiles the source again without the optimizer and compares the hash.
OTHER_VERSIONS = ({"program": "agent_budget", "by": "TANGJIE-0212", "where": "Apple M1 Pro, macOS 27.3, on 2026-12-23", "what": "9 of 9 rules proved again, three times, with the same bytes.",
                   "elf_bytes": 1744, "elf_sha256": "2afa17716abdbae65e11837737a7a600998a3e5eb9177a9b37d283e5fcdcb02a", "url": "https://github.com/Solizardking/Crust/issues/243#issuecomment-8012497128"},)


def coverage(manifests):
    """Who checked what, one row for each program. A reviewer has a row only with an accepted receipt."""
    revision = json.loads(CATALOG.read_text())["evidence_revision"]
    repeated = sum(m["stations"]["review"]["fact"] == "repeated_by_someone_else" for m in manifests.values())
    out = ["# Who checked which program", "", "Written by `python3 tools/factory.py list`. Do not edit it.", "",
           f"Revision of the sources: `{revision}`. The author ran all of it on one Linux x86-64 machine. **These exact files repeated by somebody else: {repeated} of {len(manifests)}.** No program was audited.", "",
           "A result of somebody else gets in only after a maintainer accepted its receipt. A receipt that does not match stays visible in the discussion where it was sent, and is not counted here.", "",
           "| Program | Bytes of the program | Rules proved on them | Calls beside a second model | Repeated by |", "|---|---|---|---|---|"]
    for name, m in manifests.items():
        at = m["stations"]
        replay = f"{at['replay']['calls']:,}, {at['replay']['different']} different" if at["replay"]["fact"] == "checked_by_author" else "not run: no second model"
        by = "; ".join(f"[{r['by']}]({r['url']}), {r['where']}" for r in at["review"]["receipts"]) or "nobody yet"
        out.append(f"| `{name}` | `{at['build']['elf_sha256'][:16]}` | {at['verification']['proved']} of {at['verification']['stated']} | {replay} | {by} |")
    out += ["", "## Repeated in another version", "",
            "The table is about the small version of each program, which the optimizer makes. This is about the plain version of the same source:", ""]
    for r in OTHER_VERSIONS:
        out.append(f"- **`{r['program']}`, by [{r['by']}]({r['url']})**, {r['where']}: {r['what']} The program had {r['elf_bytes']:,} bytes, sha256 `{r['elf_sha256']}`. Today's compiler still makes exactly those when the optimizer is off.")
    return ("\n".join(out) + "\n").encode()


def relist():
    manifests = {n: json.loads((SITE / f"{n}.json").read_text()) for n in rows()}
    (ROOT / "site/factory.json").write_bytes(dump(index(manifests)))
    (ROOT / "docs/factory-coverage.md").write_bytes(coverage(manifests))


def verify():
    """Reads only. Raises if the page would show something that the files do not say."""
    listed, manifests = rows(), {}
    for name, row in listed.items():
        raw = (SITE / f"{name}.json").read_bytes()
        m = manifests[name] = json.loads(raw)
        complain(m)
        source = (ROOT / row["source_path"]).read_bytes()
        if raw != dump(m) or m["program"] != name or (SITE / f"{name}.crust.txt").read_bytes() != source or sha(source) != m["inputs"]["source"]["sha256"]:
            raise ValueError(f"{name}: the source is not the one in the manifest")
        if m["stations"]["build"]["elf_sha256"] != row["elf_sha256"] or m["stations"]["build"]["elf_bytes"] != row["elf_bytes"] or m["stations"]["verification"]["stated"] != row.get("reported_byte_rules", m["stations"]["verification"]["stated"]):
            raise ValueError(f"{name}: the catalog says something else")
        for file, digest in m["inputs"]["toolchain"].items() | (m["inputs"]["fixture"] or {"sha256": {}})["sha256"].items():
            if sha((ROOT / file).read_bytes()) != digest:
                raise ValueError(f"{name}: {file} has changed since. Run: python3 tools/factory.py write")
    if {p.name.split(".")[0] for p in SITE.iterdir()} != set(listed) or (ROOT / "site/factory.json").read_bytes() != dump(index(manifests)):
        raise ValueError("site/factory.json is not the list of these manifests")
    if (ROOT / "docs/factory-coverage.md").read_bytes() != coverage(manifests):
        raise ValueError("docs/factory-coverage.md is not the table of these manifests")
    return manifests


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = p.add_subparsers(dest="does", required=True)
    make = does.add_parser("make")
    make.add_argument("program", choices=sorted(rows()))
    make.add_argument("out", type=Path)
    does.add_parser("check").add_argument("out", type=Path)
    does.add_parser("write").add_argument("only", nargs="*")
    does.add_parser("list")
    does.add_parser("verify")
    args = p.parse_args()
    if args.does == "make":
        args.out.mkdir(parents=True)          # a folder that exists is an error, so nothing is overwritten
        for name, raw in line(args.program).items():
            (args.out / name).write_bytes(raw)
        made = json.loads((args.out / "manifest.json").read_text())
        show(made)
        kept = json.loads((SITE / f"{args.program}.json").read_text())
        kept["stations"]["review"] = made["stations"]["review"]
        print("The same as the recorded one." if kept == made else "DIFFERENT from the recorded one in site/factory-runs/. Another version of Z3 or solders can be the reason.")
    elif args.does == "check":
        name = json.loads((args.out / "manifest.json").read_text())["program"]
        if name not in rows():
            raise SystemExit("unknown program")
        new = line(name)
        wrong = sorted(n for n in new.keys() | {f.name for f in args.out.iterdir()} if n != "measured.json" and ((args.out / n).read_bytes() if (args.out / n).is_file() else None) != new.get(n))
        if wrong:
            raise SystemExit("DIFFERENT: " + ", ".join(wrong))
        print("All files are the same. If you also made the first ones, this is a repeat and not a review.")
    elif args.does == "write":
        if set(args.only) - set(rows()):
            raise SystemExit("unknown program")
        write(args.only or list(rows()))
    elif args.does == "list":
        relist()
    else:
        print(f"{len(verify())} manifests match their sources, tools and the catalog. Nothing was run again.")


def show(m):
    for name, s in m["stations"].items():
        more = {"build": lambda: f"{s['elf_bytes']} bytes, {s['elf_sha256']}", "verification": lambda: f"{s['proved']} of {s['stated']} rules, {s['checker']}", "replay": lambda: f"{s['calls']} calls, {s['different']} different",
                "performance": lambda: ", ".join(f"{k} {v['middle']} CU" for k, v in s["compute_units"].items()), "passport": lambda: s["passport_sha256"]}
        print(f"{name:13} {s['fact']:18} {more[name]() if s['fact'] in KNOWN and name in more else s.get('why', '')}")


if __name__ == "__main__":
    main()
