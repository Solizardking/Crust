"""Run the same synthetic fixture through one of four explicit target profiles."""
import argparse
from pathlib import Path
import json

from core import Evidence, PROFILES, Quote, State, Target, evaluate, lower

def preview(target, source):
    policy, _ = lower(source)
    profile = PROFILES[target]
    quote = Quote("sample-request", "sample-recipient")
    evidence = Evidence(target, "sample-receipt", quote.request, quote.recipient,
                        profile.asset, policy.amount, profile.evidence)
    state, first = evaluate(policy, target, quote, evidence, State())
    _, second = evaluate(policy, target, quote, evidence, state)
    return {"target": target.value, "mode": "fixture", "asset": profile.asset,
            "first": first, "repeat": second, "state_changed": state != State()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=[target.value for target in Target])
    args = parser.parse_args()
    source = Path(__file__).with_name("unlock.crust").read_text(encoding="utf-8")
    print(json.dumps(preview(Target(args.target), source), indent=2))

if __name__ == "__main__":
    main()
