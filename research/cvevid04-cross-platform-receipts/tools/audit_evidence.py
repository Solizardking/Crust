"""Audit the digest claims in an evidence document against a checkout, and sort every claim into
exactly one of three buckets.

    python3 audit_evidence.py <evidence.json> --root <checkout> [--out manifest.json] \
        [--map key=path]... [--min-checked N]

Buckets:

  CHECKED-PASS   a digest field whose target file is present in the checkout and whose bytes hash
                 to the recorded value
  CHECKED-FAIL   a digest field whose target file is present but whose bytes do not match, or
                 whose recorded value is not a well-formed digest
  NO-EVIDENCE    a digest-shaped field with no target file in the checkout, so nothing can be
                 re-checked here. Recorded as absent evidence, never as a pass.

A digest field is any key containing sha256, _hash, hash_, or genesis_hash whose value is a hex
string. Two documented rules map a digest to the bytes it claims:

  --map key=path        explicit, and always wins
  <x>.files_sha256.<path>   the receipt states the repository path in the key itself

Nothing is guessed from file names: a digest with no mapping is NO-EVIDENCE, never a pass and
never a failure.

--min-checked N makes a run that re-checks fewer than N digests a failure. Without it a wrong
--root or a checkout missing the published files would report "0 checked, all absent" and exit 0,
which is the same output as a clean run against an empty directory. Callers that know how many
digests the checkout can support pass that number.

Exit codes: 0 every digest claim is either CHECKED-PASS or NO-EVIDENCE, nothing failing, and at
least --min-checked digests were actually re-checked; 1 otherwise; 2 the document cannot be read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

HEX = re.compile(r"^[0-9a-f]{8,128}$")
DIGEST_KEY = re.compile(r"(sha256|_hash|hash_|genesis_hash)", re.IGNORECASE)
FILE_VALUE = re.compile(r"^[\w./-]+\.(json|elf|so)$")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_files(obj, out):
    if isinstance(obj, dict):
        for v in obj.values():
            find_files(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_files(v, out)
    elif isinstance(obj, str) and FILE_VALUE.match(obj):
        out.append(obj)


def walk(obj, prefix=""):
    """Yield (key path, value). A dict of digests yields one entry per inner key, so a per-account
    digest map is not collapsed into its parent."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{prefix}.{k}" if prefix else k)
    else:
        yield prefix, obj


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("evidence")
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--map", action="append", default=[], help="key=relative/path override")
    ap.add_argument("--min-checked", type=int, default=0,
                    help="fail when fewer than N digests were re-checked against the checkout")
    args = ap.parse_args(argv)

    try:
        doc = json.load(open(args.evidence, encoding="utf-8"))
    except FileNotFoundError:
        print(f"EVIDENCE NOT FOUND: {args.evidence}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"EVIDENCE NOT JSON: {args.evidence}: {exc}", file=sys.stderr)
        return 2

    named = []
    find_files(doc, named)
    if named:
        print(f"files named in the document: {', '.join(sorted(set(named))[:8])}")
    overrides = dict(m.split("=", 1) for m in args.map)

    buckets = {"checked_pass": [], "checked_fail": [], "no_evidence": []}
    for key, value in walk(doc):
        # a digest key may be the leaf itself, or an ancestor of a per-item digest map
        if not DIGEST_KEY.search(key):
            continue
        if not isinstance(value, str) or not value.strip():
            continue
        if not HEX.match(value.lower()):
            # a digest in another encoding (base58 genesis hash, for example) is still a claim;
            # record it rather than dropping it silently
            buckets["no_evidence"].append(
                {"key": key, "recorded": value,
                 "why": "digest is not hex, so this tool cannot re-derive it"})
            continue
        leaf = key.split(".")[-1]
        target = overrides.get(key) or overrides.get(leaf)
        if target is None and ".files_sha256." in key:
            # the receipt itself states the repo path in the key: files_sha256.<path>
            target = key.split(".files_sha256.", 1)[1]
        if target is None:
            # No explicit mapping means we cannot say which bytes were hashed. Guessing from the
            # file names in the document would let a claim pass on the wrong file, so it is
            # recorded as absent evidence instead.
            buckets["no_evidence"].append(
                {"key": key, "recorded": value,
                 "why": "no --map entry names the file these bytes came from"})
            continue
        full = os.path.join(args.root, target)
        if not os.path.isfile(full):
            buckets["no_evidence"].append(
                {"key": key, "recorded": value, "target": target,
                 "why": "target file is not in the checkout"})
            continue
        got = sha256_file(full)
        if got == value.lower():
            buckets["checked_pass"].append({"key": key, "target": target, "sha256": got})
        else:
            buckets["checked_fail"].append(
                {"key": key, "target": target, "recorded": value, "derived": got})

    print("== digest audit")
    for row in buckets["checked_pass"]:
        print(f"CHECKED-PASS  {row['key']}  {row['target']}  {row['sha256'][:16]}...")
    for row in buckets["checked_fail"]:
        print(f"CHECKED-FAIL  {row['key']}  {row['target']}  recorded {row['recorded'][:16]}... "
              f"derived {row['derived'][:16]}...")
    for row in buckets["no_evidence"]:
        print(f"NO-EVIDENCE   {row['key']}  {row['why']}")

    print()
    total = sum(len(v) for v in buckets.values())
    print(f"{len(buckets['checked_pass'])} checked and passing, {len(buckets['checked_fail'])} "
          f"checked and failing, {len(buckets['no_evidence'])} with no evidence to check "
          f"({total} digest entries in the document)")

    if args.out:
        json.dump(buckets, open(args.out, "w", encoding="utf-8"), indent=1)
        print(f"manifest -> {args.out}")

    problems = []
    if buckets["checked_fail"]:
        problems.append(f"{len(buckets['checked_fail'])} digest(s) checked and failing")
    if len(buckets["checked_pass"]) < args.min_checked:
        problems.append(f"only {len(buckets['checked_pass'])} digest(s) re-checked against the "
                        f"checkout, fewer than the {args.min_checked} this package requires")
    if problems:
        print("AUDIT FAILED: " + "; ".join(problems))
        return 1
    print("AUDIT PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
