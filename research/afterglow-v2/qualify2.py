#!/usr/bin/env python3
"""Runs every check of this folder and compares with qualification.json. Local, no network, no key.

    python3 qualify2.py --agave BIN --lean BIN --agave-tree BIN --lean-dir BUILT_LEAN_COPY --lake LAKE [--write]

BUILT_LEAN_COPY is `research/afterglow-v2/lean` in a copy of `research/`, after `lake build`.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

import receipt2 as r

HERE = Path(__file__).resolve().parent
GENESIS = "EZubH3TeG4QEFtMRJyjSdzsHZjehSi5X6wxaJQpWJtRt"
V1_GENESIS = "4TR1NcA9gfPg4gDCzT2kDxBjYMUiGBHArwCkQ5BeQ4oz"
SEEDS, BLOCKS = (21, 22, 23, 24), 1_000

# What is changed, and the proof has to fail. Each is one check or assumption less.
CONTROLS = {
    "the slot of the parent is not in the leaf": ("Parent.lean", "le 8 p.slot ++ (p.id ++ le 4 p.pieces)", "le 8 0 ++ (p.id ++ le 4 p.pieces)"),
    "a path entry may have any length": ("Parent.lean", "(∀ o ∈ path, o.length = 20) ∧\n    walk", "True ∧\n    walk"),
    "a parent of any size": ("Parent.lean", "decide (p.Fits ∧ 0 < p.pieces", "decide (True ∧ 0 < p.pieces"),
    "a path may stop on the right-hand side": ("Parent.lean", "| i, x, [] => if i = 0 then some x else none", "| _, x, [] => some x"),
    "pairs and shreds with the same prefix": ("Parent.lean", "def nodePrefix : Bytes := 1 :: \"SOLANA_MERKLE_SHREDS_NODE\".toList.map Char.toNat", "def nodePrefix : Bytes := leafPrefix"),
    "a shred may be as short as a parent leaf": ("Parent.lean", "def Names (t : Tree) (p : Parent) : Prop :=\n  (∀ q, Sub (.parent q) t → q = p) ∧ ∀ d, Sub (.shred d) t → 18 < d.length",
                                                 "def Names (t : Tree) (p : Parent) : Prop :=\n  (∀ q, Sub (.parent q) t → q = p) ∧ ∀ d, Sub (.shred d) t → 17 < d.length"),
    "the last link may end anywhere": ("Checkpoint.lean", "| tip, [] => decide (tip = cp)", "| _, [] => true"),
    "the links may go below the checkpoint": ("Checkpoint.lean", "decide (cp.1 ≤ l.parent.slot)", "true"),
    "the slots may go up": ("Checkpoint.lean", "decide (l.parent.slot < tip.1)", "true"),
    "the path is not checked": ("Checkpoint.lean", "accept H tip.2 l.parent l.path &&", "true &&"),
}


def run(cmd: list[Any], text: str | None = None, cwd: Path | None = None, ok: bool = True) -> subprocess.CompletedProcess[str]:
    done = subprocess.run([str(c) for c in cmd], input=text, capture_output=True, text=True, cwd=cwd, timeout=600, check=False)
    if ok and done.returncode:
        raise SystemExit(f"{cmd[0]} failed: {done.stdout[-2000:]}{done.stderr[-2000:]}")
    return done


def refused(call: Any) -> dict[str, Any]:
    try:
        call()
    except r.Refusal as why:
        return r.verdict(why)
    raise SystemExit("accepted what has to be refused")


def real(tools: list[Path]) -> dict[str, Any]:
    """Every certified block of the capture, back to block 1. And v1's capture, which kept no blocks."""
    chain = r.Chain(HERE / "evidence/local-chain", GENESIS, *tools)
    assert chain.blocks
    wrong = [s for s in chain.finality.lines if r.block_tree(chain.blocks[s])[0] != json.loads(chain.finality.lines[s])["block_id"]]
    digest, tips = hashlib.sha256(), sorted(chain.finality.lines)
    if wrong or tips != list(range(1, 106)):
        raise SystemExit(f"blocks that are not the certified ones: {wrong}")
    longest = b""
    for tip in tips:
        longest = r.v1.canonical(chain.receipt(tip, 1))
        digest.update(longest)
        if chain.verify(longest)["status"] != "verified":
            raise SystemExit(f"slot {tip}")
    if r.v1.strict_json(longest) != json.loads((HERE / "evidence/receipt.json").read_text()):
        raise SystemExit("evidence/receipt.json says something else")
    old = r.Chain(HERE.parent / "afterglow/evidence/local-node", V1_GENESIS, *tools)
    missing: dict[str, int] = {}
    for tip in range(2, 196):
        found = refused(lambda tip=tip: old.receipt(tip, 1))
        if found["status"] != "unavailable":
            raise SystemExit(f"slot {tip}: {found}")
        missing[found["code"]] = missing.get(found["code"], 0) + 1
    sizes = [len(b["pieces"]) for b in chain.blocks.values()]
    return {"certified_blocks": len(tips), "block_ids_made_again_from_shreds": len(tips), "different": 0, "receipts": len(tips), "longest_chain": len(tips) - 1,
            "receipts_sha256": digest.hexdigest(), "pieces_per_block": {str(n): sizes.count(n) for n in sorted(set(sizes))},
            "validators": 1, "parent_is_the_slot_before": sum(b["parent_slot"] == b["slot"] - 1 for b in chain.blocks.values()), "v1_capture_unavailable": missing}


