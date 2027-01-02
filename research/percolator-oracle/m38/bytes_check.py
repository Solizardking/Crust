"""Compiles M35 and M38, lets the checkers of other authors look again, and then tries to break the proof.

    python bytes_check.py > NEW.json

Every mistake below changes one byte of the program, or one statement about it. Each time Lean has to refuse. If it did not, the proof would say nothing about these bytes.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = [f"Crust.Bytes.{n}" for n in ("decoded", "program_is", "paid_exactly", "refused_changes_nothing", "calls_are_the_model", "never_more", "nobody_gains_together", "sample_is_paid")]
AXIOMS = ["propext", "Classical.choice", "Quot.sound"]
TEXT, COUNT = 120, 56                             # where the instructions start in the file, and how many there are
BITS = (                                          # what one changed bit of the file does, where it is, and the bit
    ("a loss takes one less to round up", TEXT + 8 * 38 + 4, 1),
    ("the sum goes to the wrong place", TEXT + 8 * 34 + 2, 8),
    ("adding became subtracting", TEXT + 8 * 32, 16),
    ("a check jumps one too far", TEXT + 8 * 10 + 2, 1),
    ("the last error has another number", TEXT + 8 * 54 + 4, 1),
)
WORDS = {                                         # a statement, and a wrong one instead
    "a loss is rounded toward zero": ("(size.toNat : Int) * (y.toNat - x.toNat) / 1000000\n", "((size.toNat : Int) * (y.toNat - x.toNat)).tdiv 1000000\n"),
    "the account may belong to somebody else": ("word m 48 = word m 10392 ∧ ", ""),
    "the account does not have to sign": ("read m (BASE + 8) 4 = 66047 ∧ word m 88", "read m (BASE + 8) 4 = 65791 ∧ word m 88"),
    "size may be zero": ("Prop := 0 < size.toNat", "Prop := 0 ≤ size.toNat"),
    "size may be one more": ("size.toNat ≤ 1000000000 ∧ x", "size.toNat ≤ 1000000001 ∧ x"),
    "a debt is allowed": ("if had < loss then .error 2 else ", ""),
    "a call loses nothing to rounding": ("+ 999999 * ms.length := by", "+ 999998 * ms.length := by"),
    "more longs than shorts": ("(even : sum (fun s => s.side * s.size.toNat) all = 0)", "(even : sum (fun s => s.side * s.size.toNat) all = 1)"),
}


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else Path(data).read_bytes()).hexdigest()


def call(folder, *args, cwd=None):
    return subprocess.run(args, cwd=cwd or folder, env={**os.environ, "LEAN_PATH": str(folder)}, capture_output=True, text=True, timeout=600)


def lean(folder, where, name):
    """-M keeps a proof that runs away from taking all the memory."""
    return call(folder, "lean", "-j", "1", "-M", "3000", "-DwarningAsError=true", "-o", f"{folder}/{name}.olean", f"{name}.lean", cwd=where)


def first_error(source, said):
    """In which theorem or definition the first error is."""
    line = re.search(r"\.lean:(\d+):\d+: error", said)
    return next(reversed(re.findall(r"^(?:theorem|def) (\w+)", "\n".join(source.split("\n")[:int(line[1])]), re.M)), None) if line else None


def crust():
    """Crust's own checker compares the same file with its source. Another way, another tool (Z3), and another model of sBPF."""
    sys.path[:0] = [str(HERE.parents[2]), str(HERE.parents[2] / "sdk/python")]
    try:
        from compiler.program_sbpf import compile_program
        from verify.program import prove_program
    except ImportError as why:
        return {"status": "not_run", "why": f"{why.name} is not installed"}
    source = (HERE / "settle_price.crust").read_text()
    build = compile_program(source)
    if build.elf != (HERE / "settle_price.so").read_bytes():
        raise SystemExit("the compiler makes another file from settle_price.crust")
    done = prove_program(source, build)
    return {"status": done["status"], "what": "the bytes do what the source says", "paths": done["bytes"]["paths"], "toolchain": done["toolchain"]}


