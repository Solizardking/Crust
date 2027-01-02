"""The second passport of the simulated payment: the first one, and the exact commit whose files make it.

    python source_commit.py write COMMIT FOLDER    writes workbench-passport-2.json into FOLDER
    python source_commit.py check FOLDER           makes the payment again from that commit alone, and compares

The five file hashes in the receipt do not name the compiler, the SDKs or the bank below them. A commit names them all. The
check unpacks that commit into an empty folder and runs its own workbench.py there, so nothing of this checkout is used.
The first passport stays as it was. A commit cannot name itself, so the one named here is older than this file. Another commit
with the same files would make the same payment: the check says that this commit makes it, and not that no other does.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "https://github.com/Solizardking/Crust"
MADE, NAME = ("journal.jsonl", "workbench.json", "workbench-passport.json"), "workbench-passport-2.json"
NOT_VERIFIED = "Everything is made up. No network, no signature and no funds were checked, because there are none. This is no proof of a payment."


class NotChecked(Exception):
    """Something is missing here, so there is no answer. That is no sign of an error in the evidence."""


def git(*asked, **more):
    try:
        return subprocess.run(["git", "-C", str(ROOT), *asked], capture_output=True, **more)
    except FileNotFoundError:
        raise NotChecked("there is no Git here") from None


def passport(folder, commit):
    """The second passport for the files in this folder."""
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("a commit has 40 digits and letters. A branch or a short name can mean something else tomorrow")
    journal, receipt, first = ((folder / f).read_bytes() for f in MADE)
    sha = lambda data: sha256(data).hexdigest()  # noqa: E731
    card = json.loads(first)
    if (card["receipt_sha256"], json.loads(receipt)["journal"]["sha256"]) != (sha(receipt), sha(journal)):
        raise ValueError("the journal, the receipt and the first passport do not belong together")
    return {**card, "journal_sha256": sha(journal), "source": {"repository": REPOSITORY, "commit": commit}, "not_verified": NOT_VERIFIED, "earlier_passport_sha256": sha(first)}


def again(commit, out):
    """Runs the workbench of this commit in a folder that holds this commit and nothing else."""
    if git("cat-file", "-e", f"{commit}^{{commit}}").returncode:
        raise NotChecked(f"this clone does not have the commit. First: git fetch origin {commit}")
    with tempfile.TemporaryDirectory() as tree:
        packed = Path(tree) / "source.tar"
        git("archive", f"--output={packed}", commit, check=True)
        with tarfile.open(packed) as tar:
            tar.extractall(Path(tree) / "source", filter="data")
        packed.unlink()
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        done = subprocess.run([sys.executable, "research/foundry/workbench.py", "run", str(out)], cwd=Path(tree) / "source", env=env, capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise NotChecked(f"the workbench of that commit stopped: {done.stderr[-400:]}")


def check(folder):
    """The names of the files that differ."""
    card = json.loads((folder / NAME).read_bytes())
    commit = card["source"]["commit"]
    if passport(folder, commit) != card:
        return [NAME]
    with tempfile.TemporaryDirectory() as made:
        out = Path(made) / "out"
        again(commit, out)
        if json.loads((out / "workbench.json").read_bytes())["sdk"]["instructions_compared"] == "NOT RUN":
            raise NotChecked("the TypeScript side needs Node 22 or newer")
        return [f for f in MADE if (out / f).read_bytes() != (folder / f).read_bytes()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = parser.add_subparsers(dest="what", required=True)
    write = does.add_parser("write")
    write.add_argument("commit")
    for one in (write, does.add_parser("check")):
        one.add_argument("folder", type=Path)
    asked = parser.parse_args()
    if asked.what == "write":
        with open(asked.folder / NAME, "x") as file:        # never over an older one
            file.write(json.dumps(passport(asked.folder, asked.commit), indent=1) + "\n")
    says = None
    try:
        other = check(asked.folder)
        says = other and f"DIFFERENT: {', '.join(other)}"
    except NotChecked as why:
        says = f"NOT CHECKED: {why}"
    if says:
        if asked.what == "write":                           # no passport without its check
            (asked.folder / NAME).unlink()
        raise SystemExit(says)
    print(f"The same journal, receipt and first passport, made from {json.loads((asked.folder / NAME).read_bytes())['source']['commit']} alone.")


if __name__ == "__main__":
    main()
