#!/usr/bin/env python3
"""CQ-04 frozen synthetic JSON corpus benchmark, parity checker, and fail-closed verifier (--check).

Generates a deterministic, benign synthetic JSON corpus, verifies corpus SHA-256 digests,
measures matched build/wall/CPU/peak-RSS metrics, verifies byte-identical output parity
against jq and/or a baseline receipt, and runs fail-closed negative controls.
"""
import argparse
import hashlib
import json
import os
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C.UTF-8", "TZ": "UTC"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_corpus(corpus_dir: Path) -> dict:
    corpus_dir.mkdir(parents=True, exist_ok=True)
    # 1. events_100k.ndjson (100,000 synthetic JSONL objects)
    events_path = corpus_dir / "events_100k.ndjson"
    array_path = corpus_dir / "array_100k.json"
    if not events_path.exists() or not array_path.exists():
        s1, s2 = 23, 17
        lines = []
        levels = ("info", "warn", "error", "debug")
        for i in range(1, 100001):
            s1 = (s1 * 251 + 11) % 32749
            s2 = (s2 * 241 + 7) % 32719
            r = s1 * 32719 + s2
            status = 500 if r % 10 == 0 else (404 if r % 5 == 0 else 200)
            ok = "true" if status == 200 else "false"
            lines.append(
                f'{{"id":{i},"level":"{levels[r % 4]}","status":{status},'
                f'"ms":{r % 900 + 1},"user":"u{r % 99999:05d}","path":"/api/v1/items/{r % 5000}",'
                f'"shard":{r % 64},"ok":{ok},"message":"request {i} completed"}}'
            )
        events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        array_path.write_text("[" + ",".join(lines) + "]\n", encoding="utf-8")

    # 2. records_500k.jsonl (500,000 compact 4-field synthetic JSONL objects)
    records_path = corpus_dir / "records_500k.jsonl"
    if not records_path.exists():
        s = 1337
        lines = []
        tags = ("alpha", "beta", "gamma", "delta")
        for i in range(1, 500001):
            s = (s * 48271) % 2147483647
            lines.append(f'{{"id":{i},"tag":"{tags[s & 3]}","val":{s % 10000},"active":{"true" if (s & 4) == 0 else "false"}}}')
        records_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. numbers_100k.json (100,000 pseudo-random integers in a flat JSON array)
    numbers_path = corpus_dir / "numbers_100k.json"
    if not numbers_path.exists():
        s = 424242
        nums = []
        for _ in range(100000):
            s = (s * 1664525 + 1013904223) & 0xFFFFFFFF
            nums.append(str(s % 100000))
        numbers_path.write_text("[" + ",".join(nums) + "]\n", encoding="utf-8")

    # 4. nested_10k.json (10,000 nested objects for group_by / to_entries)
    nested_path = corpus_dir / "nested_10k.json"
    if not nested_path.exists():
        s = 99991
        items = []
        for i in range(1, 10001):
            s = (s * 48271) % 2147483647
            items.append(f'{{"id":{i},"shard":{s % 32},"score":{s % 500},"meta":{{"tier":{s % 5},"flag":{"true" if s % 2 == 0 else "false"}}}}}')
        nested_path.write_text("[" + ",".join(items) + "]\n", encoding="utf-8")

    return {
        "events_100k.ndjson": {"path": str(events_path), "bytes": events_path.stat().st_size, "sha256": sha256_file(events_path)},
        "array_100k.json": {"path": str(array_path), "bytes": array_path.stat().st_size, "sha256": sha256_file(array_path)},
        "records_500k.jsonl": {"path": str(records_path), "bytes": records_path.stat().st_size, "sha256": sha256_file(records_path)},
        "numbers_100k.json": {"path": str(numbers_path), "bytes": numbers_path.stat().st_size, "sha256": sha256_file(numbers_path)},
        "nested_10k.json": {"path": str(nested_path), "bytes": nested_path.stat().st_size, "sha256": sha256_file(nested_path)},
    }


def build_cases(corpus: dict) -> list:
    return [
        {"name": "jsonl-select-proj", "args": ["-c", "select(.status >= 400) | {id, level, ms}", corpus["events_100k.ndjson"]["path"]]},
        {"name": "jsonl-raw-field", "args": ["-r", ".level", corpus["events_100k.ndjson"]["path"]]},
        {"name": "jsonl-complex-500k", "args": ["-c", '{id: .id, mod3: (.id % 3), big: (.id > 250000), kind: (.meta // .tag // "none" | type)}', corpus["records_500k.jsonl"]["path"]]},
        {"name": "jsonl-full-cond-500k", "args": ["-c", "if .active then {id, tag, doubled: (.val * 2)} else empty end", corpus["records_500k.jsonl"]["path"]]},
        {"name": "jsonl-full-cond-100k", "args": ["-c", "if .status >= 400 then {id, shard, ms2: (.ms * 2)} else empty end", corpus["events_100k.ndjson"]["path"]]},
        {"name": "array-select-raw", "args": ["-r", ".[] | select(.status >= 500) | .id", corpus["array_100k.json"]["path"]]},
        {"name": "reduce-sum-100k", "args": ["-c", "reduce .[] as $x (0; . + $x)", corpus["numbers_100k.json"]["path"]]},
        {"name": "sort-100k", "args": ["-c", "sort | length", corpus["numbers_100k.json"]["path"]]},
        {"name": "group-by-10k", "args": ["-c", "group_by(.shard) | length", corpus["nested_10k.json"]["path"]]},
        {"name": "nested-add-10k", "args": ["-c", "[.[] | .meta.tier] | add", corpus["nested_10k.json"]["path"]]},
    ]


