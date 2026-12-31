"""Check counts and error parity in an extended replay, without contacting RPC."""
import json
from pathlib import Path
import sys


def summarize(data):
    r = data.get("receipt", data)
    sizes = {"counter": 4, "amm": 7, "token": 2, "vault": 2}
    if (r["schema"] != "crust/agave-suite/v1" or r["mode"] != "unsigned-loopback-simulation"
            or r["matched"] != r["cases"] or r["cases"] != 141
            or set(r["programs"]) != set(sizes)):
        raise ValueError("incomplete suite")
    summary = {"checked_debit": [141, r["max_units_consumed"]]}
    checked = rejected = 0
    for name, count in sizes.items():
        cases = r["programs"][name]["cases"]
        if len(cases) != count or len({c["label"] for c in cases}) != count:
            raise ValueError(name)
        for c in cases:
            if (c["expected"] != c["actual"] or c["state_checked"] is not (c["actual"] is None)
                    or type(c["units"]) is not int or c["units"] <= 0):
                raise ValueError((name, c["label"]))
            checked += int(c["state_checked"])
            rejected += int(c["actual"] is not None)
        summary[name] = [count, max(c["units"] for c in cases)]
    return dict(matched=sum(v[0] for v in summary.values()), cases_and_peak_cu=summary,
                extended_state_checks=checked, extended_error_only=rejected)


if __name__ == "__main__":
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_text())), indent=2))
