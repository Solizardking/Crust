"""Check source inventory and fixture evidence without a wallet or network."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT/path).read_text())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def main():
    index = read("site/spl-index.json")
    for name, count in [("directories", 30), ("manifests", 37), ("repositories", 44)]:
        require(len(index[name]) == len(set(index[name])) == count, name)
    programs = read("research/solana-usage/programs.json")["programs"]
    require(index["identities"] == [
        dict(name=p["name"], address=p["program_id"], source=p["address_stated_in"])
        for p in programs], "identity drift")
    require(len(set(p["program_id"] for p in programs)) == 23, "identity count")
    for directory in ("research/solana-usage", "research/lib-02-solana-spl-types", "research/lib04"):
        subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", directory],
                       cwd=ROOT, check=True)
    fixture = "examples/lib05-metadata/"
    current = json.loads(subprocess.check_output(
        [sys.executable, "-I", "-B", fixture+"replay.py"], cwd=ROOT))
    saved = read(fixture+"receipt.json")
    hashes = [entry["sha256"].pop("compiler") for entry in (saved, current)]
    require(saved == current, "LIB-05 semantic or non-compiler receipt mismatch")
    snapshot = read("research/solana-usage/snapshot_receipt.json")
    print(json.dumps(dict(scope="offline inventory and fixtures only",
        confirmed=snapshot["identities_confirmed"], unconfirmed=snapshot["identities_unconfirmed"],
        public_identities=len(programs), spl_manifests=len(index["manifests"]),
        organization_repos=len(index["repositories"]), lib05_outputs_match=True,
        lib05_original_compiler=hashes[0], lib05_local_compiler=hashes[1],
        lib05_exact_receipt=hashes[0] == hashes[1]), indent=2))


if __name__ == "__main__":
    main()