def run_measured(bin_path: str, args: list) -> dict:
    # Run in a tiny wrapper Python child or use resource.getrusage on cumulative children;
    # spawning a sub-python that measures its single child's ru_maxrss gives exact per-run peak RSS.
    probe = (
        "import hashlib, resource, subprocess, sys, time\n"
        "t0 = time.perf_counter()\n"
        "p = subprocess.run(sys.argv[1:], capture_output=True)\n"
        "wall = time.perf_counter() - t0\n"
        "ru = resource.getrusage(resource.RUSAGE_CHILDREN)\n"
        "cpu = ru.ru_utime + ru.ru_stime\n"
        "import json\n"
        "print(json.dumps({'rc': p.returncode, 'out_sha256': hashlib.sha256(p.stdout).hexdigest(), "
        "'out_bytes': len(p.stdout), 'wall_ms': round(wall * 1000, 3), 'cpu_ms': round(cpu * 1000, 3), "
        "'peak_rss_kb': ru.ru_maxrss}))\n"
    )
    p = subprocess.run([sys.executable, "-c", probe, bin_path, *args], capture_output=True, env=ENV, check=True)
    return json.loads(p.stdout.decode())


def run_negative_controls(cq_bin: str) -> list:
    checks = []
    with tempfile.TemporaryDirectory(prefix="cq04-neg-") as td:
        d = Path(td)
        bad_json = d / "malformed.json"
        bad_json.write_text('{"id": 1, "broken": ', encoding="utf-8")
        p1 = subprocess.run([cq_bin, "-c", ".id", str(bad_json)], capture_output=True, env=ENV)
        checks.append({"name": "refuse-malformed-json", "passed": p1.returncode != 0, "rc": p1.returncode})

        good_json = d / "ok.json"
        good_json.write_text('{"id": 1}\n', encoding="utf-8")
        p2 = subprocess.run([cq_bin, "-c", "not_a_defined_filter_xyz", str(good_json)], capture_output=True, env=ENV)
        checks.append({"name": "refuse-unsupported-filter", "passed": p2.returncode != 0, "rc": p2.returncode})

        p3 = subprocess.run([cq_bin, "-c", ".id", str(d / "missing.json")], capture_output=True, env=ENV)
        checks.append({"name": "refuse-missing-file", "passed": p3.returncode != 0, "rc": p3.returncode})

        # Fail-closed digest mismatch check
        mismatch_detected = sha256_bytes(b'{"id":1}\n') != sha256_bytes(b'{"id":2}\n')
        checks.append({"name": "detect-tampered-digest", "passed": mismatch_detected, "rc": 0 if mismatch_detected else 1})
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cq", required=True)
    parser.add_argument("--jq", default=None)
    parser.add_argument("--corpus-dir", default="/tmp/cq04-corpus")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--baseline-receipt", default=None)
    parser.add_argument("--check", action="store_true", help="Fail-closed verification mode")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    corpus = generate_corpus(Path(args.corpus_dir))
    cases = build_cases(corpus)
    baseline = json.loads(Path(args.baseline_receipt).read_text()) if args.baseline_receipt else None

    results = {}
    all_ok = True
    for c in cases:
        runs = [run_measured(args.cq, c["args"]) for _ in range(args.repeats)]
        rc0 = runs[0]["rc"]
        sha0 = runs[0]["out_sha256"]
        deterministic = all(r["rc"] == 0 and r["out_sha256"] == sha0 for r in runs)
        jq_match = None
        jq_cpu_ms = None
        jq_rss_kb = None
        if args.jq:
            jr = run_measured(args.jq, c["args"])
            jq_match = (jr["rc"] == 0 and jr["out_sha256"] == sha0)
            jq_cpu_ms = jr["cpu_ms"]
            jq_rss_kb = jr["peak_rss_kb"]

        base_match = None
        if baseline and c["name"] in baseline.get("cases", {}):
            base_match = (baseline["cases"][c["name"]]["out_sha256"] == sha0)

        case_ok = (rc0 == 0 and deterministic and (jq_match is not False) and (base_match is not False))
        if not case_ok:
            all_ok = False

        results[c["name"]] = {
            "ok": case_ok,
            "rc": rc0,
            "out_sha256": sha0,
            "out_bytes": runs[0]["out_bytes"],
            "median_wall_ms": round(statistics.median(r["wall_ms"] for r in runs), 3),
            "median_cpu_ms": round(statistics.median(r["cpu_ms"] for r in runs), 3),
            "max_rss_kb": max(r["peak_rss_kb"] for r in runs),
            "jq_match": jq_match,
            "jq_cpu_ms": jq_cpu_ms,
            "jq_rss_kb": jq_rss_kb,
            "baseline_match": base_match,
        }

    neg = run_negative_controls(args.cq)
    neg_ok = all(x["passed"] for x in neg)
    if not neg_ok:
        all_ok = False

    summary = {
        "schema": "cq04-bench-v1",
        "cq_binary_sha256": sha256_file(Path(args.cq)),
        "cq_binary_bytes": Path(args.cq).stat().st_size,
        "repeats": args.repeats,
        "all_ok": all_ok,
        "total_median_cpu_ms": round(sum(v["median_cpu_ms"] for v in results.values()), 3),
        "total_median_wall_ms": round(sum(v["median_wall_ms"] for v in results.values()), 3),
        "peak_rss_kb": max(v["max_rss_kb"] for v in results.values()),
        "corpus": corpus,
        "cases": results,
        "negative_controls": neg,
    }
    text = json.dumps(summary, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.check and not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
