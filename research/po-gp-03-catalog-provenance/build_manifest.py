#!/usr/bin/env python3
"""Build manifest.json from the pinned M8 receipts.

The manifest is the pin record: it holds the digest of every input it was
measured from. Rebuilding over an existing manifest is refused unless the
inputs still match, so a drift in the M8 files cannot silently rewrite history.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import provenance_core as core

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "manifest.json")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True,
                        help="directory holding research/percolator-oracle/m8")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--pin-commit", default=None,
                        help="override the recorded pin commit, for tests and for a new revision")
    parser.add_argument("--pin-ref", default=None,
                        help="override the recorded pin ref name")
    parser.add_argument("--force", action="store_true",
                        help="rewrite an existing manifest even when inputs changed")
    args = parser.parse_args(argv)

    inputs, missing = core.load(args.root)
    if missing:
        sys.stderr.write("missing pinned input(s): %s\n" % ", ".join(missing))
        return 2

    manifest = core.build_manifest(inputs, args.pin_commit, args.pin_ref)
    text = core.dump(manifest)

    if os.path.exists(args.out) and not args.force:
        with open(args.out, "r", encoding="utf-8") as handle:
            existing = json.load(handle)
        if existing.get("inputs") != manifest["inputs"]:
            changed = []
            old = {entry["key"]: entry for entry in existing.get("inputs", [])}
            for entry in manifest["inputs"]:
                prior = old.get(entry["key"])
                if prior is None:
                    changed.append("%s added" % entry["key"])
                elif prior.get("sha256") != entry["sha256"]:
                    changed.append("%s %s -> %s" % (entry["key"], prior.get("sha256"), entry["sha256"]))
            sys.stderr.write(
                "refusing to overwrite %s: the pinned inputs changed (%s).\n"
                "A pin change is a new manifest revision. Rerun with --force only "
                "after recording why.\n" % (args.out, ", ".join(changed) or "unrecorded"))
            return 3
        if text == core.dump(existing):
            sys.stderr.write("manifest is already current: %s\n" % args.out)
            return 0

    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(text)
    sys.stdout.write("wrote %s\n" % args.out)
    sys.stdout.write("%d inputs, %d counts, %d invariants, %d digests, %d missing pages\n" % (
        len(manifest["inputs"]), len(manifest["counts"]), len(manifest["invariants"]),
        len(manifest["digests"]), len(manifest["missing_pages"])))
    bad = [entry["name"] for entry in manifest["counts"] if entry["status"] == "mismatch"]
    bad += [entry["id"] for entry in manifest["invariants"] if entry["status"] == "mismatch"]
    if bad:
        sys.stderr.write("mismatch recorded in the manifest: %s\n" % ", ".join(sorted(bad)))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