def main():
    source, image = (HERE / "Bytes.lean").read_text(), (HERE / "settle_price.so").read_bytes()
    written = bytes(int(x) for x in re.search(r"def elf : List UInt8 := \[(.*?)\]", source, re.S)[1].replace("\n", "").split(","))
    if written != image:
        raise SystemExit("the bytes in Bytes.lean are not settle_price.so")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for where, name in ((HERE.parent / "m35", "Schedules"), (HERE, "Bytes")):
            done = lean(folder, where, name)
            if done.returncode:
                raise SystemExit(done.stdout + done.stderr)
        used = dict(re.findall(r"'([\w.]+)' depends on axioms: \[([^\]]*)\]", done.stdout))
        if set(used) != set(NAMES) or any(set(a.split(", ")) - set(AXIOMS) for a in used.values()):
            raise SystemExit(done.stdout)
        out = {"lean": {"status": "accepted", "version": call(folder, "lean", "--version").stdout.strip(), "axioms": sorted({a for v in used.values() for a in v.split(", ")})}}
        data = folder / "proof.ndjson"
        if shutil.which("leanexport"):
            data.write_text(call(folder, "leanexport", "Bytes", "--", *NAMES).stdout)
        (folder / "nanoda.json").write_text(json.dumps({"export_file_path": str(data), "use_stdin": False, "permitted_axioms": AXIOMS, "unpermitted_axiom_hard_error": True, "nat_extension": True, "string_extension": True, "print_success_message": True}))
        for tool, args in (("nanoda_bin", ["nanoda.json"]), ("con-ron", [str(data)]), ("leanchecker", ["Bytes"])):
            if not shutil.which(tool) or (tool != "leanchecker" and not data.exists()):
                out[tool] = {"status": "not_run", "why": "not installed"}
                continue
            done = call(folder, tool, *args)
            count = re.search(r"(?:Checked|accepted) (\d+) declarations", done.stdout + done.stderr)
            out[tool] = {"status": "accepted" if done.returncode == 0 and (tool == "leanchecker" or count) else "REFUSED", **({"declarations": int(count[1])} if count else {})}

        changed = {}
        for what, at, bit in BITS:
            new = bytearray(written)
            new[at] ^= bit
            changed[what] = ("bytes", bytes(new))
        for what, (old, new) in WORDS.items():
            if source.count(old) != 1:
                raise SystemExit(f"{what}: the text is there {source.count(old)} times")
            changed[what] = ("words", source.replace(old, new))

        def broken(item):
            n, (what, (kind, new)) = item
            if kind == "bytes":
                a, b = source.index("[", source.index("def elf")), source.index("]", source.index("def elf"))
                new = source[:a + 1] + ", ".join(map(str, new)) + source[b:]
            place = folder / f"try{n}"
            place.mkdir()
            (place / "Bytes.lean").write_text(new)
            done = call(folder, "lean", "-j", "1", "-M", "3000", "-DmaxErrors=1", "Bytes.lean", cwd=place)
            return what, kind, first_error(new, done.stdout) if done.returncode else "ACCEPTED"
        with ThreadPoolExecutor(3) as pool:
            tried = list(pool.map(broken, enumerate(changed.items())))
    return {"schema": "crust/percolator-oracle-m38-bytes/v1", "program": {"file": "settle_price.so", "sha256": sha(image), "bytes": len(image), "instructions": COUNT, "source": "settle_price.crust", "source_sha256": sha(HERE / "settle_price.crust")},
            "sha256": {f"{where.name}/{name}.lean": sha(where / f"{name}.lean") for where, name in ((HERE.parent / "m35", "Schedules"), (HERE, "Bytes"))}, "theorems": NAMES, "checkers": out, "crust's own checker": crust(),
            "mistakes, and where the proof fails": {what: where for what, _, where in tried}, "accepted although wrong": sum(where == "ACCEPTED" for _, _, where in tried)}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
