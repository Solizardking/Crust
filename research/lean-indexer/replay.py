"""Replay the existing captured CV-STATE-01 fixture; no network or writes."""
import base64
import hashlib
import json
from pathlib import Path

from crust_sdk.indexer import Block, Index, Scope, Transaction, digest
from research.observer.wire import parse

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "research/cv_state_01/evidence"
# Pins are from the preserved local capture, not a mainnet RPC response.
PINS = {
    "blocks.json": "a80a9c2af90a2590f0b73cc1e0efcb445beb5589728fb8e78ce63141c561cf17",
    "agave.json": "8188d471e6b31dd45575a8500acff5ff33af5190918b8ae002ed90069999f3fc",
}


def load_capture(directory: Path = FIXTURE):
    return {name: (directory / name).read_bytes() for name in PINS}


def build_capture(raw_documents):
    documents = {}
    for name, pin in PINS.items():
        raw = raw_documents[name]
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("capture digest mismatch: " + name)
        documents[name] = json.loads(raw)
    events = documents["blocks.json"]["events"]
    answers = iter(documents["agave.json"]["answers"])
    blocks, pending, refused = [], [], 0
    for event in events:
        if set(event) == {"slot", "blockhash"}:
            slot = event["slot"]
            if any(s != slot for s, _ in pending):
                raise ValueError("included transaction slot mismatch")
            blocks.append(Block(slot, event["blockhash"], None, None, tuple(tx for _, tx in pending)))
            pending = []
        elif set(event) == {"transaction"}:
            answer = next(answers)
            raw = base64.b64decode(event["transaction"], validate=True)
            parsed = parse(raw)
            if answer["in_block"] is True:
                pending.append((answer["slot"], Transaction(parsed.signatures[0].hex(), hashlib.sha256(raw).hexdigest(), parsed.version)))
            elif answer["in_block"] is False and not pending and blocks and blocks[-1].slot == answer["slot"]:
                refused += 1
            else:
                raise ValueError("invalid simulation refusal position")
        else:
            raise ValueError("unknown capture event")
    if pending or next(answers, None) is not None or refused != 6:
        raise ValueError("capture scope mismatch")
    scope = Scope("3GQYoiRybvtYxREf95GzeJiVRWZBVViWxg2WMVmkmBjN", "confirmed-local",
                  tuple(range(5, 73)), tuple(len(b.transactions) for b in blocks), digest(PINS))
    if sum(scope.counts) != 162:
        raise ValueError("included scope mismatch")
    return Index(scope, tuple(blocks))


def main():
    index = build_capture(load_capture())
    output = index.receipt()
    output.update(capture_file_sha256=PINS, excluded_simulation_refusals=6)
    print(json.dumps(output, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

