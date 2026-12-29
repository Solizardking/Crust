"""CL-03: compare offline piggy-bank records without invoking either producer."""
# SPDX-License-Identifier: Apache-2.0
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from compiler import interp, ir  # noqa: E402

REVISION = "0da10870f7006baf75f5c2c35e82e911b9ebaa64"
PINS = {
    "examples/programs/piggy_bank.crust": "e7d2d2b437a1d190371c30fa5f2c1dfb8e0480ee43f9fb880da5375ab27b4c59",
    "research/crust-client/client.py": "85d4dbb948d58d6a2844fad8d1d5729626724d5f96c522b87fa51493b76326f2",
    "research/crust-client/transcripts.py": "0ac9dae0cb103bbc556832373575f463f1799e6ce1fd2424149a0d24b7b200de",
    "research/crust-client/candidate-transcript.json": "d81ac2aa6b23fa81c2394298ec7cef5944534a24ec221cf602afad801cd8adc3",
    "research/crust-client/reference-transcript.json": "993bbf0f298a37f15f3d3ec53c0fdc059ec648053b61154ac62f7ffddff818b4",
    "research/crust-client/receipt.json": "9877a457256d792d1dc13e70507d5f785139e7aabac6d6c72bb3d63fd34008f4"
}
CAP = 100
AMOUNTS = ("60", "50", "40", "0", "1", "18446744073709551615")
MODEL = (HERE / "transition.crust").read_bytes()
MODULE = interp.load_module(MODEL.decode("utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check_pin(name, raw, expected):
    if digest(raw) != expected:
        raise ValueError(f"{name}: SHA-256 differs from the pin for {REVISION}")


def canonical(value):
    """Exactly one LF. Keys sort within objects, arrays keep execution order."""
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def expect(obj, key, value, where):
    # In Python, True == 1 and 60 == 60.0. Neither is a valid type conversion here.
    if not isinstance(obj, dict) or key not in obj:
        raise ValueError(f"{where}: missing {key}")
    if type(obj[key]) is not type(value) or obj[key] != value:
        raise ValueError(f"{where}: {key} expected {value!r}, got {obj[key]!r}")


def load_record(raw, label, producer=None):
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc
    if producer is not None:
        expect(doc, "schema", "crust-client/account-transcript/v1", label)
        expect(doc, "producer", producer, label)
        expect(doc, "fixture", "piggy-bank-v1", label)
        if set(doc) != {"schema", "producer", "fixture", "steps"}:
            raise ValueError(f"{label}: unexpected transcript fields")
    else:
        expect(doc, "schema", "crust-client/local-replay/v1", label)
        expect(doc, "source_sha256", PINS["examples/programs/piggy_bank.crust"], label)
        expect(doc, "reference_agreement", len(AMOUNTS), label)
        expect(doc.get("final_account"), "cap", CAP, label)
    rows = doc.get("steps")
    if not isinstance(rows, list) or len(rows) != len(AMOUNTS):
        raise ValueError(f"{label}: expected exactly {len(AMOUNTS)} ordered steps")
    return doc


def compare(candidate, reference, receipt):
    """Compare each stream to the same independently derived transition, in order."""
    left = load_record(candidate, "candidate", "local-crust-litesvm")
    right = load_record(reference, "reference", "python-integer-reference")
    log = load_record(receipt, "receipt")
    saved = 0
    output = []
    for index, amount in enumerate(AMOUNTS):
        accepted = interp.call(MODULE, "fits", saved, int(amount), CAP)
        after = interp.call(MODULE, "advance", saved, int(amount), CAP)
        for label, source in (("candidate", left), ("reference", right), ("receipt", log)):
            row = source["steps"][index]
            where = f"{label} step {index + 1}"
            expect(row, "amount", amount, where)
            expect(row, "accepted", accepted, where)
            if label == "receipt":
                expect(row, "before", saved, where)
                expect(row, "after", after, where)
            else:
                expect(row, "saved", after, where)
                if set(row) != {"amount", "accepted", "saved"}:
                    raise ValueError(f"{where}: unexpected fields")
        output.append(dict(step=index + 1, before=saved, amount=amount,
                           accepted=accepted, saved=after))
        saved = after
    expect(log.get("final_account"), "saved", saved, "receipt final account")
    return output


def report(tree):
    files = {}
    for name, sha in PINS.items():
        raw = (tree / name).read_bytes()
        check_pin(name, raw, sha)
        files[Path(name).name] = raw
    rows = compare(files["candidate-transcript.json"], files["reference-transcript.json"],
                   files["receipt.json"])
    return {
        "scope": "CL-03 fixed synthetic records only",
        "input_revision": REVISION,
        "input_sha256": PINS,
        "checker_sha256": digest(Path(__file__).read_bytes()),
        "transition_sha256": digest(MODEL),
        "transition_ir_sha256": digest(ir.dumps(ir.lower_module(MODULE, {})).encode("utf-8")),
        "normalized_sha256": digest(canonical(rows)),
        "matched_steps": len(rows),
        "steps": rows,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tree", type=Path, help="local root containing the six pinned #556 files")
    p.add_argument("--check", action="store_true", help="compare against observed.json byte for byte")
    args = p.parse_args()
    try:
        output = (json.dumps(report(args.tree), sort_keys=True, indent=2) + "\n").encode("utf-8")
        if args.check:
            if output != (HERE / "observed.json").read_bytes():
                raise ValueError("run differs from observed.json")
            print(f"PASS {len(AMOUNTS)} ordered steps, report SHA-256 {digest(output)}")
        else:
            sys.stdout.buffer.write(output)
    except (OSError, ValueError) as exc:
        p.exit(1, f"CL-03: {exc}\n")


if __name__ == "__main__":
    main()
