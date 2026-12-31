"""Rebuild MANIFEST.json, SHA256SUMS and the pin in evidence.py from the files here. Same files, same bytes.

    python3 build_manifest.py            check that they are up to date
    python3 build_manifest.py --write    write them

Run --write only for a reviewed evidence change. The pin catches a changed file. It is not a signature: whoever can
edit this folder can also run this script, so the release still needs a signature from its owner.
"""
import json
from pathlib import Path
import re
import sys

import evidence

ROOT = Path(__file__).resolve().parent
PIN = re.compile(r'^MANIFEST_PIN = "[^"]*"$', re.M)


def outputs() -> dict[str, bytes]:
    files = {}
    for p in sorted(ROOT.glob("evidence/**/*")):
        if p.is_symlink():
            raise SystemExit(f"{p.relative_to(ROOT)} is a link")
        if p.is_file():
            raw = p.read_bytes()
            files[p.relative_to(ROOT).as_posix()] = {"bytes": len(raw), "sha256": evidence.digest(raw)}
    manifest = evidence.canonical({**json.loads((ROOT / "catalog.json").read_text()), "files": files})
    code = PIN.sub(f'MANIFEST_PIN = "{evidence.digest(manifest)}"', (ROOT / "evidence.py").read_text())
    out = {"MANIFEST.json": manifest, "evidence.py": code.encode()}
    sums = {}
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT).as_posix()
        if p.is_file() and rel != "SHA256SUMS" and "__pycache__" not in rel:
            sums[rel] = evidence.digest(out.get(rel) or p.read_bytes())
    sums["MANIFEST.json"] = evidence.digest(manifest)
    out["SHA256SUMS"] = "".join(f"{sums[k]}  {k}\n" for k in sorted(sums)).encode()
    return out


def main() -> int:
    stale = [n for n, raw in outputs().items() if not (ROOT / n).is_file() or (ROOT / n).read_bytes() != raw]
    if "--write" in sys.argv[1:]:
        for name in stale:
            (ROOT / name).write_bytes(outputs()[name])
        stale = []
    print("up to date" if not stale else "out of date: " + ", ".join(stale))
    return 1 if stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
