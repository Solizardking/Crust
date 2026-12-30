"""Ordinary local checkpoint continuation regression; no networking or votes."""
import argparse
import json
from research.cv15 import initial_snapshot_transfers, initial_snapshot_program


def run(program):
    checkpoints = (4, 8, 12)
    receipts = [initial_snapshot_transfers.run(program, checkpoints),
                initial_snapshot_program.run(program, checkpoints)]
    if [r["checkpoint_roundtrips"] for r in receipts] != [3, 3]:
        raise AssertionError("unexpected checkpoint count")
    if [r["bank_hash_matches"] for r in receipts] != [17, 17]:
        raise AssertionError("unexpected bank count")
    if any(r["voting"] or r["full_runtime_execution"] for r in receipts):
        raise AssertionError("unexpected scope")
    return {"schema": "crust/cv15/bounded-checkpoint-recovery/v1",
            "checkpoints": list(checkpoints), "clean_process_restore_roundtrips": 6,
            "bank_hash_matches": sum(r["bank_hash_matches"] for r in receipts),
            "represented_account_comparisons": sum(r["represented_account_comparisons"] for r in receipts),
            "receipts": receipts, "abrupt_crash_recovery": False,
            "full_runtime_execution": False, "independent_full_bank_hash_parity": False,
            "voting": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", required=True)
    print(json.dumps(run(p.parse_args().agave), sort_keys=True, indent=2))
