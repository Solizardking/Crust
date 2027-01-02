"""Compiles M35, M36 and M39, lets the checkers of other authors look again, and then tries to break the proof.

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
NAMES = [f"Crust.Wide.{n}" for n in ("decoded", "program_is", "answer_exactly", "signed_is_leans", "settled_exactly", "refused_changes_nothing", "is_the_wide_way", "calls_are_the_model", "never_more", "both_sides", "sample_is_settled")]
BEFORE = ((HERE.parent / "m35", "Schedules"), (HERE.parent / "m36", "Widths"))
AXIOMS = ["propext", "Classical.choice", "Quot.sound"]
TEXT, COUNT = 120, 208                            # where the instructions start in the file, and how many there are
BITS = (                                          # what one changed bit of the file does, where it is, and the bit
    ("the first division is by another number", TEXT + 8 * 67 + 4, 1),
    ("a shift is one bit too short", TEXT + 8 * 68 + 4, 1),
    ("the result goes to the wrong place", TEXT + 8 * 107 + 2, 8),
    ("adding became subtracting", TEXT + 8 * 45, 16),
    ("a loss is taken from another number", TEXT + 8 * 200 + 4, 1),
)
WORDS = {                                         # a statement or a step, and a wrong one instead
    "a loss is rounded toward zero": ("(size.toNat : Int) * (y.toNat - x.toNat) / 1000000000000000000000\n", "((size.toNat : Int) * (y.toNat - x.toNat)).tdiv 1000000000000000000000\n"),
    "a carry is forgotten": ("  let h := (x >>> 32) * (y >>> 32) + v >>> 32 + w >>> 32\n  shared h w u\n\n/-- The same", "  let h := (x >>> 32) * (y >>> 32) + v >>> 32\n  shared h w u\n\n/-- The same"),
    "a divisor ten times as large": ("theorem shared_exactly (h w u : UInt64) (a b c : Nat) (H : h.toNat = a) (W : (low w).toNat = b) (U : (low u).toNat = c) (hb : b < 4294967296) (hc : c < 4294967296) :\n    (shared h w u).toNat = ((a * 4294967296 + b) * 4294967296 + c) / 1000000000000000000000",
                                     "theorem shared_exactly (h w u : UInt64) (a b c : Nat) (H : h.toNat = a) (W : (low w).toNat = b) (U : (low u).toNat = c) (hb : b < 4294967296) (hc : c < 4294967296) :\n    (shared h w u).toNat = ((a * 4294967296 + b) * 4294967296 + c) / 10000000000000000000000"),
    "the account may belong to somebody else": ("word m 48 = word m 10384 ∧ ", ""),
    "the account does not have to sign": ("read m (BASE + 8) 4 = 66047 ∧ word m 88", "read m (BASE + 8) 4 = 65791 ∧ word m 88"),
    "the sign is read one too late": ("if v.toNat < 9223372036854775808 then", "if v.toNat < 9223372036854775809 then"),
    "a call loses nothing to rounding": ("+ 999999999999999999999 * ms.length := by", "+ 999999999999999999998 * ms.length := by"),
    "a long and a short never lose": ("∧ -1 ≤ signed (answer size x y)", "∧ 0 ≤ signed (answer size x y)"),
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
    source = (HERE / "settle_wide.crust").read_text()
    build = compile_program(source)
    if build.elf != (HERE / "settle_wide.so").read_bytes():
        raise SystemExit("the compiler makes another file from settle_wide.crust")
    done = prove_program(source, build)
    return {"status": done["status"], "what": "the bytes do what the source says", "paths": done["bytes"]["paths"], "toolchain": done["toolchain"]}


def main():
    source, image = (HERE / "Wide.lean").read_text(), (HERE / "settle_wide.so").read_bytes()
    written = bytes(int(x) for x in re.search(r"def elf : List UInt8 := \[(.*?)\]", source, re.S)[1].replace("\n", "").split(","))
    if written != image:
        raise SystemExit("the bytes in Wide.lean are not settle_wide.so")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        for where, name in (*BEFORE, (HERE, "Wide")):
            done = lean(folder, where, name)
            if done.returncode:
                raise SystemExit(done.stdout + done.stderr)
        used = dict(re.findall(r"'([\w.]+)' depends on axioms: \[([^\]]*)\]", done.stdout))
        if set(used) != set(NAMES) or any(set(a.split(", ")) - set(AXIOMS) for a in used.values()):
            raise SystemExit(done.stdout)
        out = {"lean": {"status": "accepted", "version": call(folder, "lean", "--version").stdout.strip(), "axioms": sorted({a for v in used.values() for a in v.split(", ")})}}
        data = folder / "proof.ndjson"
        if shutil.which("leanexport"):
            data.write_text(call(folder, "leanexport", "Wide", "--", *NAMES).stdout)
        (folder / "nanoda.json").write_text(json.dumps({"export_file_path": str(data), "use_stdin": False, "permitted_axioms": AXIOMS, "unpermitted_axiom_hard_error": True, "nat_extension": True, "string_extension": True, "print_success_message": True}))
        for tool, args in (("nanoda_bin", ["nanoda.json"]), ("con-ron", [str(data)]), ("leanchecker", ["Wide"])):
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
            (place / "Wide.lean").write_text(new)
            done = call(folder, "lean", "-j", "1", "-M", "3000", "-DmaxErrors=1", "Wide.lean", cwd=place)
            return what, kind, first_error(new, done.stdout) if done.returncode else "ACCEPTED"
        with ThreadPoolExecutor(3) as pool:
            tried = list(pool.map(broken, enumerate(changed.items())))
    return {"schema": "crust/percolator-oracle-m39-bytes/v1", "program": {"file": "settle_wide.so", "sha256": sha(image), "bytes": len(image), "instructions": COUNT, "source": "settle_wide.crust", "source_sha256": sha(HERE / "settle_wide.crust")},
            "sha256": {f"{where.name}/{name}.lean": sha(where / f"{name}.lean") for where, name in (*BEFORE, (HERE, "Wide"))}, "theorems": NAMES, "checkers": out, "crust's own checker": crust(),
            "mistakes, and where the proof fails": {what: where for what, _, where in tried}, "accepted although wrong": sum(where == "ACCEPTED" for _, _, where in tried)}


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
