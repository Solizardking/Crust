"""Rebuild the pinned binaries and freeze both corpora before starting a VM."""
import argparse
import hashlib
import json
import platform
import random
import struct
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
CRUST = HERE.parents[1]
sys.path.insert(0, str(CRUST))
from native.finance_full_score import NAMES, _realistic, _word
from native.finance_reference import reference

SEEDS = {"published": 10443294274603112228, "held_out": 8855736812920184602}
REVISIONS = {
    "baseline": "5388c5a97fe915d1293424c1e5c1911499200539",
    "original": "75f9a4cf83a39958de12caf320a0524a9cf41a19",
    "reviewed": "f5c6e0ccc2d7e5a287cfe5115850a63186f2bd4e",
    "rootbit": "ec5fd4d5fce63b28d5b73841d6b2885266edd277",
    "vectors": "d9db05979dbe443e50ad96aaa45c0f5a1b36365a",
}
CANDIDATE = "87268d3049fbe5fffbc1f1152ae7f359bb756dfa32f39821f52f3b37f6870107"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rejected(path, seed):
    rng = random.Random(seed)
    with path.open("xb") as stream:
        for op in NAMES:
            count = 0
            while count < 2000:
                args = _realistic(rng, op) if rng.random() < 0.7 else [_word(rng) for _ in range(9)]
                words = [op, *args]
                if reference(words) is None:
                    stream.write(struct.pack("<10Q", *words))
                    count += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in [*REVISIONS, "out"]:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    roots = {name: getattr(args, name).resolve() for name in REVISIONS}
    out = args.out.resolve()
    out.mkdir()
    for name, root in roots.items():
        rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        if rev != REVISIONS[name]:
            raise ValueError(f"unexpected revision for {name}")
        subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=root, check=True)
    prior = json.loads((CRUST / "native/receipts/finance-full-14-op-rematch.json").read_text())
    build = """from pathlib import Path
from compiler.sbpf_finance_full import compile_finance_full
import sys
image = compile_finance_full(Path('native/examples/finance_amm.crust').read_text())
if sys.argv[1] != 'baseline':
    sys.path.insert(0, 'research/finance-dispatch')
    from dispatch import candidate
    image, _ = candidate(image)
Path(sys.argv[2]).write_bytes(image)
"""
    for name in ("baseline", "original", "reviewed"):
        subprocess.run([sys.executable, "-c", build, name, out / (name + ".so")],
                       cwd=roots[name], check=True)
    subprocess.run([sys.executable, "rootbit.py", "--range-opt", "--compact-errors",
                    "compare/full.root", "-o", out / "rootbit.so"], cwd=roots["rootbit"], check=True)
    expected = {"baseline.so": prior["crust"]["elf_sha256"], "original.so": CANDIDATE,
                "reviewed.so": CANDIDATE, "rootbit.so": prior["rootbit"]["elf_sha256"]}
    for name, want in expected.items():
        if digest(out / name) != want:
            raise ValueError(f"unexpected binary {name}")
    generators = {"generate": roots["vectors"] / "vectors/generate.py",
                  "oracle": roots["vectors"] / "vectors/oracle.py",
                  "generator": roots["rootbit"] / "compare/full.py"}
    for name, path in generators.items():
        if digest(path) != prior["protocol"]["frozen"]["sha256"][name]:
            raise ValueError(f"unexpected source {name}")
    for label, seed in SEEDS.items():
        path = out / (label + ".csv")
        with path.open("xb") as stream:
            subprocess.run([sys.executable, generators["generator"], roots["vectors"],
                            "--joint", str(seed)], stdout=stream, check=True)
        if label == "published" and digest(path) != prior["corpus_sha256"]:
            raise ValueError("published corpus digest differs")
        rejected(out / (label + ".bin"), seed)
    inputs = {p.name: digest(p) for p in sorted(out.iterdir())}
    sources = {name: digest(path) for name, path in generators.items()}
    for rel in ["native/finance_full_score.py", "native/finance_reference.py",
                "native/receipts/finance-full-14-op-rematch.json"]:
        sources[rel] = digest(CRUST / rel)
    for name in ["prepare.py", "replay.py"]:
        sources[name] = digest(HERE / name)
    import solders.solders
    manifest = dict(revisions=REVISIONS, sha256=inputs, source_sha256=sources,
                    python=platform.python_version(), solders=version("solders"),
                    solders_extension_sha256=digest(Path(solders.solders.__file__)),
                    seeds=SEEDS, vm="LiteSVM() from the pinned Solders extension, no feature overrides",
                    abi="one writable 48-byte program-owned account, 10 little-endian u64s in, 6 out")
    (out / "freeze.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
