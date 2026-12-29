#!/usr/bin/env python3
"""Local 38-case race verification & timing harness matching Kova's bench/build_vs_run/checks.py.

Uses exact pinned filter sources (01mf02/jaq 6ff4cef8, Enriquefft/zq 794f5443) and verifies
every generated input file against Kova's published SHA-256 digests.
"""
import argparse
import hashlib
import json
import os
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EXPECTED_SHA = {
    "huge.jsonl": "1dc4b4a476d943d021717b94e38e3b6cde54fceaeb588101d0c1b1b958909308",
    "huge_wide.jsonl": "7e700cc8ccc9001f2404457a726d0d56acbdb1b949529572c6d630255f9a3b73",
    "events.ndjson": "ca25d73500cfdbb3433aba9c949a497a42019a85e24788ba2d73484ad4b5a446",
    "array15m.json": "5953804a64bacc258fb5e09f4c6d46663cb25acbdb90eca970b05aaf0f0a4edc",
}
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C.UTF-8", "TZ": "UTC"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def blood_events():
    s1, s2, lines = 23, 17, []
    for i in range(1, 100001):
        s1, s2 = (s1 * 251 + 11) % 32749, (s2 * 241 + 7) % 32719
        r = s1 * 32719 + s2
        status = 500 if r % 10 == 0 else 404 if r % 5 == 0 else 200
        lines.append(
            f'{{"id":{i},"level":"{("info", "warn", "error", "debug")[r % 4]}","status":{status},'
            f'"ms":{r % 900 + 1},"user":"u{r % 99999:05}","path":"/api/v1/items/{r % 5000}",'
            f'"shard":{r % 64},"ok":{"true" if status == 200 else "false"},"message":"request {i} completed"}}'
        )
    return lines


def ensure_fixtures(workdir, spec_path):
    spec = json.loads(Path(spec_path).read_text())
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "tiny.json").write_text(spec["tinyJson"])
    (workdir / "defs.jq").write_bytes(b"def a: 0;\n" * 100000 + b"empty\n")
    (workdir / "bf.jq").write_text(spec["bfJq"])
    (workdir / "fib.bf").write_text(spec["fibBf"])

    huge = workdir / "huge.jsonl"
    if not huge.exists() or sha256_file(huge) != EXPECTED_SHA["huge.jsonl"]:
        sh = workdir / "huge.generator.sh"
        sh.write_text(spec["hugeSh"])
        subprocess.run(["bash", str(sh)], cwd=workdir, env={**ENV, "HUGE_LINES": "1000000"}, check=True)
    assert sha256_file(huge) == EXPECTED_SHA["huge.jsonl"], f"huge.jsonl sha mismatch: {sha256_file(huge)}"

    wide = workdir / "huge_wide.jsonl"
    if not wide.exists() or sha256_file(wide) != EXPECTED_SHA["huge_wide.jsonl"]:
        sh = workdir / "huge_wide.generator.sh"
        sh.write_text(spec["wideSh"])
        subprocess.run(["bash", str(sh)], cwd=workdir, env={**ENV, "HUGE_WIDE_LINES": "100000"}, check=True)
    assert sha256_file(wide) == EXPECTED_SHA["huge_wide.jsonl"], f"huge_wide.jsonl sha mismatch: {sha256_file(wide)}"

    events = workdir / "events.ndjson"
    array = workdir / "array15m.json"
    if not events.exists() or not array.exists() or sha256_file(events) != EXPECTED_SHA["events.ndjson"] or sha256_file(array) != EXPECTED_SHA["array15m.json"]:
        lines = blood_events()
        events.write_text("\n".join(lines) + "\n")
        array.write_text("[" + ",".join(lines) + "]\n")
    assert sha256_file(events) == EXPECTED_SHA["events.ndjson"]
    assert sha256_file(array) == EXPECTED_SHA["array15m.json"]

    cases = {
        "empty": (("-n", "empty"), "", 512),
        "bf-fib": (("-sRrf", str(workdir / "bf.jq"), str(workdir / "fib.bf")), "", 1),
        "defs": (("-n", "-f", str(workdir / "defs.jq")), "", 1),
    }
    for b in spec["benches"]:
        name = b["name"]
        q = spec["queries"][name]
        cases[name] = ((q + " | length",), f"{b['n']}\n", 1)
    cases.update({
        "zq-tiny": ((".a", str(workdir / "tiny.json")), "", 100),
        "zq-id": (("-c", ".id", str(huge)), "", 1),
        "zq-complex": (("-c", '{id: .id, mod3: (.id % 3), big: (.id > 7500000), kind: (.values // .meta // .data // "none" | type)}', str(huge)), "", 1),
        "zq-select": (("-c", "select(.id > 750000) | .id", str(huge)), "", 1),
        "zq-select-wide": (("-c", "select(.id > 75000)", str(wide)), "", 1),
        "blood-levels": (("-r", ".level", str(events)), "", 1),
        "blood-select": (("-c", "select(.status >= 400) | {id, level, ms}", str(events)), "", 1),
        "blood-array": (("-r", ".[] | select(.status >= 500) | .id", str(array)), "", 1),
    })
    assert len(cases) == 38, f"expected 38 cases, got {len(cases)}"
    return cases


