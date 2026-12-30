"""Checks manifest.json: which claim about M0 to M14 rests on which file, and what is reported, missing or not run.

It only reads files. It runs no milestone, market or network code.

    python3 research/percolator-oracle/m15/manifest.py            # check
    python3 research/percolator-oracle/m15/manifest.py --write    # record the files again after a reviewed change
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORACLE = HERE.parent
STATUSES = {"reproduced", "reported", "missing", "failed", "not_run"}


def files(oracle):
    """Every file of M0 to M14, with its size and SHA-256."""
    paths = sorted(p.relative_to(oracle).as_posix() for p in oracle.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return {path: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for path in paths if not path.startswith(("m15/", "m17/", "m18/", "m19/", "m20/", "m21/", "m22/", "m23/", "m24/", "m25/", "m26/", "m27/", "m28/")) for raw in [(oracle / path).read_bytes()]}


def look_up(value, path):
    for step in path:
        value = value[step]
    return value


def problems(manifest, oracle):
    """What is wrong with the manifest, as a list. Empty means that every link holds."""
    found, now, recorded = [], files(oracle), manifest["files"]
    for path in sorted({*now, *recorded}):
        if now.get(path) != recorded.get(path):
            found.append(f"{path}: " + ("not in the manifest" if path not in recorded else "no such file" if path not in now else "other contents"))
    names = [claim["id"] for claim in manifest["claims"]]
    found += [f"{name}: listed twice" for name in sorted({n for n in names if names.count(n) > 1})]
    for claim in manifest["claims"]:
        name, status = claim["id"], claim["status"]
        if status not in STATUSES:
            found.append(f"{name}: status {status}")
        if not claim.get("how"):
            found.append(f"{name}: does not say how it is known")
        if status == "reproduced" and not claim["evidence"]:
            found.append(f"{name}: no evidence file")
        found += [f"{name}: {path} is not in the manifest" for path in claim["evidence"] if path not in recorded]
        for path, keys, expected in claim.get("values", []):
            try:
                value = look_up(json.loads((oracle / path).read_text(encoding="utf-8")), keys)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
                found.append(f"{name}: cannot read {keys} in {path}: {error!r}")
                continue
            if type(value) is not type(expected) or value != expected:
                found.append(f"{name}: {path} says {value!r}, not {expected!r}")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write, target = parser.parse_args().write, HERE / "manifest.json"
    manifest = json.loads(target.read_text(encoding="utf-8"))
    if write:
        manifest["files"] = files(ORACLE)
        target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    wrong = problems(manifest, ORACLE)
    count = {status: sum(c["status"] == status for c in manifest["claims"]) for status in sorted(STATUSES)}
    print("\n".join(wrong) or f"{len(manifest['files'])} files and {len(manifest['claims'])} claims hold: {count}")
    raise SystemExit(bool(wrong))


if __name__ == "__main__":
    main()
