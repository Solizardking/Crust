"""Run the actual Crust rules against synthetic application fixtures, offline."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from compiler.interp import call, load_module

CASES = {
    "asset": ("tokenized_asset", "admitTransfer", [
        ("allowlisted transfer", (False, True, True), True),
        ("unknown recipient", (False, True, False), False),
        ("paused mint", (True, True, True), False)]),
    "api": ("api_call", "servePayment", [
        ("no settled payment", (False, True, True, False), False),
        ("new exact payment", (True, True, True, False), True),
        ("payment already redeemed", (True, True, True, True), False),
        ("wrong quote", (True, False, True, False), False),
        ("expired quote", (True, True, False, False), False)]),
    "checkout": ("usdc_checkout", "fulfill", [
        ("exact USDC order", (True, True, True, True, 1000000, 1000000), True),
        ("wrong mint", (True, False, True, True, 1000000, 1000000), False),
        ("wrong merchant", (True, True, False, True, 1000000, 1000000), False),
        ("wrong order reference", (True, True, True, False, 1000000, 1000000), False),
        ("partial payment", (True, True, True, True, 999999, 1000000), False),
        ("not finalized", (False, True, True, True, 1000000, 1000000), False)]),
    "dvp": ("delivery_vs_payment", "bothLegs", [
        ("both legs", (True, True, True, True, True), True),
        ("cash leg fails", (True, True, True, False, True), False),
        ("seller didn't authorize", (False, True, True, True, True), False),
        ("quote mismatch", (True, True, True, True, False), False)]),
}


def run(names):
    rows = []
    for name in names:
        source, rule, cases = CASES[name]
        text = (ROOT / "chains" / "demos" / (source + ".crust")).read_text(encoding="utf-8")
        # These controlled, bundled fixtures place function declarations before
        # obligations. Run the same declarations that the spec sends to Lean.
        decls = text[text.index("  fn "):text.index("  obligation ")]
        rules = load_module(decls)
        for label, inputs, want in cases:
            got = call(rules, rule, *inputs)
            if got is not want:
                raise RuntimeError(f"{name}/{label}: wanted {want}, got {got!r}")
            row = {"demo": name, "case": label, "admitted": got}
            if name == "api":
                row["simulated_http_status"] = 200 if got else 402
            if name == "dvp":
                row["model_seller_debits"] = [call(rules, "debitForSettlement", got, 2, 2),
                                             call(rules, "debitForSettlement", got, 9, 9)]
            rows.append(row)
    return {"schema": "crust/solana-demo/v1", "mode": "synthetic-offline",
            "mainnet_executed": False, "cases_passed": len(rows), "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", choices=[*CASES, "all"])
    args = parser.parse_args()
    print(json.dumps(run(list(CASES) if args.demo == "all" else [args.demo]), indent=2))
