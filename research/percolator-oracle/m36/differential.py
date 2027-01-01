"""The functions of `Widths.lean` beside the engine's own Rust functions, on the same numbers.

    python differential.py ENGINE_FOLDER > NEW.json

ENGINE_FOLDER is a copy of https://github.com/aeyakovenko/percolator at the pin below. This takes the text of the functions out of it, without changing a letter,
compiles it, and gives both sides the same made-up numbers: ordinary ones, the largest ones, and ones that do not fit. It needs Lean 4.36.0 and cargo.
Nothing of a market runs here, and nothing is sent to a network.
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ("src/v16.rs", "src/wide_math.rs")
ENGINE = "7a712baa792667be0dc99bdba779effb97108508"
ONE, D, BIG = 10**15, 10**21, 2**127
CASES = 200_000
# The name of a mistake, and how it would look in Widths.lean. Each one has to be noticed.
MISTAKES = {
    "a loss is rounded toward zero": ("then (-n) / d + 1 else (-n) / d)\n\n/-- `scaled", "then (-n) / d else (-n) / d)\n\n/-- `scaled"),
    "the long way rounds a loss toward zero": ("then basis * d.natAbs / den + 1 else", "then basis * d.natAbs / den else"),
    "the funding mark moves one too little": ("| true, true => (u128 (q + 1)).bind i128", "| true, true => i128 q"),
    "the funding mark goes all the way to now": ("    some (price, funding, next)\n", "    some (price, funding, fNow + 0 * next)\n"),
    "numbers that do not fit are taken": ("if -2^127 ≤ v ∧ v < 2^127 then some v else none", "if -2^127 ≤ v ∨ v < 2^127 then some v else none"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def function(text, name):
    """From `fn name` to the brace that ends it at the same depth."""
    start = text.index(f"\nfn {name}(") + 1
    return text[start:text.index("\n}\n", start) + 3]


def harness(engine, folder):
    """The engine's text in a program that reads numbers. Only the types around it are ours."""
    source = (engine / "src/v16.rs").read_text()
    functions = [function(source, n) for n in ("scaled_adl_delta_fast", "f_snap_after_settlement", "f_snap_residual_is_sub_atom", "validate_non_min_i128")]
    whole = source[source.index("    fn leg_kf_delta_components_for_settlement_from_asset("):]
    first, last = "        let den = leg\n", "        Ok((k_now, f_now, k_delta, f_delta, net, f_snap_next))\n"
    body = whole[whole.index(first):whole.index(last) + len(last)]
    (folder / "src").mkdir()
    (folder / "src/wide_math.rs").write_bytes((engine / "src/wide_math.rs").read_bytes())
    (folder / "src/main.rs").write_text("""#![allow(dead_code)]
mod wide_math;
use std::io::{BufRead, Write};
use wide_math::*;
pub const POS_SCALE: u128 = 1_000_000;
pub const ADL_ONE: u128 = 1_000_000_000_000_000;
#[derive(Debug)]
enum V16Error { ArithmeticOverflow }
type V16Result<T> = Result<T, V16Error>;
#[derive(Clone, Copy)]
struct Leg { basis_pos_q: i128, a_basis: u128, k_snap: i128, f_snap: i128 }
""" + "\n".join(functions) + "\nfn settle(leg: Leg, k_now: i128, f_now: i128) -> V16Result<(i128, i128, i128, i128, i128, i128)> {\n" + body + """}
fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    let mut out = std::io::BufWriter::new(std::io::stdout());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let n: Vec<&str> = line.split(' ').collect();
        let i = |at: usize| n[at].parse::<i128>().unwrap();
        let leg = Leg { basis_pos_q: i(0), a_basis: n[1].parse().unwrap(), k_snap: i(2), f_snap: i(3) };
        match std::panic::catch_unwind(|| settle(leg, i(4), i(5))) {
            Ok(Ok((_, _, price, funding, _, next))) => writeln!(out, "{price} {funding} {next}").unwrap(),
            Ok(Err(_)) => writeln!(out, "error").unwrap(),
            Err(_) => writeln!(out, "panic").unwrap(),
        }
    }
}
""")
    (folder / "Cargo.toml").write_text('[package]\nname = "widths"\nversion = "0.0.0"\nedition = "2021"\n[profile.release]\noverflow-checks = true\n[lints.rust]\nunexpected_cfgs = "allow"\n[workspace]\n')
    subprocess.run(["cargo", "build", "--release", "--offline", "-q"], cwd=folder, check=True)
    return folder / "target/release/widths", sha("".join([*functions, body]).encode())


