"""BTC-R1: offline, pinned, synthetic only. See README for the replay command."""
import argparse
from collections import Counter
import hashlib
import itertools
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUST_PIN = "8f7d59aeb2d8765d84d76d90d9903ecc659eaf5e"
RUST_SOURCES = "c31cc553af167c8589d0acd42a085ab587e9e2aa5b4a358b34d808207f02fc83"
BASE = ROOT / "research/crust-bitcoin/amount.crust"
LIMIT = 2_100_000_000_000_000
INVALID = (1 << 64) - 1
UNITS = {"sat": 0, "bit": 2, "mBTC": 5, "cBTC": 6, "BTC": 8}  # fractional digits


def digest(root, files):
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.encode() + b"\0" + (root / f).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def rust_oracle(root, inputs):
    """Build only the pinned internals and units crates. No Cargo registry/network."""
    files = [p.relative_to(root).as_posix() for name in ("internals", "units")
             for p in (root / name).rglob("*.rs")]
    if digest(root, files) != RUST_SOURCES:
        raise SystemExit(f"Expected unmodified Rust source at {RUST_PIN}")
    rustc = shutil.which("rustc")
    if not rustc:
        raise SystemExit("rustc not on PATH")
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        env = dict(os.environ, RUSTC=rustc, OUT_DIR=temp, CARGO_PKG_RUST_VERSION="1.74.0")
        suffix = ".exe" if os.name == "nt" else ""

        def build(src, target, *args):
            subprocess.run([rustc, "--edition=2021", src, "-o", out / target, *args],
                           env=env, cwd=out, check=True)

        # internals/build.rs generates rust_version.rs for the installed compiler.
        build(root / "internals/build.rs", "config" + suffix)
        subprocess.run([out / ("config" + suffix)], cwd=out, env=env, check=True)
        opts = ["--crate-type=rlib", "--cfg", 'feature="alloc"', "--cfg", 'feature="std"']
        build(root / "internals/src/lib.rs", "libbitcoin_internals.rlib",
              "--crate-name=bitcoin_internals", *opts)
        build(root / "units/src/lib.rs", "libbitcoin_units.rlib", "--crate-name=bitcoin_units",
              "--extern", "internals=libbitcoin_internals.rlib", *opts)
        build(HERE / "reference.rs", "oracle" + suffix, "-L", "dependency=.",
              "--extern", "bitcoin_units=libbitcoin_units.rlib")
        exe = out / ("oracle" + suffix)
        data = subprocess.run([exe], input=inputs, cwd=out, stdout=subprocess.PIPE, check=True)
        # Windows on ARM can briefly retain a just-exited x64 process image.
        if os.name == "nt":
            for _ in range(30):
                try:
                    exe.unlink()
                    break
                except PermissionError:
                    time.sleep(0.1)
        return data.stdout.replace(b"\r\n", b"\n")


def decimal(whole, remainder, places, *, fixed=False):
    if not places:
        return str(whole)
    out = f"{whole}.{remainder:0{places}d}"
    return out if fixed else out.rstrip("0").rstrip(".")


def load_amounts():
    # Crust has no import here. Type-check the original predicates and their
    # native extension as one module, so they cannot silently diverge.
    from compiler.interp import load_module
    source = BASE.read_text(encoding="utf8") + "\n" + (HERE / "units.crust").read_text(encoding="utf8")
    return load_module(source)


def samples():
    values = {0, 42, 12_345_678, 123_456_789, LIMIT // 2, INVALID - 1, INVALID}
    for factor in (10 ** k for k in UNITS.values()):
        for center in (factor, LIMIT - factor, LIMIT):
            values.update((center - 1, center, center + 1))
    return sorted(values)


def fixtures(module, call):
    """Yield input line, exact Crust answer and independent integer expectation."""
    def run(name, *args):
        return call(module, name, *args)

    def show(n):
        return str(n) if 0 <= n <= LIMIT else "-"

    def result(n):
        return "-" if n == INVALID else str(n)

    values = samples()
    for x in values:
        yield f"sat {x}", str(x) if run("valid_amount", x) else "-", show(x)
    for a, b in itertools.product(values, repeat=2):
        pair = f"pair {a} {b}"
        add = run("sum_sats", a, b)
        sub = run("difference_sats", a, b)
        if (run("sum_fits", a, b), run("subtract_fits", a, b)) != (add != INVALID, sub != INVALID):
            raise ValueError(f"predicate/value disagreement: {pair}")
        expected = f"{show(a + b)} {show(a - b)}" if max(a, b) <= LIMIT else "- -"
        yield pair, f"{result(add)} {result(sub)}", expected
    for unit, (symbol, places) in enumerate(UNITS.items()):
        for x in values:
            whole, rem = divmod(x, 10 ** places)
            raw = decimal(whole, rem, places, fixed=True)
            parsed = run("to_sats", unit, whole, rem)
            w = run("whole_units", unit, x)
            r = run("leftover_sats", unit, x)
            if (w == INVALID) != (r == INVALID):
                raise ValueError(f"partial rejection: {symbol} {x}")
            if w != INVALID and (w, r) != (whole, rem):
                raise ValueError(f"bad quotient/remainder: {symbol} {x}")
            rendered = "-" if w == INVALID else decimal(w, r, places)
            expected = f"{x} {decimal(whole, rem, places)}" if x <= LIMIT else "- -"
            yield f"unit {symbol} {raw} {x}", f"{result(parsed)} {rendered}", expected


def check(rows, rust):
    counts = Counter()
    for (case, actual, expected), ref in zip(rows, rust.decode("ascii").splitlines(), strict=True):
        if not actual == expected == ref:
            raise ValueError(f"{case}: Crust={actual}, integer={expected}, Rust={ref}")
        counts[case.split()[0]] += 1
        counts["rejected"] += ref.split().count("-")
        counts["results"] += len(ref.split())
    if not counts["results"]:
        raise ValueError("no comparisons")
    return dict(sorted(counts.items()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rust_bitcoin", type=Path, help="clean rust-bitcoin checkout, not a binary")
    p.add_argument("--export", type=Path, help="create a new directory with all replay rows")
    args = p.parse_args()
    sys.path.insert(0, str(ROOT))
    from compiler.interp import call
    module = load_amounts()
    rows = list(fixtures(module, call))
    inputs = "".join(case + "\n" for case, _, _ in rows).encode("ascii")
    rust = rust_oracle(args.rust_bitcoin.resolve(), inputs)
    counts = check(rows, rust)
    table = "fixture\tcrust\trust\tinteger\n" + "".join(
        f"{case}\t{a}\t{b}\t{c}\n" for (case, a, c), b in
        zip(rows, rust.decode("ascii").splitlines(), strict=True))
    evidence = table.encode("ascii")
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
        (args.export / "comparison.tsv").write_bytes(evidence)
    print(f"rust-bitcoin {RUST_PIN}")
    print(f"units + internals Rust sources: {RUST_SOURCES}")
    files = ["__init__", "ast_nodes", "errors", "interp", "lexer", "parser", "typecheck"]
    print("Crust interpreter:", digest(ROOT, [f"compiler/{f}.py" for f in files]))
    for path in (BASE, HERE / "units.crust", HERE / "reference.rs", HERE / "replay.py", HERE / "test_r1.py"):
        print(path.name, hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    print("comparison.tsv", hashlib.sha256(evidence).hexdigest())
    print(f"PASS: {len(rows)} rows, 0 discrepancies; {counts}")


if __name__ == "__main__":
    main()
