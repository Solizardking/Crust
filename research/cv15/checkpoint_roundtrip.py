"""Offline checkpoint roundtrip for the bounded research-bank fixtures.

Only locally generated ordinary state is accepted by the caller. A separate
Python process restores and reserializes the checkpoint, then the caller
continues its existing reference comparison from the restored state.
This checks checkpoint portability, not abrupt process-death recovery.
"""
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from research.cv15.authenticated_bank import AuthenticatedBank
from research.cv15.durable_checkpoint import publish
from research.cv15.snapshot_bank_hash import lattice


def verify_checkpoint(checkpoint):
    bank = AuthenticatedBank.restore(checkpoint["bank"])
    if bank.digest() != checkpoint["bank"]["state_sha256"]:
        raise AssertionError("restored application digest differs")
    if len(checkpoint["parents"]) != checkpoint["slot"] + 1:
        raise AssertionError("checkpoint height differs")
    state = checkpoint["state"]
    words = lattice(state.values())
    outer = hashlib.sha256(bytes.fromhex(checkpoint["prior_parent"]) +
                           struct.pack("<Q", checkpoint["signatures"]) +
                           bytes.fromhex(checkpoint["last_blockhash"])).digest()
    digest = hashlib.sha256(outer + struct.pack("<1024H", *words)).hexdigest()
    if digest != checkpoint["parents"][-1]:
        raise AssertionError("represented bank commitment differs")
    return {**checkpoint, "bank": bank.snapshot()}


def roundtrip(bank, state, seed, parents, slot, prior_parent, signatures, last_blockhash):
    checkpoint = {"bank": bank.snapshot(), "state": state,
                  "seed": [x.hex() for x in seed], "parents": [x.hex() for x in parents],
                  "slot": slot, "prior_parent": prior_parent.hex(),
                  "signatures": signatures, "last_blockhash": last_blockhash.hex()}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "checkpoint.json"
        publish(path, checkpoint)
        result = subprocess.run([sys.executable, "-B", "-m", "research.cv15.checkpoint_roundtrip", str(path)],
                                check=True, capture_output=True, text=True, timeout=120)
        restored = json.loads(result.stdout)
    if restored != checkpoint:
        raise AssertionError("clean-process restored checkpoint differs")
    return (AuthenticatedBank.restore(restored["bank"]), restored["state"],
            [bytes.fromhex(x) for x in restored["seed"]],
            [bytes.fromhex(x) for x in restored["parents"]])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: checkpoint_roundtrip CHECKPOINT")
    print(json.dumps(verify_checkpoint(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))),
                     sort_keys=True))
