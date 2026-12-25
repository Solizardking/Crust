"""Extract selected bin/ entries from an LLVM release .tar.xz (stdlib only)."""
import sys
import tarfile
from pathlib import Path

archive, prefix, dest, *tools = sys.argv[1:]
want = {f"{prefix}/bin/{t}" for t in tools}
found = set()
with tarfile.open(archive, "r|xz") as tf:
    for m in tf:
        if m.name in want and m.isfile():
            m.name = "bin/" + m.name.rsplit("/", 1)[1]
            tf.extract(m, dest, filter="tar")
            found.add(m.name)
missing = sorted({"bin/" + t for t in tools} - found)
if missing:
    sys.exit(f"missing from archive: {missing}")
for t in tools:
    p = Path(dest) / "bin" / t
    p.chmod(0o755)
print("extracted", len(found), "tools")
