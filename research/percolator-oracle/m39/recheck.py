"""Checks a published milestone again from nothing: a new clone of one exact commit, its hashes, its proof and its program.

    python recheck.py COMMIT FOLDER --by NAME --role author|reviewer > record.json
    python recheck.py cfd44f4648487f89440eb40b21bde66380361afc m38 --by NAME --role reviewer > record.json

It takes the files from that commit only. Two things come from the folder of this script: `reference.py`, which says what the program should answer, and the ordinary calls below.
A tool that is not installed is written down as not installed. Nothing in the record says "independent": the role is what the person running it claims, and a maintainer has to look at it.
"""
import argparse
import hashlib
import json
import os
import platform
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from collections import Counter
from importlib import metadata
from pathlib import Path

from reference import as_signed, settle

REPOSITORY = "https://github.com/Solizardking/Crust"
PLACE = "research/percolator-oracle"
PROGRAMS = {"m38": ("settle_price.so", 10**6), "m39": ("settle_wide.so", 10**21)}
CALLS, SEED = 3000, 20270102


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(tree, *asked):
    return subprocess.run(["git", "-C", str(tree), *asked], check=True, capture_output=True, text=True).stdout.strip()


def objects(tree, commit, folder):
    """Every file of the folder is the one that the commit names, and is in SHA256SUMS."""
    if git(tree, "rev-parse", "HEAD") != commit or git(tree, "status", "--porcelain"):
        raise SystemExit("this is not the commit")
    place = f"{PLACE}/{folder}"
    rows = [line.split(None, 3) for line in git(tree, "ls-tree", "-r", commit, f"{place}/").splitlines()]
    wrong = [path for _, _, blob, path in rows if git(tree, "hash-object", "--no-filters", path) != blob]
    names = {Path(path).name: (tree / path).read_bytes() for _, _, _, path in rows}
    listed = dict(reversed(line.split(None, 1)) for line in names["SHA256SUMS"].decode().splitlines())
    listed = {name.lstrip("*"): value for name, value in listed.items()}
    if wrong or set(listed) != set(names) - {"SHA256SUMS"} or any(sha(names[n]) != s for n, s in listed.items()):
        raise SystemExit(f"the files are not the published ones: {wrong or 'SHA256SUMS'}")
    return {"commit": commit, "git tree of the folder": git(tree, "rev-parse", f"{commit}:{place}"), "files that are the objects of the commit": len(rows), "files that are as SHA256SUMS says": len(listed), "sha256 of SHA256SUMS": sha(names["SHA256SUMS"])}


def version(tool, asked=None, line=""):
    """What the tool calls itself, and the hash of its file. Some of them have no way to ask. They all come with the release of Lean 4.36.0."""
    if not shutil.which(tool):
        return "not installed"
    said = subprocess.run([tool, asked], capture_output=True, text=True).stdout.splitlines() if asked else []
    return {"says": next((s.strip() for s in said if s.startswith(line)), None), "sha256": sha(Path(shutil.which(tool)).resolve().read_bytes())}


def same_platform(text):
    """Lean's version line has the name of the platform in it. Nothing else may differ."""
    return re.sub(r"(Lean \(version [\d.]+, )[^,]+", r"\1PLATFORM", text)


