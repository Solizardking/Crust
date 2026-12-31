"""Validate one localnet persistence receipt offline.

    python3 validate_receipt.py fixtures/synthetic-clean-restart
    python3 validate_receipt.py fixtures/synthetic-clean-restart --json

Exit status: 0 when the receipt is accepted, 1 when it is rejected, 2 when the
receipt could not be read. Nothing here opens a socket, starts a process, reads
the clock or writes a file.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import receipt_core as core


def load_receipt(path: pathlib.Path):
    try:
        return json.loads(path.read_bytes().decode("utf-8"))
    except FileNotFoundError:
        raise SystemExit("receipt not found: %s" % path)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit("receipt is not valid JSON: %s" % exc)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate a localnet persistence receipt offline.")
    parser.add_argument("fixture_dir", help="directory holding the receipt and the fixture bytes")
    parser.add_argument("--receipt", default=None, help="receipt path (default: <fixture_dir>/receipt.json)")
    parser.add_argument("--json", action="store_true", help="print the full verdict as JSON")
    parser.add_argument("--quiet", action="store_true", help="print nothing; exit status carries the verdict")
    args = parser.parse_args(argv)

    fixture_dir = pathlib.Path(args.fixture_dir)
    receipt_path = pathlib.Path(args.receipt) if args.receipt else fixture_dir / "receipt.json"
    receipt = load_receipt(receipt_path)
    verdict = core.validate(fixture_dir, receipt)

    if args.json:
        print(json.dumps(verdict, indent=2, sort_keys=True))
    elif not args.quiet:
        counts = verdict["counts"]
        print("receipt:  %s" % verdict["receipt_id"])
        print("class:    %s" % verdict["evidence_class"])
        print("verdict:  %s" % verdict["verdict"].upper())
        print(
            "checks:   %d total, %d pass, %d fail, %d not run"
            % (counts["checks"], counts["pass"], counts["fail"], counts["not_run"])
        )
        if verdict["failed_checks"]:
            print("failed:   %s" % ", ".join(verdict["failed_checks"]))
        if verdict["not_run_checks"]:
            print("not run:  %s" % ", ".join(verdict["not_run_checks"]))

    return 0 if verdict["verdict"] == "accept" else 1


if __name__ == "__main__":
    sys.exit(main())
