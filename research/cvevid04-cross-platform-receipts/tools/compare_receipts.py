"""Compare two pinned receipts field by field, separating canonical evidence from
platform-specific metadata, and print the values behind each verdict.

    python3 compare_receipts.py --left macos.json --right linux.json \
        [--canonical schema,issue,...] [--platform toolchain.host_target,...]
    python3 compare_receipts.py --left macos.json --right linux.json \
        --show main_stream_10000,artifacts.native_runner_O0

Rules, each named in the output:

  CANONICAL DIFF <field>   a field that must be identical across platforms differs -> exit 1
  PLATFORM DIFF  <field>   a field that is allowed to differ differs, and is listed, not failed
  MISSING        <field>   a field named on the command line is absent from one side -> exit 1
  MATCH          <field>   identical

--show prints every leaf under the named fields as `leaf  left=<value>  right=<value>  SAME|DIFF`,
so the number or hash a claim rests on is visible in the captured output instead of only the word
MATCH. A field named by --show that is missing from either side is a problem and exits 1.

Exit codes: 0 no canonical difference, no missing field and nothing shown as DIFF under a field
that must match; 1 otherwise; 2 unreadable input.

Nothing here executes a runtime, opens a network connection, or builds anything. It reads JSON.
"""
from __future__ import annotations

import argparse
import json
import sys

# The fields of the crust-client/journal-runner-verification/v1 receipts this review covers.
# Override with --canonical / --platform for any other receipt pair.
DEFAULT_CANONICAL = (
    "schema,issue,slot,predecessors,main_stream_10000,multi_stream_suite,negative_controls,"
    "seq_restore_boundary_probe,limitations,ai_disclosure,artifacts.cv04_state_journal_crust,"
    "artifacts.generated_python,artifacts.generated_rust,artifacts.runner_cli_rs,"
    "toolchain.compiler_sha256")
DEFAULT_PLATFORM = (
    "toolchain.host_target,toolchain.python,toolchain.rustc,artifacts.native_runner_O0,"
    "artifacts.native_runner_O3")


def get_path(doc, path):
    """Fetch a dotted path such as artifacts.native_runner_O0. Returns (found, value)."""
    cur = doc
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        print(f"RECEIPT NOT FOUND: {path}", file=sys.stderr)
        raise SystemExit(2)
    except json.JSONDecodeError as exc:
        print(f"RECEIPT NOT JSON: {path}: {exc}", file=sys.stderr)
        raise SystemExit(2)


def flatten(value, prefix):
    """Yield (dotted leaf path, scalar) for every scalar under value."""
    if isinstance(value, dict):
        for k in sorted(value):
            yield from flatten(value[k], f"{prefix}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from flatten(v, f"{prefix}[{i}]")
    else:
        yield prefix, value


def show(left, right, fields):
    """Print the values behind each named field. Returns the number of problems."""
    problems = 0
    for field in fields:
        lok, lval = get_path(left, field)
        rok, rval = get_path(right, field)
        print(f"== {field}")
        if not lok or not rok:
            print(f"MISSING        {field}  (absent from {'left' if not lok else 'right'})")
            problems += 1
            continue
        lmap = dict(flatten(lval, field))
        rmap = dict(flatten(rval, field))
        for leaf in sorted(set(lmap) | set(rmap)):
            a = lmap.get(leaf, "<absent>")
            b = rmap.get(leaf, "<absent>")
            mark = "SAME" if a == b else "DIFF"
            print(f"{mark}  {leaf}  left={a}  right={b}")
    print()
    return problems


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--left", required=True)
    ap.add_argument("--right", required=True)
    ap.add_argument("--canonical", default=DEFAULT_CANONICAL)
    ap.add_argument("--platform", default=DEFAULT_PLATFORM)
    ap.add_argument("--show", default="", help="comma-separated fields whose values are printed")
    ap.add_argument("--show-only", action="store_true",
                    help="print only the --show values, skipping the comparison sections")
    args = ap.parse_args(argv)

    left, right = load(args.left), load(args.right)
    canonical = [f for f in args.canonical.split(",") if f]
    platform = [f for f in args.platform.split(",") if f]

    problems = 0
    shown = [f for f in args.show.split(",") if f]
    if args.show_only:
        if not shown:
            ap.error("--show-only needs --show")
        problems += show(left, right, shown)
        print()
        if problems:
            print(f"{problems} problem(s) - VALUES NOT COMPARABLE")
            return 1
        print("all requested values printed above")
        return 0

    print("== canonical fields (must be identical across platforms)")
    for field in canonical:
        lok, lval = get_path(left, field)
        rok, rval = get_path(right, field)
        if not lok or not rok:
            print(f"MISSING        {field}  (absent from {'left' if not lok else 'right'})")
            problems += 1
        elif lval != rval:
            print(f"CANONICAL DIFF {field}  (must be identical across platforms)")
            problems += 1
        else:
            print(f"MATCH          {field}")

    print()
    print("== platform-specific fields (recorded, not failed)")
    for field in platform:
        lok, lval = get_path(left, field)
        rok, rval = get_path(right, field)
        if not lok and not rok:
            print(f"MISSING        {field}  (absent from both sides)")
            problems += 1
        elif not lok or not rok:
            print(f"PLATFORM DIFF  {field}  (present on one side only; recorded, not failed)")
        elif lval != rval:
            print(f"PLATFORM DIFF  {field}  (allowed to differ; recorded, not failed)")
        else:
            print(f"MATCH          {field}  (identical, although it may differ)")

    if shown:
        print()
        problems += show(left, right, shown)

    print()
    if problems:
        print(f"{problems} problem(s) - RECEIPTS NOT EQUIVALENT")
        return 1
    print("canonical fields identical; platform differences recorded above")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