def run_once(cmd, args, stdin_text, timeout=120):
    u0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.perf_counter()
    try:
        p = subprocess.run([*cmd, *args], input=stdin_text.encode(), capture_output=True, env=ENV, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, None, "timeout"
    wall = time.perf_counter() - t0
    u1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (u1.ru_utime - u0.ru_utime) + (u1.ru_stime - u0.ru_stime)
    if p.returncode != 0:
        return p.returncode, None, cpu, f"exit {p.returncode}: {p.stderr[:160].decode(errors='replace').strip()}"
    return 0, hashlib.sha256(p.stdout).hexdigest(), cpu, "ok"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default="/tmp/cq-race38-fixtures")
    parser.add_argument("--spec", default="/tmp/cq-race38-spec.json")
    parser.add_argument("--jq", default="/usr/bin/jq")
    parser.add_argument("--cq", required=True)
    parser.add_argument("--ref-cache", default="/tmp/cq-race38-fixtures/jq-ref.json")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--only", default="")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--out", default="")
    options = parser.parse_args()

    cases = ensure_fixtures(options.fixtures, options.spec)
    selected = [k.strip() for k in options.only.split(",") if k.strip()] if options.only else list(cases.keys())

    # Reference answers from jq (except defs, which jq rejects; spec answer is sha256(b"")).
    ref_path = Path(options.ref_cache)
    refs = json.loads(ref_path.read_text()) if ref_path.exists() else {}
    dirty_ref = False
    for key in selected:
        if key in refs:
            continue
        if key == "defs":
            refs[key] = {"sha256": hashlib.sha256(b"").hexdigest(), "jq_cpu_s": None, "source": "spec (jq rejects defs)"}
            dirty_ref = True
            continue
        args, stdin_text, _ = cases[key]
        rc, digest, cpu, status = run_once([options.jq], args, stdin_text, timeout=180)
        refs[key] = {"sha256": digest, "jq_cpu_s": round(cpu, 6) if cpu is not None else None, "status": status}
        dirty_ref = True
    if dirty_ref:
        ref_path.write_text(json.dumps(refs, indent=2))

    results = {}
    passed = 0
    for key in selected:
        args, stdin_text, count = cases[key]
        want = refs[key]["sha256"]
        cq_times = []
        jq_times = []
        last_status = None
        last_digest = None
        for r in range(options.repeats):
            rc, digest, cpu, status = run_once([options.cq], args, stdin_text, timeout=options.timeout)
            last_status, last_digest = status, digest
            if status != "ok" or digest != want:
                break
            cq_times.append(cpu)
            if options.repeats > 1 and key != "defs":
                jrc, jdigest, jcpu, jstatus = run_once([options.jq], args, stdin_text, timeout=options.timeout)
                if jstatus == "ok":
                    jq_times.append(jcpu)
        ok = last_status == "ok" and want is not None and last_digest == want and len(cq_times) == options.repeats
        if ok:
            passed += 1
        results[key] = {
            "ok": ok,
            "status": "correct" if ok else ("mismatch" if last_status == "ok" else last_status),
            "cq_sha256": last_digest,
            "ref_sha256": want,
            "cq_cpu_s": round(statistics.median(cq_times), 6) if cq_times else None,
            "jq_cpu_s": round(statistics.median(jq_times), 6) if jq_times else refs[key].get("jq_cpu_s"),
        }
    report = {
        "passed": passed,
        "total": len(selected),
        "repeats": options.repeats,
        "cq_binary": options.cq,
        "jq_binary": options.jq,
        "cases": results,
    }
    text = json.dumps(report, indent=2)
    if options.out:
        Path(options.out).write_text(text)
    print(f"PASSED {passed}/{len(selected)}")
    for k, v in results.items():
        cqs = f"{v['cq_cpu_s']*1000:.2f}ms" if v["cq_cpu_s"] is not None else "-"
        jqs = f"{v['jq_cpu_s']*1000:.2f}ms" if v["jq_cpu_s"] is not None else "-"
        print(f"  {k:16s} {v['status']:24s} cq={cqs:>10s}  jq={jqs:>10s}")


if __name__ == "__main__":
    main()
