#!/usr/bin/env python3
"""Runs every check of this folder and writes qualification.json. Local, no network, no key of anyone.

    python3 qualify.py --agave BIN --tower BIN --lean-dir BUILT_LEAN_COPY --lake LAKE [--write]

BUILT_LEAN_COPY is a copy of lean/ after `lake build`. The proof controls change files in further copies of it.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile
from typing import Any

import receipt as r

HERE = Path(__file__).resolve().parent
GENESIS_HASH = "4TR1NcA9gfPg4gDCzT2kDxBjYMUiGBHArwCkQ5BeQ4oz"
CASES, SEEDS = 3_000, (11, 12, 13, 14)
RUNS, VOTES = 2_000, 120

# What is changed, and the theorem whose proof then has to fail. Each is one assumption or threshold less.
CONTROLS = {
    "fast finality at 60% instead of 80%": ("Votor.lean", "def CertFast (b : B) : Prop := 4 *", "def CertFast (b : B) : Prop := 3 *"),
    "faulty stake may be exactly 20%": ("Votor.lean", "5 * M.faulty s < M.tot s", "5 * M.faulty s ≤ M.tot s"),
    "notarize-fallback already at 20%": ("Votor.lean", "2 * M.tot s ≤ 5 * M.w s (isNotar view b) ∨", "M.tot s ≤ 5 * M.w s (isNotar view b) ∨"),
    "skip-fallback already at 20%": ("Votor.lean", "    2 * M.tot s ≤ 5 * (M.w s (isSkip view)", "    M.tot s ≤ 5 * (M.w s (isSkip view)"),
    "finalize certificate at 40%": ("Votor.lean", "def CertFinal (s : Nat) : Prop := 3 *", "def CertFinal (s : Nat) : Prop := 2 *"),
    "a validator may finalize and skip": ("Votor.lean", "    M.skip v s = false ∧ M.skipFb v s = false ∧ ∀ b", "    M.skip v s = false ∧ True ∧ ∀ b"),
    "parent ready without skipped slots between": ("Votor.lean", "∀ x, M.slot p < x → x < s → M.CertSkip x", "True"),
    "admission ignores the signature": ("Certificate.lean", "    else if sigOk = false then .error .signature\n", ""),
    "admission threshold one short": ("Certificate.lean", "if 100 * weight table m < kind.pct", "if 100 * weight table m + 100 < kind.pct"),
    "signed message without the network": ("Certificate.lean", "(v.block ++ le 2 shred)", "v.block"),
    "tower deeper than 31": ("Tower.lean", "if s.votes.length = maxDepth then", "if s.votes.length = maxDepth + 1 then"),
}


def run(cmd: list[Any], text: str | None = None, cwd: Path | None = None, ok: bool = True) -> subprocess.CompletedProcess[str]:
    done = subprocess.run([str(c) for c in cmd], input=text, capture_output=True, text=True, cwd=cwd, timeout=600, check=False)
    if ok and done.returncode:
        raise SystemExit(f"{cmd[0]} failed: {done.stdout[-2000:]}{done.stderr[-2000:]}")
    return done


def certificates(agave: Path, lean: Path) -> dict[str, Any]:
    """Every captured certificate: each that genesis can vouch for gets a receipt, each later one is refused."""
    evidence = r.Evidence(HERE / "evidence" / "local-node", GENESIS_HASH, agave, lean)
    good, refused, digest = [], {}, hashlib.sha256()
    for slot in sorted(evidence.lines):
        try:
            digest.update(r.canonical(evidence.receipt(slot)))
            good.append(slot)
        except r.Refusal as why:
            refused.setdefault(str(why), []).append(slot)
    if good != list(range(1, 128)) or list(refused) != ["genesis does not fix the stake of this epoch"]:
        raise SystemExit(f"unexpected: {good[:3]} {refused}")
    return {"captured": len(evidence.lines), "receipts": len(good), "slots": [good[0], good[-1]], "receipts_sha256": digest.hexdigest(),
            "refused": {why: len(slots) for why, slots in refused.items()}, "fast": len(good), "slow": 0, "validators": 1}


def cases(agave: Path, lean: Path, seed: int) -> dict[str, Any]:
    """Made-up certificates with real signatures of made-up keys: Agave's verdict and messages against Lean's."""
    rows = [line.split("\t") for line in run([agave, "cases", seed, CASES]).stdout.splitlines()]
    own = run([lean, "certificates"], "".join(a + "\n" for a, _ in rows)).stdout.splitlines()
    wrong = sum(b != c for (_, b), c in zip(rows, own))
    if wrong or not len(rows) == len(own) == CASES:
        raise SystemExit(f"seed {seed}: {wrong} differ")
    found: dict[str, Any] = {"verdicts": {}, "exact": 0, "sha256": hashlib.sha256("\n".join(b for _, b in rows).encode()).hexdigest()}
    for line, said in rows:
        table, _, kind = line.split("|")[:3]
        verdict = said.split("|")[0].split()
        found["verdicts"][verdict[0]] = found["verdicts"].get(verdict[0], 0) + 1
        percent = {"FinalizeFast": 80, "Genesis": 82}.get(kind, 60)
        found["exact"] += verdict[0] == "ok" and 100 * int(verdict[1]) == percent * sum(map(int, table.split(",")))
    return found


def slots(seed: int) -> list[int]:
    """The runs of research/epoch-stakes/tower_parity.py, with now and then an old or repeated slot, and one run in 40 near the last slot."""
    rng = random.Random(seed)
    at, found = rng.randrange(1_000), []
    if seed % 40 == 0:
        at = 2**64 - 1 - rng.randrange(100, 400)
    odds = rng.choice(([1], [1, 1, 1, 2, 3], [1, 1, 1, 1, 4, 9, 20], [1, 1, 1, 1, 1, 1, 40, 700]))
    for _ in range(VOTES):
        at = min(at + rng.choice(odds), 2**64 - 1)
        found.append(max(at - rng.randrange(1, 9), 0) if rng.random() < 0.05 else at)
    return found


def tower(reference: Path, lean: Path) -> dict[str, Any]:
    runs = [slots(seed) for seed in range(RUNS)]
    theirs = run([reference], "".join(json.dumps(x) + "\n" for x in runs)).stdout.splitlines()
    ours = run([lean, "tower"], "".join(" ".join(map(str, x)) + "\n" for x in runs)).stdout.splitlines()
    wrong = stale = roots = 0
    for a, b in zip(theirs, ours, strict=True):
        before: Any = [None, []]
        for x, y in zip(json.loads(a), json.loads(b), strict=True):
            stale += y == "stale"                       # Agave leaves its tower as it is, Lean names the refusal
            roots += x[0] != before[0]
            wrong += x != (before if y == "stale" else y)
            before = x
    if wrong:
        raise SystemExit(f"{wrong} towers differ")
    return {"runs": RUNS, "votes": RUNS * VOTES, "different": 0, "refused_as_stale": stale, "root_moves": roots,
            "agave_sha256": hashlib.sha256("\n".join(theirs).encode()).hexdigest()}


def control(name: str, lean_dir: Path, lake: str) -> str:
    file, old, new = CONTROLS[name]
    with tempfile.TemporaryDirectory(dir=lean_dir.parent) as folder:
        copy = Path(folder) / "lean"
        shutil.copytree(lean_dir, copy)
        path = copy / "CrustAfterglow" / file
        text = path.read_text()
        if text.count(old) != 1:
            raise SystemExit(f"control {name}: the text to change occurs {text.count(old)} times")
        path.write_text(text.replace(old, new))
        done = run([lake, "build", "CrustAfterglow"], cwd=copy, ok=False)
        errors = re.findall(r"error: (CrustAfterglow/\w+\.lean):(\d+)", done.stdout + done.stderr)
        if not done.returncode or not errors:
            raise SystemExit(f"control {name}: the proof still goes through")
        lines = path.read_text().splitlines()
        first = next((int(n) for f, n in errors if f.endswith(file)), None)
        if first is None:
            return f"{errors[0][0]}"
        return next(m[1] for line in reversed(lines[:first]) if (m := re.match(r"(?:private )?(?:theorem|def|example)\s*(\S*)", line)))


def proofs(lean_dir: Path, lake: str) -> dict[str, Any]:
    for path in sorted((HERE / "lean").rglob("*.lean")):
        if (lean_dir / path.relative_to(HERE / "lean")).read_bytes() != path.read_bytes():
            raise SystemExit(f"{path.name} is not what was built")
        code = re.sub(r"/-.*?-/|--.*", "", path.read_text(), flags=re.S)
        if path.name != "CheckAxioms.lean" and (bad := re.search(r"\b(sorry|native_decide|unsafe|axiom|admit\s*$)\b", code, re.M)):
            raise SystemExit(f"{path.name}: {bad[0]}")
    run([lake, "build"], cwd=lean_dir)
    said = run([lake, "env", "lean", "CheckAxioms.lean"], cwd=lean_dir).stdout
    m0 = run([lake, "env", "lean", HERE / "m0" / "lean" / "Afterglow.lean"], cwd=lean_dir).stdout
    count = re.search(r"(\d+) theorems, axioms within \[(.*)\]", said)
    assert count
    return {"theorems": len(re.findall(r"^(?:private )?theorem ", "".join(p.read_text() for p in (HERE / "lean").rglob("*.lean")), re.M)), "axioms_allowed": count[2].split(", "), "sorry": 0, "m0_lemmas": m0.count("depends on axioms")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("agave", "tower", "lean-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--lake", default="lake")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    agave, tower_bin, lean_dir = args.agave.resolve(), args.tower.resolve(), args.lean_dir.resolve()
    lean = lean_dir / ".lake/build/bin/crust-afterglow-check"
    shown = proofs(lean_dir, args.lake)
    with ThreadPoolExecutor(4) as pool:
        real, towers = pool.submit(certificates, agave, lean), pool.submit(tower, tower_bin, lean)
        made = list(pool.map(lambda seed: cases(agave, lean, seed), SEEDS))
        broken = dict(zip(CONTROLS, pool.map(lambda name: control(name, lean_dir, args.lake), CONTROLS)))
        result = {
            "schema": "crust/afterglow/qualification/v1", "run_by": "the author, on one Linux x86_64 machine",
            "proofs": shown, "real_certificates": real.result(),
            "made_up_certificates": {"cases": CASES * len(SEEDS), "different": 0, "seeds": list(SEEDS),
                                     "exactly_on_the_threshold": sum(m["exact"] for m in made),
                                     "verdicts": {v: sum(m["verdicts"].get(v, 0) for m in made) for v in sorted({v for m in made for v in m["verdicts"]})},
                                     "agave_sha256": [m["sha256"] for m in made]},
            "tower": towers.result(),
            "proof_controls": {name: {"proof_fails_at": at} for name, at in broken.items()},
            "not_run": ["macOS", "Linux ARM64", "hosted CI", "anyone but the author", "more than one validator", "slow finalization on a node"],
            "voting_authorized": False,
        }
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    path = HERE / "qualification.json"
    if args.write:
        path.write_text(text)
    elif path.read_text() != text:
        raise SystemExit("qualification.json says something else")
    print(text)


if __name__ == "__main__":
    main()