def damage(tools: list[Path], part: int) -> dict[str, int]:
    """One change at a time in the real receipt. Each has to be refused. Parts run side by side."""
    chain = r.Chain(HERE / "evidence/local-chain", GENESIS, *tools)
    good = json.loads((HERE / "evidence/receipt.json").read_text())
    rng, cases = random.Random(5), []
    flip = lambda text, at: text[:at] + f"{int(text[at], 16) ^ 1:x}" + text[at + 1:]  # noqa: E731
    for i, link in enumerate(good["ancestry"]["links"]):
        for kind in ("parent_slot", "parent_block_id", "pieces", "path", "shorter path", "longer path", "left out", "twice"):
            bad = copy.deepcopy(good)
            links = bad["ancestry"]["links"]
            if kind in ("parent_slot", "pieces"):
                links[i][kind] += rng.choice((-1, 1))
            elif kind in link:
                links[i][kind] = flip(link[kind], rng.randrange(len(link[kind])))
            elif kind == "shorter path":
                links[i]["path"] = link["path"][:-40]
            elif kind == "longer path":
                links[i]["path"] += link["path"][:40]
            elif kind == "left out":
                del links[i]
            else:
                links.insert(i, links[i])
            cases.append((kind, bad))
    for name in ("checkpoint", "final"):
        for key, value in (("slot", good[name]["slot"] + (1 if name == "checkpoint" else -1)), ("block_id", flip(good[name]["block_id"], 3))):
            bad = copy.deepcopy(good)
            bad[name][key] = value
            cases.append((f"{name} {key}", bad))
    found: dict[str, int] = {}
    for kind, bad in cases[part::2]:
        if refused(lambda bad=bad: chain.verify(r.v1.canonical(bad)))["status"] != "refused":
            raise SystemExit(kind)
        found[kind] = found.get(kind, 0) + 1
    return found


def made_up(tree: Path, lean: Path, seed: int) -> dict[str, Any]:
    """Made-up blocks: ids and paths against Agave's tree, then right and damaged links to both checkers."""
    rng = random.Random(seed)
    blocks = [{"slot": 0, "parent_slot": rng.choice((0, 1, rng.randrange(2**64))), "parent_block_id": rng.randbytes(32).hex(),
               "pieces": [rng.randbytes(32).hex() for _ in range(rng.choice((1, 2, 3, 4, rng.randrange(5, 40), rng.choice((63, 64, 65, 127, 128, 200)))))]} for _ in range(BLOCKS)]
    theirs = run([tree, "block"], "".join(f"{','.join(b['pieces'])}|{b['parent_slot']}|{b['parent_block_id']}\n" for b in blocks)).stdout.splitlines()
    ours = ["|".join(r.block_tree(b)) for b in blocks]
    if theirs != ours:
        raise SystemExit(f"seed {seed}: block ids differ")
    agave, own, truth = [], [], []
    for b, said in zip(blocks, ours):
        block, path = said.split("|")
        n, slot, parent = len(b["pieces"]), b["parent_slot"], b["parent_block_id"]
        other = rng.randbytes(32).hex()
        for right, (i, s, p, c, w) in (
            (True, (block, slot, parent, n, path)), (False, (other, slot, parent, n, path)), (False, (block, slot ^ 1 << rng.randrange(64), parent, n, path)),
            (False, (block, slot, other, n, path)), (False, (block, slot, parent, n + 1, path)), (False, (block, slot, parent, n - 1, path)),
            (False, (block, slot, parent, n, path[40:])), (False, (block, slot, parent, n, path + path[:40])),
            (False, (block, slot, parent, n, path[:-1] + f"{int(path[-1], 16) ^ 1:x}")), (False, (block, slot, parent, n ^ 1 << rng.randrange(8), path)),
        ):
            agave.append(f"{i}|{s}|{p}|{c}|{w}")
            # One link. The tip is given the highest slot, so that only the path decides, as in Agave.
            own.append(f"{s}|{p}|{2**64}|{i}|{s},{p},{c},{w}")
            truth.append("ok" if right else "no")
    a = run([tree, "verify"], "\n".join(agave) + "\n").stdout.splitlines()
    b = run([lean, "advance"], "\n".join(own) + "\n").stdout.splitlines()
    if not a == b == truth:
        raise SystemExit(f"seed {seed}: the checkers differ")
    return {"blocks": BLOCKS, "links": len(a), "accepted": a.count("ok"), "sha256": hashlib.sha256("\n".join(theirs).encode()).hexdigest()}


