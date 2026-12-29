"""Run the three ordinary offline initial-snapshot qualification fixtures.

This is a bounded regression runner, not full validator qualification.
No network, deployment, real assets or votes. Run against the locked local
Agave diagnostic executable from CV-15.
"""
import argparse
import hashlib
import json
from pathlib import Path

from research.cv14.m4 import replay as m4
from research.cv15.agave_runtime_observation import request
from research.cv15 import initial_snapshot_replay, initial_snapshot_transfers, initial_snapshot_program

EXPECTED = {
    "empty": (17, 5541),
    "transfers": (17, 5609),
    "program": (17, 5626),
}


def run(program):
    path = Path(program).resolve(strict=True)
    results = {
        "empty": initial_snapshot_replay.compare(m4.agave(path, request())[:-1]),
        "transfers": initial_snapshot_transfers.run(path),
        "program": initial_snapshot_program.run(path),
    }
    for name, result in results.items():
        observed = (result["bank_hash_matches"], result["represented_account_comparisons"])
        if observed != EXPECTED[name]:
            raise AssertionError(f"{name}: unexpected receipt counts {observed}")
        if not result["initial_reference_snapshot"]:
            raise AssertionError("initial snapshot scope changed")
        for field in ("later_reference_state_used_for_execution",
                      "later_reference_parent_hashes_used_for_execution",
                      "full_runtime_execution", "independent_full_bank_hash_parity", "voting"):
            if result[field] is not False:
                raise AssertionError(f"{name}: unexpected scope field {field}")
    return {
        "schema": "crust/cv15/bounded-qualification/v1",
        "reference": "Agave 4.5.2",
        "reference_executable_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "fixtures": results,
        "bank_hash_matches": sum(r["bank_hash_matches"] for r in results.values()),
        "represented_account_comparisons": sum(r["represented_account_comparisons"] for r in results.values()),
        "ordinary_signed_transactions": results["transfers"]["ordinary_signed_transfers"]
                                        + results["program"]["ordinary_signed_program_calls"],
        "full_runtime_execution": False,
        "independent_full_bank_hash_parity": False,
        "consensus_qualified": False,
        "voting": False,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(run(p.parse_args().agave), sort_keys=True, indent=2))
