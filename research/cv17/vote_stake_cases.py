"""Random and boundary vote and stake accounts through Crust's decoders and the pinned Agave ones, on the same bytes.

    python -m research.cv17.vote_stake_cases --reference PATH/vote_state_reference [--count 2000] [--seed 1]

``vote_stake_reference.py`` compares the four accounts that were captured. Here the bytes are built, so they are no real accounts. The
reference gets the bytes only, never what Crust expects. Crust's decoder is narrower on purpose, so it may refuse what Agave reads, and
each such reason is counted. The two outcomes that fail are different fields, and Crust reading what Agave refuses. Reading an account
is not voting: nothing here processes a vote, computes effective stake or signs.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
from types import SimpleNamespace

from crust_sdk.app import address
from research.cv17 import stake_inventory, vote_state_inventory
from research.cv17.vote_state_inventory import UnsupportedVoteState

U64, I64 = (1 << 64) - 1, (1 << 63) - 1
EDGES = (0, 1, 2, 255, 256, 1 << 31, 1 << 32, I64, I64 + 1, U64 - 1, U64)
DECODERS = {"vote": (vote_state_inventory.decode, vote_state_inventory.VOTE, vote_state_inventory.SIZE),
            "stake": (stake_inventory.decode, stake_inventory.STAKE, stake_inventory.SIZE)}
DIFFERENT, ONLY_CRUST = "different fields", "read by Crust and refused by Agave"
BAD = (DIFFERENT, ONLY_CRUST)

u16, u32, u64, i64 = (struct.Struct(kind).pack for kind in ("<H", "<I", "<Q", "<q"))


def number(rng):
    return rng.choice(EDGES) if rng.random() < .4 else rng.getrandbits(rng.choice((8, 32, 64)))


def signed(rng):
    return rng.choice((0, 1, -1, I64, -I64 - 1)) if rng.random() < .4 else rng.getrandbits(64) - (1 << 63)


def option(value):
    return b"\0" if value is None else b"\1" + value


def rising(rng, count):
    return sorted(rng.sample(range(1 << 20), count)) if rng.random() < .8 else sorted(rng.sample([*EDGES, *range(1000, 1100)], count))


def vote(rng, votes=None, voters=None, credits=None, **odd):
    """A VoteStateV4 account that both should read, unless ``odd`` changes something."""
    votes = rng.randint(0, 31) if votes is None else votes
    voters = rng.randint(1, 4) if voters is None else voters
    credits = rng.randint(0, 64) if credits is None else credits
    slots, last, history = rising(rng, votes), 0, b""
    if odd.get("slots") == "falling":
        slots = slots[::-1]
    for epoch in rising(rng, credits):
        now = last + rng.getrandbits(20)
        history, last = history + u64(epoch) + (u64(last) + u64(now) if odd.get("order") == "falling" else u64(now) + u64(last)), now
    epochs = rising(rng, voters)
    if odd.get("epochs") == "falling":
        epochs = epochs[::-1]
    if odd.get("epochs") == "twice":
        epochs = [epochs[0]] * len(epochs)
    root = rng.choice([None, number(rng), slots[0] if slots else 0])
    body = [u32(odd.get("version", 3)), rng.randbytes(128),
            u16(odd.get("commission", rng.randint(0, 10_000))), u16(rng.choice((0, 1, 10_000))), u64(number(rng)),
            odd["bls"] if "bls" in odd else option(rng.choice((None, rng.randbytes(48)))),
            u64(odd.get("vote_count", votes)), *(bytes([rng.getrandbits(8)]) + u64(slot) + u32(odd.get("confirmations", max(1, votes - n))) for n, slot in enumerate(slots)),
            option(None if root is None else u64(root)),
            u64(odd.get("voter_count", voters)), *(u64(epoch) + rng.randbytes(32) for epoch in epochs),
            u64(credits), history, u64(number(rng)), i64(signed(rng))]
    data = b"".join(body)
    rest = vote_state_inventory.SIZE - len(data)
    return (data + (rng.randbytes(rest) if odd.get("rest") == "random" else bytes(max(rest, 0))))[:odd.get("size", vote_state_inventory.SIZE)]


def stake(rng, **odd):
    data = b"".join([u32(odd.get("version", 2)), u64(number(rng)), rng.randbytes(64), i64(signed(rng)), u64(number(rng)), rng.randbytes(64),
                     u64(number(rng)), u64(number(rng)), u64(number(rng)), rng.randbytes(8), u64(number(rng)), bytes([odd.get("flags", rng.randint(0, 1))])])
    return (data + (rng.randbytes(3) if odd.get("rest") == "random" else bytes(3)))[:odd.get("size", stake_inventory.SIZE)]


def cases(count, seed):
    """(name, kind, bytes). First each boundary, then ``count`` random accounts, then as many with a few bytes changed or cut off."""
    rng = random.Random(seed)
    for name, odd in {
        "no votes": {"votes": 0}, "31 votes": {"votes": 31}, "64 credit rows": {"credits": 64}, "one voter": {"voters": 1}, "64 voters": {"voters": 64, "votes": 0, "credits": 0},
        "random bytes after the state": {"rest": "random"}, "10,000 basis points": {"commission": 10_000},
        "10,001 basis points": {"commission": 10_001}, "65,535 basis points": {"commission": 65_535}, "votes in falling order": {"votes": 5, "slots": "falling"},
        "voters in falling order": {"voters": 4, "epochs": "falling"}, "one epoch twice": {"voters": 3, "epochs": "twice"}, "no voter": {"voters": 0}, "falling credits": {"credits": 9, "order": "falling"},
        "zero confirmations": {"votes": 3, "confirmations": 0}, "31 confirmations": {"votes": 3, "confirmations": 31}, "32 confirmations": {"votes": 3, "confirmations": 32},
        "32 votes": {"votes": 32}, "a flag of 2": {"bls": b"\2" + bytes(48)}, "more votes than bytes": {"vote_count": 1 << 40}, "more voters than bytes": {"voter_count": U64},
        **{f"version {n}": {"version": n} for n in (0, 1, 2, 4, 1 << 31)}, **{f"{n} bytes": {"size": n} for n in (0, 3, 4, 200, 1000, 3761)}}.items():
        yield name, "vote", vote(rng, **odd)
    for name, odd in {"flags 0": {"flags": 0}, "flags 1": {"flags": 1}, "flags 2": {"flags": 2}, "flags 255": {"flags": 255}, "random bytes after the state": {"rest": "random"},
                      **{f"version {n}": {"version": n} for n in (0, 1, 3, 1 << 31)}, **{f"{n} bytes": {"size": n} for n in (0, 4, 196, 197, 199)}}.items():
        yield name, "stake", stake(rng, **odd)
    for _ in range(count):
        kind = rng.choice(("vote", "stake"))
        yield "random", kind, {"vote": vote, "stake": stake}[kind](rng)
    for _ in range(count):
        kind = rng.choice(("vote", "stake"))
        data = bytearray({"vote": vote, "stake": stake}[kind](rng))
        for _ in range(rng.randint(1, 3)):                                      # most of the state is near the start
            data[rng.randrange(min(len(data), rng.choice((8, 200, 600, len(data)))))] = rng.choice((0, 1, 2, 127, 128, 255, rng.getrandbits(8)))
        yield "bytes changed", kind, bytes(data)


def crust(kind, data):
    decode, owner, _ = DECODERS[kind]
    try:
        state = decode(SimpleNamespace(owner=owner, executable=False, data=data))
    except UnsupportedVoteState as refused:
        return None, str(refused)
    return {name: value for name, value in state.items() if name not in ("decoded_bytes", "trailing_bytes")}, None


def judge(ours, why, theirs):
    if theirs.get("ok") is not True:
        return ONLY_CRUST if ours is not None else "refused by both"
    if ours is None:
        return f"read by Agave only: {why}"
    return "same" if ours == theirs["state"] else DIFFERENT


def compare(rows, binary):
    rows, key = list(rows), address(bytes(range(32)))
    raw = "".join(json.dumps({"kind": kind, "key": key, "data_hex": data.hex()}) + "\n" for _, kind, data in rows)
    answers = subprocess.run([str(Path(binary).resolve())], input=raw, text=True, capture_output=True, check=True, timeout=60).stdout.splitlines()
    if len(answers) != len(rows):
        raise RuntimeError("the reference gave another number of answers")
    results, bad, boundary = {}, [], {}
    for (name, kind, data), answer in zip(rows, map(json.loads, answers)):
        result = judge(*crust(kind, data), answer)
        results.setdefault(kind, Counter())[result] += 1
        if name not in ("random", "bytes changed"):
            boundary[f"{kind}: {name}"] = result
        if result in BAD and len(bad) < 5:
            bad.append({"name": name, "kind": kind, "result": result, "data_sha256": hashlib.sha256(data).hexdigest()})
    return results, bad, boundary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    rows = list(cases(args.count, args.seed))
    results, bad, boundary = compare(rows, args.reference)
    print(json.dumps({"schema": "crust/cv17-vote-stake-cases/v1", "reference": {"agave": "4.5.2", "vote_interface": "7.4.0", "stake_interface": "5.1.1"},
                      "seed": args.seed, "accounts": len(rows), "accounts_sha256": hashlib.sha256(b"".join(kind.encode() + data for _, kind, data in rows)).hexdigest(),
                      "results": {kind: dict(sorted(found.items())) for kind, found in sorted(results.items())}, "boundaries": boundary, "failures": bad,
                      "real_accounts": False, "effective_stake_computed": False, "stake_set_authenticated": False, "voting": False}, indent=1))
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