def hashes(lean: Path) -> int:
    """The SHA-256 written in Lean against hashlib: every length up to 300, and random ones."""
    rng = random.Random(9)
    data = [rng.randbytes(n) for n in [*range(1, 301), *(rng.randrange(1, 3000) for _ in range(700))]]
    if run([lean, "sha256"], "\n".join(d.hex() for d in data) + "\n").stdout.splitlines() != [hashlib.sha256(d).hexdigest() for d in data]:
        raise SystemExit("SHA-256 differs")
    return len(data)


def control(name: str, lean_dir: Path, lake: str) -> str:
    file, old, new = CONTROLS[name]
    with tempfile.TemporaryDirectory(dir=lean_dir.parents[1]) as folder:
        place = Path(folder) / "lean"
        shutil.copytree(lean_dir, place)
        config = place / "lakefile.toml"
        config.write_text(config.read_text().replace("../../afterglow/lean", str(lean_dir.parents[1] / "afterglow/lean")))
        (place / "lake-manifest.json").unlink(missing_ok=True)
        path = place / "CrustAncestry" / file
        text = path.read_text()
        if text.count(old) != 1:
            raise SystemExit(f"control {name}: the text to change occurs {text.count(old)} times")
        path.write_text(text.replace(old, new))
        done = run([lake, "build", "CrustAncestry"], cwd=place, ok=False)
        errors = re.findall(r"error: (CrustAncestry/\w+\.lean):(\d+)", done.stdout + done.stderr)
        if not done.returncode or not errors:
            raise SystemExit(f"control {name}: {done.stdout[-500:]}")
        lines = (place / errors[0][0]).read_text().splitlines()
        return next(m[1] for line in reversed(lines[:int(errors[0][1])]) if (m := re.match(r"(?:private )?(?:theorem|def)\s*(\S*)", line)))


def proofs(lean_dir: Path, lake: str) -> dict[str, Any]:
    text = ""
    for path in sorted((HERE / "lean").rglob("*.lean")):
        if (lean_dir / path.relative_to(HERE / "lean")).read_bytes() != path.read_bytes():
            raise SystemExit(f"{path.name} is not what was built")
        code = re.sub(r"/-.*?-/|--.*", "", path.read_text(), flags=re.S)
        if path.name != "CheckAxioms.lean":
            text += code
            if bad := re.search(r"\b(sorry|native_decide|unsafe|axiom|admit\s*$)\b", code, re.M):
                raise SystemExit(f"{path.name}: {bad[0]}")
    run([lake, "build"], cwd=lean_dir)
    said = run([lake, "env", "lean", "CheckAxioms.lean"], cwd=lean_dir).stdout
    count = re.search(r"(\d+) theorems, axioms within \[(.*)\]", said)
    assert count
    return {"theorems_written": len(re.findall(r"^(?:private )?theorem ", text, re.M)), "theorems_with_generated_ones": int(count[1]),
            "axioms_allowed": count[2].split(", "), "sorry": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("agave", "lean", "agave-tree", "lean-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--lake", default="lake")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    start, lean_dir = time.monotonic(), args.lean_dir.resolve()
    shown = proofs(lean_dir, args.lake)
    checker, tree = lean_dir / ".lake/build/bin/crust-ancestry-check", args.agave_tree.resolve()
    tools = [args.agave.resolve(), args.lean.resolve(), tree, checker]
    with ThreadPoolExecutor(3) as pool:
        chain, sums = pool.submit(real, tools), pool.submit(hashes, checker)
        broken = [pool.submit(damage, tools, part) for part in (0, 1)]
        made = list(pool.map(lambda seed: made_up(tree, checker, seed), SEEDS))
        controls = dict(zip(CONTROLS, pool.map(lambda name: control(name, lean_dir, args.lake), CONTROLS)))
        parts = [b.result() for b in broken]
        result = {
            "schema": "crust/afterglow/qualification/v2", "run_by": "the author", "proofs": shown, "real_chain": chain.result(),
            "damaged_receipts_refused": {k: sum(p.get(k, 0) for p in parts) for k in sorted({k for p in parts for k in p})},
            "made_up_blocks": {"blocks": BLOCKS * len(SEEDS), "links": sum(m["links"] for m in made), "accepted": sum(m["accepted"] for m in made),
                               "different": 0, "seeds": list(SEEDS), "agave_sha256": [m["sha256"] for m in made]},
            "sha256_cases": sums.result(),
            "proof_controls": {name: {"proof_fails_at": at} for name, at in controls.items()},
            "not_run": ["macOS", "ARM64", "hosted CI", "anyone but the author", "more than one validator", "slow finalization on a node", "a chain with skipped slots or forks"],
            "voting_authorized": False,
        }
    text, path = json.dumps(result, indent=1, ensure_ascii=False) + "\n", HERE / "qualification.json"
    if args.write:
        path.write_text(text)
    elif path.read_text() != text:
        raise SystemExit("qualification.json says something else")
    print(text, end="")
    print(f"{time.monotonic() - start:.0f} seconds", file=sys.stderr)


if __name__ == "__main__":
    main()