def package(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not installed"


def made_again(where, script, receipt):
    """Runs a script of the milestone, and compares what it prints with the receipt that was published."""
    begin = time.monotonic()
    done = subprocess.run([sys.executable, script], cwd=where, capture_output=True, text=True, timeout=1200)
    if done.returncode:
        return {"result": "STOPPED", "why": (done.stderr or done.stdout)[-300:]}
    mine, theirs = json.loads(done.stdout), json.loads((where / receipt).read_text())
    other = {}
    for key in sorted(set(mine) | set(theirs)):
        if mine.get(key) != theirs.get(key):
            other[key] = {"here": mine.get(key), "published": theirs.get(key)}
    result = "THE SAME" if not other else "THE SAME, except the platform in Lean's version" if json.loads(same_platform(done.stdout)) == json.loads(same_platform((where / receipt).read_text())) else "NOT THE SAME"
    return {"result": result, **({"what differs": other} if other else {}), "sha256 made here": sha(done.stdout.encode()), "sha256 published": sha((where / receipt).read_bytes()),
            "seconds": round(time.monotonic() - begin, 1), "checkers": {k: v["status"] for k, v in mine.get("checkers", {}).items()} or None}


def ordinary(image, divisor):
    """Ordinary calls with numbers that the program takes, in a virtual machine in this process. What should come out is in reference.py."""
    try:
        from solders.account import Account
        from solders.instruction import AccountMeta, Instruction
        from solders.keypair import Keypair
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        from solders.transaction import Transaction
    except ImportError:
        return {"result": "NOT RUN", "why": "solders is not installed"}
    vm, payer, leg, program = LiteSVM(), Keypair.from_seed(bytes([11] * 32)), Keypair.from_seed(bytes([12] * 32)), Pubkey(bytes([13] * 32))
    vm.airdrop(payer.pubkey(), 10**12)
    vm.add_program(program, image)
    rng, units, same, wrong = random.Random(SEED), Counter(), 0, []
    for _ in range(CALLS):
        if divisor == 10**6:                       # M38: it adds to what the position had, and has limits
            size, x, y, had = rng.randint(1, 10**9), rng.randint(0, 10**9), rng.randint(0, 10**9), rng.randint(10**12, 2 * 10**12)
            words, want = (had, size, x, y), had + settle(size, x, y, divisor)
        else:
            size, x, y = (rng.getrandbits(64) for _ in range(3))
            words, want = (size, x, y), settle(size, x, y, divisor)
        vm.set_account(leg.pubkey(), Account(10**9, bytes(8), program))
        vm.expire_blockhash()
        done = vm.send_transaction(Transaction.new_signed_with_payer([Instruction(program, struct.pack(f"<{len(words)}Q", *words), [AccountMeta(leg.pubkey(), True, True)])], payer.pubkey(), [payer, leg], vm.latest_blockhash()))
        got = int.from_bytes(bytes(vm.get_account(leg.pubkey()).data), "little")
        got = got if divisor == 10**6 else as_signed(got)
        good = hasattr(done, "compute_units_consumed") and got == want
        same, wrong = same + good, wrong if good else wrong + [words]
        if good:
            units[done.compute_units_consumed()] += 1
    return {"result": "THE SAME" if same == CALLS else "NOT THE SAME", "calls": CALLS, "equal to the reference": same, **({"first that differs": wrong[0]} if wrong else {}), "compute units, and how often": dict(sorted(units.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commit")
    parser.add_argument("folder", choices=PROGRAMS)
    parser.add_argument("--by", required=True, help="a name that may be published")
    parser.add_argument("--role", required=True, choices=("author", "reviewer"))
    parser.add_argument("--repository", default=REPOSITORY)
    asked = parser.parse_args()
    if len(asked.commit) != 40:
        raise SystemExit("name the whole commit, with its 40 digits and letters")
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tree:
        tree = Path(tree)
        git(tree, "init", "-q")
        git(tree, "fetch", "-q", "--depth", "1", asked.repository, asked.commit)
        git(tree, "-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
        found = objects(tree, asked.commit, asked.folder)
        where, (name, divisor) = tree / PLACE / asked.folder, PROGRAMS[asked.folder]
        image = (where / name).read_bytes()
        proof = made_again(where, "bytes_check.py", "bytes.json")
        replay = made_again(where, "vm.py", "vm.json")
        calls = ordinary(image, divisor)
        changed = git(tree, "status", "--porcelain")
    record = {"schema": "crust/percolator-oracle-recheck/v1", "milestone": asked.folder, "by": asked.by, "role, as claimed": asked.role,
              "counts as independent": "no: the same author" if asked.role == "author" else "not yet: a maintainer has to look at it",
              "repository": asked.repository, "clone": "new and empty before", "files changed by the checks": changed or "none",
              "where": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version(), "lean": version("lean", "--version"), "nanoda": version("nanoda_bin", "--help", "nanoda_bin"), "con-ron": version("con-ron"), "leanchecker": version("leanchecker"),
                        "leanexport": version("leanexport"), "z3-solver": package("z3-solver"), "solders": package("solders")},
              "files": found, "program": {"file": name, "sha256": sha(image), "bytes": len(image)}, "proof": proof, "replay": replay, "ordinary calls against reference.py": calls,
              "sha256 of the tools used": {f: sha((Path(__file__).resolve().parent / f).read_bytes()) for f in ("recheck.py", "reference.py")}}
    print(json.dumps(record, indent=1))


if __name__ == "__main__":
    main()
