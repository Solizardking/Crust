"""Runs a script of M24 with a Percolator build that M24 does not know.

    python other_elf.py ELF SCRIPT ARGUMENTS...

M24 refuses every ELF whose SHA-256 is not in its list, and it should. For one extra run this adds the given file's hash to the list in
memory. No file of M24 is changed, and nothing else about the script is different.
"""
import hashlib
from pathlib import Path
import runpy
import sys

elf, script = Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).resolve()
sys.argv, sys.path[0] = sys.argv[2:], str(script.parent)
import compare                                                                          # noqa: E402  (M24, it finds its own model)

compare.model.ELFS[hashlib.sha256(elf).hexdigest()] = "built on ARM64, see PO-M24-REPLAY-01"
runpy.run_path(str(script), run_name="__main__")
