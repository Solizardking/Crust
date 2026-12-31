#!/usr/bin/env python3
"""Run every scenario through the lab, have the proved checker replay every decision, and write the gates.

    python3 qualify.py --lab PATH/crust-votor-lab --checker PATH/votor-lab-check           compare with the results here
    python3 qualify.py --lab ... --checker ... --write                                     write them
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scenarios import CONTROLS, SCENARIOS

HERE = Path(__file__).resolve().parent
SEEDS = range(1, 6)
sha = lambda raw: hashlib.sha256(raw).hexdigest()  # noqa: E731


def settings(name, seed):
    table = SCENARIOS if name in SCENARIOS else CONTROLS
    return {"seed": seed, "until_ms": 30000, **table[name][1]}


def simulate(lab, folder, name, seed):
    base = Path(folder) / f"{name}-{seed}"
    base.with_suffix(".json").write_text(json.dumps(settings(name, seed)))
    done = subprocess.run([lab, base.with_suffix(".json"), base.with_suffix(".trace")], capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise RuntimeError(f"{name} {seed}: {done.stderr[-400:]}")
    return json.loads(done.stdout), base.with_suffix(".trace")


def check(checker, trace):
    done = subprocess.run([checker, trace], capture_output=True, text=True, timeout=120)
    said = json.loads(done.stdout)
    if (done.returncode == 0) != (said["verdict"] == "accepted"):
        raise RuntimeError(f"{trace}: exit code and verdict differ")
    return said


def wrong(name, seed, report, said):
    """What this run should have shown and didn't."""
    want, sc, out = SCENARIOS[name][2], settings(name, seed), []
    final = {b: (slot, fast, made, seen) for b, slot, fast, made, seen in report["final_blocks"]}
    proved = set(said.get("final_fast", [])) | set(said.get("final_slow", []))
    need = {
        "the checker accepts it": said["verdict"] == "accepted",
        "less than 20% is faulty": said.get("under_20_percent_faulty") is True,
        "one chain": said.get("one_chain") is True and said.get("two_final_in_a_slot") is False,
        "every final block has its votes": bool(final) and set(final) <= proved,
    }
    alive = [n for n in report["nodes"] if not n["faulty"] and n["highest_final"] is not None]
    last = max(v[0] for v in final.values()) if final else 0
    for key, value in want.items():
        need[key] = {
            "fast": lambda: any(v[1] for v in final.values()),
            "slow_only": lambda: not any(v[1] for v in final.values()) and not said["final_fast"],
            "no_skips": lambda: not said["skip_certificates"],
            "skips": lambda: bool(said["skip_certificates"]) and bool(report["skipped_slots"]),
            "fallback": lambda: report["votes_by_kind"].get("notarize_fallback", 0) > 0 and report["votes_by_kind"].get("skip_fallback", 0) > 0,
            "progress": lambda: last > 16 and all(n["highest_final"] >= last - 8 for n in alive),
            "after": lambda: any(v[2] > value for v in final.values()),
            "quiet": lambda: not any(value[0] < v[3] < value[1] for v in final.values()),
            "restarts": lambda: sum(n["starts"] - 1 for n in report["nodes"]) == value,
            "faulty": lambda: len(report["nodes"]) - sum(not n["faulty"] for n in report["nodes"]) == len(sc["faulty"]),
        }[key]()
    return [k for k, ok in need.items() if not ok]


