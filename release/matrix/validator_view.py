"""The validator's receipts in one form. They were written at different times and each says things in its own way.

    python3 validator_view.py write      reads the receipts from git at the pinned commits, and writes validator.json
    python3 validator_view.py check      the same, and compares

Nothing is worked out here. Each number is taken from the place named in WHERE. What a receipt does not say is null, and never 0.
"""
import hashlib
import json
from pathlib import Path
import sys

import matrix

WHERE = {   # receipt -> how it was made, and where each number stands in it
    "research/cv17/block-replay-receipt.json": ("local replay of a private Agave node", {"blocks": "blocks.total_blocks", "transactions": "execution.transactions", "accounts": "slot_72_state_agreement.modeled_scope_accounts_total", "different": "execution.different",
                                                "refused": "execution.unsupported", "whole_bank_hash": "claims.whole_bank_hash_computed"}),
    "research/cv17/epoch-boundary-receipt.json": ("made up, in memory", {"blocks": "together.blocks", "transactions": "together.transactions", "accounts": "together.changed_accounts", "different": "different", "signatures_checked": "claims.signatures_checked",
                                                  "reference": "reference", "reference_program_sha256": "reference_executable_sha256"}),
    "research/cv17/hash-receipt.json": ("made up, in memory", {"transactions": "transactions", "accounts": "account_comparisons", "different": "differences", "signatures_checked": "signatures_checked", "reference": "reference", "reference_program_sha256": "reference_executable_sha256"}),
    "research/cv17/old-programs-receipt.json": ("made up, in memory", {"transactions": "transactions", "accounts": "account_comparisons", "different": "differences", "signatures_checked": "signatures_checked", "reference": "reference",
                                                "reference_program_sha256": "reference_executable_sha256"}),
    "research/cv17/coverage-receipt.json": ("a count of public transactions. None was run", {"transactions": "transactions", "refused": "something_else_is_missing"}),
    "research/afterglow-v2/evidence/receipt.json": ("certificates of a local node, checked in Lean", {"blocks": "ancestry.blocks", "reference": "protocol.certificate_form"}),
    "research/votor-localnet/evidence/crash-3/result.json": ("a private network of unchanged Agave validators", {"blocks": "blocks.in_ledgers"}),
}
FIELDS = ("reference", "reference_program_sha256", "blocks", "transactions", "accounts", "different", "refused", "whole_bank_hash", "signatures_checked")
NOT_MODELED = ["a public snapshot, read into the bank", "19 parts that transactions on Devnet need", "blocks that come from the network itself", "fork choice and leader schedule in a running Crust node", "the stakes of a public network for a certificate", "ARM64"]


def view(data=None):
    data = data or json.loads((matrix.HERE / "matrix.json").read_text())
    rows = []
    for track in data["tracks"]:
        for pin in track["pins"] if track["track"].startswith("Validator") else ():
            if pin["file"] not in WHERE:
                continue
            raw = matrix.read(pin["commit"], pin["file"])
            if raw is None or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise SystemExit(f"{pin['file']} is not the pinned one")
            kind, where = WHERE[pin["file"]]
            got = {field: matrix.value(json.loads(raw), where[field]) if field in where else None for field in FIELDS}
            if any(got[f] is None for f in where):
                raise SystemExit(f"{pin['file']} does not say {[f for f in where if got[f] is None]}")
            rows.append({**{k: pin[k] for k in ("file", "pull_request", "commit", "sha256")}, "schema": json.loads(raw).get("schema"), "kind": kind, **got, "by_somebody_else": "NOT RUN", "public_network": False, "votes": False})
    if {r["file"] for r in rows} != set(WHERE):
        raise SystemExit("a receipt has no pin in matrix.json")
    return {"schema": "crust/validator-receipts-view/v1", "day": data["day"], "null": "the receipt does not say", "receipts": rows, "not_modeled": NOT_MODELED, "public_voting": "DISABLED"}


if __name__ == "__main__":
    if sys.argv[1:] not in (["write"], ["check"]):
        raise SystemExit(__doc__)
    text, file = json.dumps(view(), indent=1) + "\n", matrix.HERE / "validator.json"
    if sys.argv[1] == "write":
        file.write_text(text)
    elif file.read_text() != text:
        raise SystemExit("validator.json is not what the receipts say")
    else:
        print(f"{len(WHERE)} receipts, and validator.json says what they say")
