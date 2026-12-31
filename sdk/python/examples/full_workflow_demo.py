"""Integrated offline, unsigned Crust SDK workflow demo.

Runs end-to-end from a checkout or clean install with zero network calls and zero keys:
  1. Compile a .crust program (examples/programs/agent_budget.crust)
  2. Prove the exact compiled ELF and every rule with Z3
  3. Build unsigned SDK instructions (create, open, spend)
  4. Simulate an ordinary accepted case and a refused attack case in LocalVm
  5. Decode account state via the IDL
  6. Export a deterministic proof + workflow evidence receipt JSON

Trust boundaries preserved:
  - Offline and unsigned: no keys are held, no signatures are created, no RPC is contacted.
  - LocalVm does not verify signatures; pass an attacker address as signer to test access rules.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

from crust_sdk import LocalVm, check_receipt, prove

SOURCE_PATH = Path(__file__).resolve().parents[3] / "examples" / "programs" / "agent_budget.crust"


def run(out_receipt: Path | None = None, say=print) -> dict:
    source = SOURCE_PATH.read_text()
    built = prove(source)
    diffs = check_receipt(source, built.receipt)
    assert not diffs, f"receipt self-check failed: {diffs}"

    vm = LocalVm(built)
    app = vm.app
    owner = vm.wallet("owner")
    agent = vm.wallet("agent")
    acct = vm.address("budget")

    opened = vm.send(
        app.create("Budget", acct, payer=owner),
        app.instruction("open", {"budget": acct, "owner": owner}, {"agent": agent, "limit": 100}),
    )
    assert opened.ok, opened.error

    accepted = vm.send(app.instruction("spend", {"budget": acct, "agent": agent}, {"amount": 60}))
    assert accepted.ok, accepted.error

    refused = vm.send(app.instruction("spend", {"budget": acct, "agent": agent}, {"amount": 50}))
    assert not refused.ok, "over-budget spend should have been refused"

    decoded = vm.read("Budget", acct)
    assert decoded["limit"] == 100 and decoded["spent"] == 60

    evidence = {
        "schema": "crust/sdk-workflow-demo/v1",
        "network_scope": "offline/local-vm",
        "program": built.name,
        "elf_bytes": len(built.elf),
        "elf_sha256": built.sha256,
        "proof_status": built.receipt["status"],
        "rules_proved": len(built.receipt["rules"]),
        "accepted_case": {"instruction": "spend", "amount": 60, "ok": accepted.ok, "cu": accepted.units},
        "refused_case": {"instruction": "spend", "amount": 50, "ok": refused.ok, "error": refused.error},
        "decoded_state": decoded,
        "trust_boundaries": [
            "offline and unsigned; no wallet keys held or network contacted",
            "LocalVm does not verify Ed25519 signatures",
            "independent proof checked via verify.program.prove_program (Z3 QF_LRA)",
        ],
        "receipt": built.receipt,
    }
    if out_receipt is not None:
        out_receipt.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    say(f"proved {built.name} ({len(built.elf)} B, sha256={built.sha256[:12]}), accepted spend=60 ({accepted.units} CU), refused spend=50 ({refused.error}), decoded spent={decoded['spent']}/{decoded['limit']}")
    return evidence


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    run(out)
