"""Deterministic IMP-08 receipt."""
import hashlib
import json

from .catalog import DATA, GENERATED_PYTHON, SOURCE, card, generated, native, search, validate

BASE_COMMIT = "51cc5d198bd567d684ab4f23488f94421ef79a0d"


def report():
    validate()
    backend = generated()
    cards = []
    for pair in DATA["pairs"]:
        a, b = card(pair["label"], native), card(pair["label"], backend)
        if a != b:
            raise ValueError("variant mismatch")
        cards.append(a)
    searches = {
        q: [p["label"] for p in search(q)]
        for q in ("", "alpha", "dlmm", "zeta", "no-such-pair")
    }
    unknown_refused = False
    try:
        card("NOPE/NOPE")
    except ValueError:
        unknown_refused = True
    canonical = json.dumps(DATA, sort_keys=True, separators=(",", ":"))
    return {
        "slot": "IMP-08",
        "issue": 1018,
        "base_commit": BASE_COMMIT,
        "crust_source_sha256_lf": hashlib.sha256(SOURCE.encode()).hexdigest(),
        "crust_source_bytes": len(SOURCE.encode()),
        "generated_python_bytes": len(GENERATED_PYTHON.encode()),
        "pairs_sha256_canonical": hashlib.sha256(canonical.encode()).hexdigest(),
        "pair_count": len(DATA["pairs"]),
        "cards": cards,
        "searches": searches,
        "unknown_pair_refused": unknown_refused,
        "read_only": "no execution, recommendation, trading signal, wallet, credential, network, or live data",
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
