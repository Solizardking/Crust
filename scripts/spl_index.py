"""Build a source index offline from public GitHub API responses."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "264ca72de06b0c2b45c0b15d298000fe3f82db2e"


def build(tree, repos):
    if tree["truncated"] or tree["sha"] != ARCHIVE or not repos:
        raise ValueError("incomplete or unexpected snapshot")
    paths = [r["path"] for r in tree["tree"]]
    names = sorted(r["name"] for r in repos)
    if len(set(names)) != len(names) or any(
        r["owner"]["login"] != "solana-program" or r["private"]
        or not re.fullmatch(r"[a-zA-Z0-9._-]+", r["name"]) for r in repos
    ):
        raise ValueError("invalid repository list")
    return dict(archive=ARCHIVE, directories=sorted(
        r["path"] for r in tree["tree"] if r["type"] == "tree" and "/" not in r["path"]),
        manifests=sorted(p for p in paths if p.endswith("Cargo.toml")),
        repositories=names, identities=[
            dict(name=p["name"], address=p["program_id"], source=p["address_stated_in"])
            for p in json.loads((ROOT/"research/solana-usage/programs.json").read_text())["programs"]
        ])


if __name__ == "__main__":
    tree, *pages = [json.loads(Path(arg).read_text()) for arg in sys.argv[1:]]
    print(json.dumps(build(tree, [r for page in pages for r in page]), indent=2))
