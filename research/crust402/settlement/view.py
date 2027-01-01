"""One payment from the permission to the delivery, and what each step rests on. Reads only, never pays.

    python view.py                # the made-up payment of the demo, as a table
    python view.py --json         # the same for a program

The status of a step is worked out here. A status in the input is refused, so nobody can write "confirmed" into it.
"""
import json
from hashlib import sha256
from pathlib import Path
import sys

import settlement as S

HERE = Path(__file__).resolve().parent
STATUS = {"simulated": "made-up numbers went through the model", "seen on a test network": "somebody looked at a test network and kept the answer",
          "repeated by somebody else": "another person found the same on another machine", "not run": "nobody has done this"}
STEPS = ("permission", "program", "invoice", "transfer", "delivery")


def story():
    """The one payment of the demo that ends well."""
    return {"made_up": True, "rules": vars(S.Rules(1, 7, 9, 600)), "permission": 1_000, "invoice": vars(S.Invoice(1, 1, 5, 7, 9, 250, 42, 111, 1_000)), "evidence": vars(S.Evidence(1, 111, 5, 7, 9, 250, True, False))}


def view(given):
    if set(given) != {"made_up", "rules", "permission", "invoice", "evidence"}:
        raise ValueError("unknown or missing fields. A status is never taken from the input")
    if given["made_up"] is not True:
        raise ValueError("there is no reader for the answer of a real network here yet, so a real payment cannot be shown")
    service, bill = S.Service(S.Rules(**given["rules"]), given["permission"]), S.Invoice(**given["invoice"])
    answers = [service.reserve(bill)]
    answers += [service.look(S.Evidence(**given["evidence"]))] if given["evidence"] else []
    answers += [service.deliver(bill.id)]
    paid, handed = len(answers) == 3 and answers[1] == 0, answers[-1] == 0
    rows = {
        "permission": ("simulated", f"{given['permission']:,} in all, at most {service.rules.most:,} for one invoice"),
        "program": ("not run", "no compiled program is part of this payment"),
        "invoice": ("simulated", f"{bill.amount:,} for resource {bill.resource}: {S.REASONS[answers[0]]}"),
        "transfer": ("simulated" if paid else "not run", "final, and it fits in all six things" if paid else "nothing that fits the invoice was shown"),
        "delivery": ("simulated" if handed else "not run", f"handed over once. {service.left:,} left in the permission" if handed else S.REASONS[answers[-1]]),
    }
    return {"schema": "crust/crust402-payment-view/v1", "label": S.LABEL, "on_a_network": False, "repeated_by_somebody_else": False,
            "rules_proved_in": {"file": "Settlement.lean", "sha256": sha256((HERE / "Settlement.lean").read_bytes()).hexdigest(), "scope": "a model. Not a program, not a network"},
            "status_words": STATUS, "steps": [{"step": name, "status": rows[name][0], "says": rows[name][1]} for name in STEPS]}


if __name__ == "__main__":
    got = view(story())
    if sys.argv[1:] == ["--json"]:
        print(json.dumps(got, indent=1))
    elif not sys.argv[1:]:
        print(f"{got['label'].capitalize()}. No payment was made.\n")
        print("\n".join(f"{r['step']:<12}{r['status']:<12}{r['says']}" for r in got["steps"]))
    else:
        raise SystemExit(__doc__)
