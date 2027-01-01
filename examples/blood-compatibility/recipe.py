"""Builds the same small Blood programs with three pinned Blood releases and compares what they do.

    python3 recipe.py                    # downloads all three official archives, about 1 minute
    python3 recipe.py --archives DIR     # uses DIR/blood-VERSION-linux-x86_64.tar.gz instead

Needs Linux x86-64, Python 3.12 or later and clang. It checks each archive's SHA-256, and works in a temporary
folder with its own HOME, so an installed Blood and its caches are not used. Results are printed; use --output to save a new receipt.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
RELEASES = {"0.0.22": "f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b",
            "0.0.26": "48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6",
            "0.0.28": "6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b"}
TOP = (1 << 64) - 1
EDGES = (0, 1, 2, 3, 7, 12, 255, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, TOP - 1, TOP)
OPERATIONS, RANDOM = ("add", "sub", "mul", "div", "mod", "gcd"), 200


def expected(op, a, b):
    """The answer from Python's own integers."""
    if op in ("div", "mod") and b == 0:
        return "error zero"
    value = {"add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b, "div": lambda: a // b,
             "mod": lambda: a % b, "gcd": lambda: math.gcd(a, b)}[op]()
    return "error underflow" if value < 0 else "error overflow" if value > TOP else str(value)


def questions():
    rng = random.Random("blood recipe")
    pairs = [(a, b) for a in EDGES for b in EDGES]
    pairs += [(rng.getrandbits(rng.randrange(1, 65)), rng.getrandbits(rng.randrange(1, 65))) for _ in range(RANDOM)]
    return [(op, a, b) for op in OPERATIONS for a, b in pairs]


def install(version, archives, work):
    """Unpacks an archive whose hash is right. Returns a function that runs this Blood."""
    file = (archives or work) / f"blood-{version}-linux-x86_64.tar.gz"
    if not archives:
        urllib.request.urlretrieve(f"https://github.com/anomalyco/blood/releases/download/v{version}/{file.name}", file)
    if hashlib.sha256(file.read_bytes()).hexdigest() != RELEASES[version]:
        raise SystemExit(f"{file.name} is not the pinned archive")
    root, home = work / f"blood-{version}", work / f"home-{version}"
    home.mkdir()
    with tarfile.open(file) as tar:
        tar.extractall(root, filter="data")
    clang_dir = str(Path(shutil.which("clang")).parent)
    env = {"PATH": os.pathsep.join((clang_dir, "/usr/bin", "/bin")), "HOME": str(home), "XDG_CACHE_HOME": str(home / "cache"), "BLOOD_TOOLCHAIN": "local"}
    program = next(p for p in root.rglob("blood") if p.is_file())
    return lambda folder, *args: subprocess.run([program, *args], cwd=folder, env=env, capture_output=True, text=True, timeout=600)


def try_release(version, archives, work):
    blood = install(version, archives, work)
    version_result = blood(work, "--version")
    version_result.check_returncode()
    shown = version_result.stdout.strip()
    if version not in shown:
        raise SystemExit(f"expected Blood {version}, got {shown!r}")
    calc, pattern = work / f"calc-{version}", work / f"pattern-{version}"
    shutil.copytree(HERE / "calc", calc)
    shutil.copytree(HERE / "pattern", pattern)
    row = {"version": shown}
    for name, args in {"check": ["check"], "lint": ["lint"], "native tests": ["test", "--engine", "native"],
                       "vm tests": ["test", "--engine", "vm"], "build": ["build", "-o", "calc.out"]}.items():
        run = blood(calc, *args)
        if run.returncode:
            raise SystemExit(f"Blood {version}, {name}:\n{run.stdout}{run.stderr}")
        row[name] = "pass"
    asked, answers = questions(), []
    for at in range(0, len(asked), 500):
        words = [str(word) for question in asked[at:at + 500] for word in question]
        answers += subprocess.run([calc / "calc.out", *words], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()
    row["answers"] = len(asked)
    row["wrong answers"] = sum(mine != expected(*question) for question, mine in zip(asked, answers, strict=True))
    row["answers sha256"] = hashlib.sha256("\n".join(answers).encode()).hexdigest()

    def pattern_result():
        run = blood(pattern, "build", "-o", "pattern.out")
        if run.returncode:
            return "refused: unreachable_match_arm" if "unreachable_match_arm" in run.stdout + run.stderr else "refused: another reason"
        return "prints " + subprocess.run([pattern / "pattern.out"], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    row["Order { LIMIT }"] = pattern_result()
    source = pattern / "pattern.blood"
    source.write_text(source.read_text().replace("Order { LIMIT } =>", "Order { LIMIT: LIMIT } =>"))
    row["Order { LIMIT: LIMIT }"] = pattern_result()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--output", type=Path, help="write the verified result to a new JSON file")
    options = parser.parse_args()
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SystemExit("the pinned archives are for Linux x86-64")
    clang = subprocess.run(["clang", "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    with tempfile.TemporaryDirectory() as folder:
        rows = {v: try_release(v, options.archives and options.archives.resolve(), Path(folder)) for v in RELEASES}
    result = {"platform": "linux-x86_64", "clang": clang, "archives_sha256": RELEASES, "releases": rows}
    print(json.dumps(result, indent=2))
    old = rows["0.0.22"]
    for version, row in rows.items():
        abbreviated = "prints false" if version == "0.0.22" else "refused: unreachable_match_arm"
        if (row["wrong answers"] != 0 or row["answers sha256"] != old["answers sha256"]
                or row["Order { LIMIT }"] != abbreviated
                or row["Order { LIMIT: LIMIT }"] != "prints false"):
            raise SystemExit(f"Blood {version} does not behave as README.md says")
    if options.output:
        with options.output.open("x", encoding="utf-8") as output:
            output.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