def edits(text):
    """Small lies about an accepted run. The checker must refuse every one."""
    head, _, body = text.partition("events\n")
    ev = body.split("\n")
    at = lambda f: next(i for i, e in enumerate(ev) if f(e))  # noqa: E731
    put = lambda i, *new: head + "events\n" + "\n".join(ev[:i] + list(new) + ev[i + 1:])  # noqa: E731
    n = at(lambda e: e.startswith("n "))
    who, block = ev[n].split()[1:]
    final = at(lambda e: e.startswith("F "))
    fw = ev[final].split()[1]
    yield "a skip vote in a slot that the node voted for", put(n, ev[n], f"s {who} 1")
    yield "a second notarize vote in a slot", put(n, ev[n], ev[n])
    yield "a finalize vote before any certificate", put(n, ev[n], f"F {who} 1")
    yield "a skip-fallback vote with nobody else skipping", put(n, ev[n], f"S {who} 1")
    yield "a notarize-fallback vote with no stake behind it", put(n, ev[n], f"N {who} {block}")
    yield "a finalize vote without the votes it needs", head + "events\n" + "\n".join(
        e for i, e in enumerate(ev) if i >= final or e.split()[:2] not in (["r", fw], ["c", fw]))
    yield "a vote received before it was signed", put(0, "r 0 9999", ev[0])
    yield "a vote for a block that isn't there", put(n, f"n {who} 9999")
    yield "a vote by a node that isn't there", put(n, f"n 63 {block}")
    yield "a block with another parent", text.replace("\nblock 2 1\n", "\nblock 2 0\n", 1)
    yield "an unknown event", put(n, f"q {who} 1")
    yield "another format", text.replace("/v1", "/v2", 1)
    yield "no events", head


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lab", required=True)
    p.add_argument("--checker", required=True)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    lab, checker = str(Path(a.lab).resolve()), str(Path(a.checker).resolve())
    rows, bad = {}, []
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(3) as pool:
        def run(job):
            name, seed = job
            report, trace = simulate(lab, folder, name, seed)
            raw = trace.read_bytes()
            again, _ = simulate(lab, folder, name, seed)
            if again != report or trace.read_bytes() != raw:
                raise RuntimeError(f"{name} {seed}: two runs differ")
            return name, seed, report, check(checker, trace), sha(raw)
        for name, seed, report, said, digest in pool.map(run, [(n, s) for n in (*SCENARIOS, *CONTROLS) for s in SEEDS]):
            row = {"seed": seed, "trace_sha256": digest, "votes": report["votes"], "votes_by_kind": report["votes_by_kind"], "blocks": report["blocks"],
                   "final_blocks": len(report["final_blocks"]), "skipped_slots": len(report["skipped_slots"]),
                   "simulated_wait_ms": report["wait_ms"], "verdict": said["verdict"]}
            if name in CONTROLS:
                fails = [k for k, v in CONTROLS[name][2].items() if said.get(k) != v]
                row.update({k: said[k] for k in ("line", "why", "one_chain", "under_20_percent_faulty") if k in said})
            else:
                fails = wrong(name, seed, report, said)
            row["failed"] = fails
            bad += [f"{name} {seed}: {x}" for x in fails]
            rows.setdefault(name, []).append(row)
        _, trace = simulate(lab, folder, "fast", 1)
        lies, refused = list(edits(trace.read_text())), []
        for what, text in lies:
            trace.write_text(text)
            verdict = check(checker, trace)["verdict"]
            refused.append({"edit": what, "verdict": verdict})
            if verdict == "accepted":
                bad.append(f"accepted: {what}")
    runs = [r for n in SCENARIOS for r in rows[n]]
    result = {"schema": "crust/votor-lab-results/v1", "runs": len(runs), "accepted": sum(r["verdict"] == "accepted" for r in runs),
              "decisions_checked": sum(r["votes"] for r in runs), "votes_by_kind": dict(sorted(sum((Counter(r["votes_by_kind"]) for r in runs), Counter()).items())),
              "scenarios": {n: {"what": SCENARIOS[n][0], "runs": rows[n]} for n in SCENARIOS},
              "controls": {n: {"what": CONTROLS[n][0], "runs": rows[n]} for n in CONTROLS}, "edited_traces": refused}
    text = json.dumps(result, indent=1) + "\n"
    print(f"{result['accepted']} of {result['runs']} runs accepted, {result['decisions_checked']:,} votes checked, "
          f"{sum(r['verdict'] != 'accepted' for r in refused)} of {len(refused)} edited traces refused, {len(bad)} problems")
    if bad:
        sys.exit("\n".join(bad))
    if a.write:
        (HERE / "results.json").write_text(text)
    elif (HERE / "results.json").read_text() != text:
        sys.exit("results.json is different")
    else:
        print("results.json is the same")


if __name__ == "__main__":
    main()
