"""Verify the exact executable toolchain pinned in toolchain-lock.json."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "scripts/toolchain-lock.json").read_text())


def main():
    lines = []
    failures = []
    for name, expected in LOCK["tools"].items():
        path = shutil.which(name)
        if not path:
            failures.append(f"{name}: executable not found")
            continue
        resolved = Path(path).resolve()
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
        try:
            version = subprocess.check_output([path, "--version"], stderr=subprocess.STDOUT, text=True).splitlines()[0]
        except Exception as exc:
            version = f"version-query-error: {exc}"
        ok = digest == expected["sha256"] and version.startswith(expected["version_prefix"])
        lines.append(f"{name}\t{resolved}\t{version}\tsha256={digest}\t{'PASS' if ok else 'FAIL'}")
        if not ok:
            failures.append(f"{name}: version/hash mismatch")
    text = "\n".join(lines) + "\n"
    (ROOT / "results/toolchain-validation.log").write_text(text, encoding="utf-8")
    print(text, end="")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