def numbers(count):
    """Sizes and indexes of every magnitude. Most are what a market could have, and some are at the very edge."""
    rng = random.Random("crust m36")

    def index():
        return rng.choice((1, -1)) * rng.choice((0, 1, rng.randrange(10**3), rng.randrange(D), ONE * rng.randrange(10**9), rng.randrange(2**rng.randrange(1, 126)), rng.randrange(2**rng.randrange(1, 126)), BIG - 1 - rng.randrange(3)))
    for n in range(count):
        size = rng.choice((1, rng.randrange(1, 10**6), rng.randrange(1, 10**14 + 1), rng.randrange(1, 10**14 + 1), 10**6 * rng.randrange(1, 10**8), 10**14)) if n % 8 else rng.choice((BIG - 1, rng.randrange(1, 2**rng.randrange(1, 127))))
        a = ONE if n % 10 else rng.choice((1, 3, ONE - 1, ONE + 1, rng.randrange(1, 10**30), 2**128 // 10**6, 2**128 // 10**6 + 1))
        k, f = index(), index()
        near = rng.random() < .5
        now = [x + rng.choice((1, -1)) * rng.randrange(2**rng.randrange(1, 90)) if near else index() for x in (k, f)]
        if rng.random() < .1:
            now[1] = f
        if all(-BIG <= x < BIG for x in (k, f, *now)):
            yield size, a, k, f, *now


def lean(folder, text, asked, mistake=None):
    """What Lean says to the same lines, and the version."""
    if mistake:
        old, new = MISTAKES[mistake]
        if text.count(old) != 1:
            raise SystemExit(f"cannot make the mistake: {mistake}")
        # The proofs would stop here. Only the definitions are kept.
        text = text.replace(old, new)
        text = text[:text.index("theorem of_i128")] + "end Crust.Widths\n"
    (folder / "Widths.lean").write_text(text)
    env = {**os.environ, "LEAN_PATH": str(folder)}

    def call(*args, **more):
        done = subprocess.run(["lean", *args], cwd=folder, env=env, capture_output=True, text=True, **more)
        if done.returncode:
            raise SystemExit((done.stdout + done.stderr)[-2000:])
        return done.stdout
    call("-DwarningAsError=true", "-o", "Widths.olean", "Widths.lean")
    return call("--run", str(HERE / "Run.lean"), input=asked).split("\n")[:-1]


def main(engine):
    engine = Path(engine)
    cases = list(numbers(CASES))
    asked = "".join(" ".join(map(str, c)) + "\n" for c in cases)
    with tempfile.TemporaryDirectory() as rust, tempfile.TemporaryDirectory() as proofs:
        proofs = Path(proofs)
        program, text_sha = harness(engine, Path(rust))
        theirs = subprocess.run([program], input=asked, capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
        subprocess.run(["lean", "-DwarningAsError=true", "-o", str(proofs / "Schedules.olean"), "Schedules.lean"], cwd=HERE.parent / "m35", check=True, capture_output=True)
        text = (HERE / "Widths.lean").read_text()
        ours = lean(proofs, text, asked)
        same = [t if t not in ("error", "panic") else "refused" for t in theirs]
        if len(ours) != len(cases) or len(same) != len(cases):
            raise SystemExit("an answer is missing")
        different = [(c, t, o) for c, t, o in zip(cases, theirs, ours) if (o != t if t not in ("error", "panic") else o != "refused")]
        noticed = {m: sum(a != b for a, b in zip(lean(proofs, text, asked, m), same, strict=True)) for m in MISTAKES}
    within = [(c, t) for c, t in zip(cases, theirs) if c[1] == ONE and c[0] <= 10**14 and abs(c[3]) <= 2**125 and abs(c[5]) <= 2**125]
    return {
        "schema": "crust/percolator-oracle-m36-widths/v1", "engine": ENGINE, "sha256": {**{f: sha((engine / f).read_bytes()) for f in FILES}, "the lines taken out of v16.rs": text_sha, "Widths.lean": sha((HERE / "Widths.lean").read_bytes())},
        "cases": len(cases), "cases_sha256": sha(asked.encode()), "answered": sum(s != "refused" for s in same), "an error": theirs.count("error"), "a panic": theirs.count("panic"), "different": len(different), "the first ones": different[:3],
        "within the limits of fixed_answers": {"cases": len(within), "refused": sum(t in ("error", "panic") for _, t in within)},
        "mistakes, and how many cases notice": noticed,
    }


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), indent=1))
