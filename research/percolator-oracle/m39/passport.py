"""A proof passport that names everything its claim rests on: an extension of `crust/proof-passport/draft-1`.

    python passport.py write COMMIT FOLDER FILE    for a milestone folder of that published commit, m38 or m39
    python passport.py check FILE                  reads the same files out of that commit again and compares

Everything comes out of the named commit with Git. No file of this checkout is used, nothing is fetched and nothing from the commit is run. So a passport says which claim, which bytes and which
recorded results belong together. It proves nothing itself: `recheck.py` runs the proof again. The fields of draft-1 keep their names and meaning, and the new ones are in `passport.schema.json`.
The ID of a passport is the SHA-256 of its file. A file is never written over, so an ID never means something else later.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPOSITORY, PLACE = "https://github.com/Solizardking/Crust", "research/percolator-oracle"
MILESTONES = {"m38": ("settle_price", "Bytes.lean"), "m39": ("settle_wide", "Wide.lean")}
NOT_COVERED = ["Percolator's own program, or any upstream Rust", "funding", "a position that stays in the account between calls", "fees, liquidations and losses larger than the money", "several assets", "who may call", "a market, a price or money"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*asked):
    done = subprocess.run(["git", "-C", str(ROOT), *asked], capture_output=True)
    if done.returncode:
        raise SystemExit(f"this clone does not have it. First: git fetch origin {asked[-1].split(':')[0]}")
    return done.stdout


def statements(lean, names):
    """The exact words of each theorem, from its name to the start of its proof."""
    return [{"name": n, "statement": re.search(rf"^theorem {re.escape(n.rsplit('.', 1)[1])}\b(.*?) :=(?: by)?(?:\n| decide| \(| rfl)", lean, re.M | re.S)[0].rsplit(" :=", 1)[0]} for n in names]


def passport(commit, folder):
    if not re.fullmatch("[0-9a-f]{40}", commit) or folder not in MILESTONES:
        raise SystemExit("name the whole commit, and m38 or m39")
    name, text = MILESTONES[folder]
    read = lambda file: git("show", f"{commit}:{PLACE}/{folder}/{file}")  # noqa: E731
    source, elf, lean, proof, replay = (read(f) for f in (f"{name}.crust", f"{name}.so", text, "bytes.json", "vm.json"))
    said, ran = json.loads(proof), json.loads(replay)
    if (said["program"]["sha256"], said["program"]["source_sha256"], ran["elf_sha256"], said["sha256"][f"{folder}/{text}"]) != (sha(elf), sha(source), sha(elf), sha(lean)):
        raise SystemExit("the receipts of that commit are about other files")
    lean = lean.decode()
    checkers = said["checkers"]
    return {
        "schema": "crust/proof-passport/draft-1", "extension": "crust/proof-passport-source-bound/draft-1", "kind": f"percolator-{folder}",
        "source_sha256": sha(source), "elf_sha256": sha(elf), "elf_bytes": len(elf), "receipt_sha256": sha(proof),
        "recorded_toolchain": {"lean": checkers["lean"]["version"].split("(")[1].split(",")[0].removeprefix("version "), **said["crust's own checker"]["toolchain"]},
        "recorded_network": "NOT RUN", "independent_replay": "not_run", "proof_verified_by_passport": False, "security_review": "NOT AUDITED",
        "scope": "Which source, bytes, theorems and recorded results belong together at one commit. It is no proof, no statement about Percolator's program, and no right to anything.",
        "source": {"repository": REPOSITORY, "commit": commit, "folder": f"{PLACE}/{folder}", "git_tree": git("rev-parse", f"{commit}:{PLACE}/{folder}").decode().strip()},
        "proof_source_sha256": sha(lean.encode()), "theorems": statements(lean, said["theorems"]),
        "assumptions": " ".join(re.search(r"^What has to be believed: (.*?)\n-/", lean, re.M | re.S)[1].split()), "axioms": checkers["lean"]["axioms"],
        "checks_recorded_by_the_author": {**{tool: c["status"] for tool, c in checkers.items()}, "crust_z3": said["crust's own checker"]["status"]},
        "replay_recorded_by_the_author": {"receipt_sha256": sha(replay), "vm": ran["vm"], "calls": ran["calls"], "different": ran["different"]},
        "not_covered": NOT_COVERED,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = parser.add_subparsers(dest="what", required=True)
    write = does.add_parser("write")
    write.add_argument("commit")
    write.add_argument("folder")
    for one in (write, does.add_parser("check")):
        one.add_argument("file", type=Path)
    asked = parser.parse_args()
    if asked.what == "write":
        made = json.dumps(passport(asked.commit, asked.folder), indent=1, ensure_ascii=False) + "\n"
        with open(asked.file, "x", encoding="utf-8") as file:        # never over an older one
            file.write(made)
    data = asked.file.read_bytes()
    card = json.loads(data)
    if card != passport(card["source"]["commit"], card["source"]["folder"].rsplit("/", 1)[1]):
        raise SystemExit("DIFFERENT: that commit has other files, or somebody changed the passport")
    print(f"{sha(data)}\nThe source, the bytes, the theorems and the receipts are those of commit {card['source']['commit']}. Nothing was proved again, and nobody else has checked it.")


if __name__ == "__main__":
    main()
