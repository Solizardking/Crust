"""Compares the tower of `epoch_stakes/vote_intent.py` with Agave's own, vote by vote.

  cargo build --release --locked --manifest-path research/epoch-stakes/agave/Cargo.toml
  python3 research/epoch-stakes/tower_parity.py --reference PATH/crust-epoch-stakes-tower-reference --out research/epoch-stakes/tower-parity-receipt.json

The runs are made up from fixed seeds. Nothing is signed or sent, and there is no key here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from epoch_stakes.vote_intent import OfflineVoteIntentEngine  # noqa: E402

RUNS, VOTES = 2_000, 120
KEPT = 24  # runs whose last tower is written out in the receipt


def slots(seed: int) -> list[int]:
    """Mostly the next slot, sometimes a gap: a short one, or one that outlives part or all of the lockouts."""
    rng = random.Random(seed)
    at, found = rng.randrange(1_000), []
    odds = rng.choice(([1], [1, 1, 1, 2, 3], [1, 1, 1, 1, 4, 9, 20], [1, 1, 1, 1, 1, 1, 40, 700]))
    for _ in range(VOTES):
        at += rng.choice(odds)
        found.append(at)
    return found


def towers(run: list[int]) -> list:
    """What the engine holds after each vote."""
    engine = OfflineVoteIntentEngine.__new__(OfflineVoteIntentEngine)
    engine.root_slot, engine.tower = None, []
    found = []
    for slot in run:
        engine._apply_tower_vote(slot, "")
        found.append([engine.root_slot, [[e.slot, e.confirmation_count] for e in engine.tower]])
    return found


def compact(value) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    runs = [slots(seed) for seed in range(RUNS)]
    said = subprocess.run([args.reference], input="".join(json.dumps(r) + "\n" for r in runs), capture_output=True, text=True, check=True).stdout
    agave = [json.loads(line) for line in said.splitlines()]
    if [len(r) for r in agave] != [VOTES] * RUNS:
        raise SystemExit("the reference answered something else")
    digest, wrong, first, partly, roots = hashlib.sha256(), 0, None, 0, 0
    for run, theirs in zip(runs, agave):
        ours = towers(run)
        digest.update(compact(theirs))
        for n, (a, b) in enumerate(zip(ours, theirs)):
            if a != b:
                wrong += 1
                first = first or {"slots": run[: n + 1], "engine": a, "agave": b}
        sizes = [len(t[1]) for t in theirs]
        partly += sum(1 < b <= a for a, b in zip(sizes, sizes[1:]))
        roots += sum(a[0] != b[0] for a, b in zip(theirs, theirs[1:]))
    print(json.dumps({"votes": RUNS * VOTES, "different": wrong, "first": first}))
    if wrong:
        raise SystemExit("the towers differ")
    if args.out:
        args.out.write_text(json.dumps({
            "schema": "crust/epoch-stakes-tower-parity/v1",
            "what": "slots, confirmations and root of the tower after every vote, in vote_intent.py and in solana-vote-program 4.5.2",
            "runs": RUNS, "votes": RUNS * VOTES, "different": 0,
            "votes_that_removed_part_of_a_tower": partly, "votes_that_moved_the_root": roots,
            "agave_towers_sha256": digest.hexdigest(),
            "last_towers": {str(seed): agave[seed][-1] for seed in range(KEPT)},
            "not_compared": ["the 2/3 threshold and the switch proof of Agave's validator: the engine has neither", "where the ancestors of a slot come from", "a vote that a bank executes"],
            "reviewed_by_someone_else": False, "authorization": False,
        }, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
