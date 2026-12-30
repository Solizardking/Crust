"""Compares ``reference.decode`` with Pyth's published SDK on the same account bytes.

    cargo build --release --locked --manifest-path sdk_reference/Cargo.toml
    python sdk_check.py sdk_reference/target/release/m22-sdk-decoder
"""
from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import FEED, MAX_AGE, PARTIAL, cases, decode, encode, random_calls              # noqa: E402

RANDOM = 4000


def main(program):
    calls = [call for _, call in cases()] + list(random_calls(random.Random("crust percolator m22 sdk"), RANDOM))
    lines = "".join(f"{call.data.hex()} {call.now}\n" for call in calls)
    answers = [json.loads(line) for line in subprocess.run([program], input=lines, text=True, capture_output=True, check=True).stdout.splitlines()]
    assert len(answers) == len(calls)
    seen, stricter = Counter(), Counter()
    for call, answer in zip(calls, answers):
        ours, theirs = decode(call.data), answer["decoded"]
        if ours is None:
            seen["refused by both" if theirs is None else "refused here only"] += 1
            if theirs is not None:                                    # each of these must have one of the stated reasons
                reason = ("not Full" if not theirs["full"] else "another length" if len(call.data) != 134 else "nonzero unused byte" if call.data[133] else None)
                assert reason, call
                stricter[reason] += 1
            continue
        assert theirs is not None and theirs.pop("full"), call
        assert theirs == {k: v.hex() if isinstance(v, bytes) else v for k, v in ours.items() if k not in ("discriminator", "variant")}, call
        seen["decoded alike"] += 1
        usable = ours["feed_id"].hex() == FEED and ours["publish_time"] + MAX_AGE >= call.now
        assert answer["usable_within_30_seconds"] == usable, call
        seen["the SDK alone would accept a time in the future"] += usable and ours["publish_time"] > call.now
    # Partial moves every later field by one byte. The SDK must find the same price there.
    moved = subprocess.run([program], input=f"{encode(variant=PARTIAL, price=1234567).hex()} 0\n", text=True, capture_output=True, check=True).stdout
    assert json.loads(moved)["decoded"]["price"] == 1234567 and not json.loads(moved)["decoded"]["full"]
    print(json.dumps({"schema": "crust/percolator-m22-sdk-check/v1", "sdk": "pyth-solana-receiver-sdk 1.1.0", "accounts": len(calls), **seen,
                      "refused_here_only_because": dict(sorted(stricter.items())), "differences": 0}, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
