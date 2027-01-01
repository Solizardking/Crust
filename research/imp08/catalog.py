"""IMP-08 read-only fictional pair catalog.

Search and educational cards only. No execution, recommendation,
trading signal, wallet, credential, network, or live data anywhere.
"""
import json
from pathlib import Path

from compiler.codegen_py import generate_python
from compiler.interp import call, load_module

HERE = Path(__file__).parent
SOURCE = (HERE / "pairs.crust").read_text(encoding="utf-8")
MODULE = load_module(SOURCE)
GENERATED_PYTHON = generate_python(MODULE, {})
DATA = json.loads((HERE / "pairs.json").read_text(encoding="utf-8"))

VENUE_CODES = {
    "fictional-cpmm": 1,
    "fictional-clmm": 2,
    "fictional-whirlpool": 3,
    "fictional-dlmm": 4,
}
DISCLAIMER = "Fictional educational card. Not a live market, quote, or recommendation."


def native(name, *args):
    return call(MODULE, name, *args)


def generated():
    namespace = {}
    exec(GENERATED_PYTHON, namespace)
    return lambda name, *args: namespace[name](*args)


def validate(data=DATA):
    labels = [p["label"] for p in data["pairs"]]
    if len(labels) != len(set(labels)):
        raise ValueError("duplicate pair label")
    for pair in data["pairs"]:
        if pair["venue"] not in VENUE_CODES:
            raise ValueError(f"unknown venue {pair['venue']}")
        if not native("valid_card", VENUE_CODES[pair["venue"]], pair["fee_bps"],
                      pair["spacing"], pair["decimals"]):
            raise ValueError(f"invalid card {pair['label']}")
    return True


def search(query="", venue=None):
    """Deterministic substring search over label and venue, catalog order."""
    q = query.strip().lower()
    results = []
    for pair in DATA["pairs"]:
        if venue and pair["venue"] != venue:
            continue
        if q and q not in pair["label"].lower() and q not in pair["venue"].lower():
            continue
        results.append(pair)
    return results


def card(label, run=native):
    for pair in DATA["pairs"]:
        if pair["label"].lower() == label.strip().lower():
            code = VENUE_CODES[pair["venue"]]
            return {
                "label": pair["label"],
                "venue": pair["venue"],
                "venue_code": code,
                "fee_bps": pair["fee_bps"],
                "fee_ppm": run("fee_ppm", pair["fee_bps"]),
                "fee_tier": run("fee_tier", pair["fee_bps"]),
                "spacing": pair["spacing"],
                "decimals": pair["decimals"],
                "checksum": run("card_checksum", code, pair["fee_bps"],
                                pair["spacing"], pair["decimals"]),
                "lesson": pair["lesson"],
                "provenance": DATA["provenance"],
                "disclaimer": DISCLAIMER,
            }
    raise ValueError(f"unknown fictional pair: {label}")


def render_card(label, run=native):
    c = card(label, run)
    lines = [
        f"{c['label']}  ({c['venue']})",
        f"fee {c['fee_bps']} bps ({c['fee_ppm']} ppm, tier {c['fee_tier']}) · "
        f"spacing {c['spacing']} · decimals {c['decimals']} · checksum {c['checksum']}",
        c["lesson"],
        c["disclaimer"],
    ]
    return "\n".join(lines)
