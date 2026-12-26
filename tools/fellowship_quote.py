#!/usr/bin/env python3
"""Read-only deployment quote calculator for fictitious local fixtures.

No RPC, signing, deploy, or treasury action. Network-dependent estimates
stay in a separate labeled file and are not computed here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "fellowship" / "deployment-quote.local.json"

SCHEMA = "crust-fellowship-deployment-quote/v1"
ACCOUNT_STORAGE_OVERHEAD = 128
# Labeled planning constant from the public deploying guide (October 2026
# mainnet illustration). Not a live RPC read.
LAMPORTS_PER_BYTE_RENT_EXEMPT = 5080
PROGRAM_ACCOUNT_DATA_LEN = 36
PROGRAMDATA_METADATA_LEN = 45
BUFFER_METADATA_LEN = 37
LAMPORTS_PER_SOL = 1_000_000_000


def rent_exempt_lamports(data_len: int, lamports_per_byte: int = LAMPORTS_PER_BYTE_RENT_EXEMPT) -> int:
    if data_len < 0:
        raise ValueError("data_len must be >= 0")
    return (ACCOUNT_STORAGE_OVERHEAD + data_len) * lamports_per_byte


def quote_program(elf_bytes: int, fee_lamports: int, lamports_per_byte: int = LAMPORTS_PER_BYTE_RENT_EXEMPT) -> dict:
    if elf_bytes < 0:
        raise ValueError("elf_bytes must be >= 0")
    program_len = PROGRAM_ACCOUNT_DATA_LEN
    programdata_len = PROGRAMDATA_METADATA_LEN + elf_bytes
    buffer_len = BUFFER_METADATA_LEN + elf_bytes
    program_rent = rent_exempt_lamports(program_len, lamports_per_byte)
    programdata_rent = rent_exempt_lamports(programdata_len, lamports_per_byte)
    buffer_rent = rent_exempt_lamports(buffer_len, lamports_per_byte)
    recoverable = program_rent + programdata_rent
    peak_working = recoverable + buffer_rent + fee_lamports
    return {
        "elf_bytes": elf_bytes,
        "accounts": {
            "program": {"data_len": program_len, "rent_exempt_lamports": program_rent},
            "programdata": {"data_len": programdata_len, "rent_exempt_lamports": programdata_rent},
            "buffer": {"data_len": buffer_len, "rent_exempt_lamports": buffer_rent, "temporary": True},
        },
        "recoverable_deposit_lamports": recoverable,
        "temporary_buffer_lamports": buffer_rent,
        "fee_lamports": fee_lamports,
        "peak_working_capital_lamports": peak_working,
        "locked_capital_lamports": recoverable,
        "notes": [
            "Buffer lamports are temporary working capital and are recoverable when the buffer is drained under loader-v3 rules.",
            "Program and programdata deposits are recoverable only under the relevant authority and close rules.",
            "Fees are not deposits.",
        ],
    }


def build_quote(fixture: dict) -> dict:
    constants = fixture["constants"]
    lamports_per_byte = int(constants["lamports_per_byte_rent_exempt"])
    fee = int(constants["fictitious_fee_lamports_per_program"])
    programs = []
    for row in fixture["programs"]:
        item = quote_program(int(row["elf_bytes"]), fee, lamports_per_byte)
        item["id"] = row["id"]
        item["label"] = row["label"]
        programs.append(item)
    return {
        "schema": SCHEMA,
        "status": "proposed",
        "kind": "local_fixture",
        "network_dependent": False,
        "fictitious": True,
        "constants": {
            "account_storage_overhead": ACCOUNT_STORAGE_OVERHEAD,
            "lamports_per_byte_rent_exempt": lamports_per_byte,
            "lamports_per_byte_source": constants["lamports_per_byte_source"],
            "program_account_data_len": PROGRAM_ACCOUNT_DATA_LEN,
            "programdata_metadata_len": PROGRAMDATA_METADATA_LEN,
            "buffer_metadata_len": BUFFER_METADATA_LEN,
            "fictitious_fee_lamports_per_program": fee,
        },
        "programs": programs,
        "limitations": [
            "Fictitious ELF sizes, not measured from a live cluster.",
            "Rent uses a labeled planning constant, not getMinimumBalanceForRentExemption.",
            "Does not include priority fees, extra accounts, or failed-transaction costs.",
            "Not a universal deployment price.",
        ],
    }


def canonical_bytes(payload: dict) -> bytes:
    return (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")


def load_fixture(path: Path = FIXTURE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--check", action="store_true", help="compare regenerated quote to the committed fixture output")
    parser.add_argument("--write", action="store_true", help="rewrite the fixture output section from inputs")
    args = parser.parse_args(argv)
    fixture = load_fixture(args.fixture)
    quote = build_quote(fixture)
    encoded = canonical_bytes(quote)
    if args.write:
        fixture["output"] = quote
        args.fixture.write_bytes(canonical_bytes(fixture))
        return 0
    if args.check:
        expected = fixture.get("output")
        if expected != quote:
            sys.stderr.write("fellowship quote fixture drifted from deterministic output\n")
            return 1
        sys.stdout.write(encoded.decode("utf-8"))
        return 0
    sys.stdout.write(encoded.decode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
