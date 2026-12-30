#!/usr/bin/env python3
"""Offline, read-only check for the payout-schedule correction proposal.

Prints accepted-award cohorts by payout date (payout_due when recorded, otherwise deadline)
and by work deadline, and checks that the wording inventory in PROPOSAL.md still matches the
checked-out tree. Standard library only. No network. Writes nothing.
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "bounties" / "ledger.json"

INVENTORY = [
    ("bounties/ledger.json", '"payout_deadline": "2026-12-30"'),
    ("bounty-site/public/claim.html", "payout deadline"),
    ("bounty-site/public/index.html", "payout deadline"),
    ("bounty-site/public/contribute.html", "payout deadline"),
    ("BOUNTIES.md", "payout deadline"),
    ("BOUNTIES.md", "each slot's own deadline"),
]


def main() -> int:
    raw = LEDGER.read_bytes()
    ledger = json.loads(raw)
    slots = ledger["slots"]
    accepted = [s for s in slots if s["status"] == "accepted"]
    payout = lambda s: s.get("payout_due") or s["deadline"]
    by_payout = collections.Counter(payout(s) for s in accepted)
    by_deadline = collections.Counter(s["deadline"] for s in accepted)
    status = collections.Counter(s["status"] for s in slots)
    print(f"ledger_sha256={hashlib.sha256(raw).hexdigest()}")
    print(f"slots={len(slots)} status={dict(sorted(status.items()))}")
    print(f"ledger_payout_deadline_field={ledger.get('payout_deadline')}")
    print("accepted by payout date:", dict(sorted(by_payout.items())))
    print("accepted by work deadline:", dict(sorted(by_deadline.items())))
    early = [s for s in accepted if payout(s) in ("2026-12-30", "2026-12-31")]
    print(f"dec30_31_payout_cohort: awards={len(early)} sol={sum(s['reward_sol'] for s in early):.2f} "
          f"contributors={len({s['contributor_id'] for s in early})}")
    differ = [(s["slot_id"], s["deadline"], s["payout_due"]) for s in accepted
              if s.get("payout_due") and s["payout_due"] != s["deadline"]]
    print("accepted slots whose payout_due differs from deadline:", differ)
    paid = [s["slot_id"] for s in slots if s["status"] == "paid" or s.get("tx_signature") or s.get("paid_at")]
    print(f"paid_or_with_payment_evidence={len(paid)}")
    missing = []
    for rel, needle in INVENTORY:
        text = (ROOT / rel).read_text()
        if needle not in text:
            missing.append((rel, needle))
    print(f"wording_inventory: {len(INVENTORY) - len(missing)}/{len(INVENTORY)} entries still present")
    for m in missing:
        print("  missing:", m)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
