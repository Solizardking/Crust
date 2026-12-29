"""Compare a reproduce.sh output directory against workload-v1 and environment-v1.

Usage: python3 benchmarks/ctc1-pinocchio/check_lock.py OUT_DIR [--report PATH]
Writes a report-v1 JSON and exits 1 on any mismatch. Offline; reads files only.
"""
import argparse, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def outcome_digest(cases):
    rows = [[c["index"], c["case"], c["accepted"], c["cu"]] for c in cases]
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def verdict_digest(cases):
    """CU-free accept/reject vector; must match across every implementation."""
    rows = [[c["index"], c["case"], c["accepted"]] for c in cases]
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def summarize(cases):
    acc = sorted(c["cu"] for c in cases if c["accepted"])
    rej = sorted(c["cu"] for c in cases if not c["accepted"])
    mid = lambda v: v[(len(v) - 1) // 2]
    return {"cases": len(cases), "accepted": len(acc), "rejected": len(rej),
            "accept_cu": [acc[0], mid(acc), acc[-1]], "reject_cu": [rej[0], mid(rej), rej[-1]]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    work = json.loads((HERE / "workload-v1.json").read_text())
    env = json.loads((HERE / "environment-v1.json").read_text())
    problems, artifacts = [], {}
    for rel, want in env["input_digests"].items():
        if sha(ROOT / rel) != want:
            problems.append(f"input changed: {rel}")
    runs = {"crust": ("comparison-3.json", "primary"),
            "pinocchio-3": ("comparison-3.json", "comparison"),
            "pinocchio-z": ("comparison-z.json", "comparison")}
    for name, (fname, key) in runs.items():
        elf = a.out / f"{name}.so"
        expect = work["artifacts"][name]
        status = "pass"
        if not elf.exists():
            status = "not-run"
            problems.append(f"{name}: artifact missing")
            artifacts[name] = {"status": status}
            continue
        cases = json.loads((a.out / fname).read_text())[key]["cases"]
        got = {"elf_bytes": elf.stat().st_size, "elf_sha256": sha(elf),
               "outcome_sha256": outcome_digest(cases),
               "verdict_sha256": verdict_digest(cases), **summarize(cases)}
        for field, value in got.items():
            if expect.get(field) != value:
                status = "failed"
                problems.append(f"{name}.{field}: expected {expect.get(field)}, got {value}")
        artifacts[name] = {"status": status, **got}
    verdicts = {v.get("verdict_sha256") for v in artifacts.values()}
    if len(verdicts) != 1 or verdicts != {work["verdict_sha256"]}:
        problems.append("semantic parity: accept/reject vectors differ across builds")
    # The Crust image must also replay identically in the opt-level=z run.
    z = json.loads((a.out / "comparison-z.json").read_text())["primary"]["cases"]
    if outcome_digest(z) != work["artifacts"]["crust"]["outcome_sha256"]:
        problems.append("crust: outcomes differ between the two comparison runs")
    report = {"schema": "crust/ctc1-report/v1", "workload": work["id"],
              "environment": env["id"], "status": "pass" if not problems else "failed",
              "artifacts": artifacts, "problems": problems,
              "claims_not_made": work["claims_not_made"]}
    text = json.dumps(report, indent=2)
    if a.report:
        a.report.write_text(text + "\n")
    print(text)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
