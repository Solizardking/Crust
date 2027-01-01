#!/usr/bin/env python3
"""Paired, shuffled, multi-repeat benchmark: cq-full vs jq 1.7 on the committed 38-case corpus.

Peak RSS and child CPU are read through the tiny rsswrap.c launcher (gcc -O2 -o rsswrap rsswrap.c),
because a child's wait4 ru_maxrss is at least the parent's high-water mark, which would mask small engines.

Reuses fixture generation and case definitions from research/crust-query/full/race38_local.py
unchanged (imported), so inputs and expected digests are identical to the committed harness.
Per run: wall time (perf_counter around spawn+wait), user+sys CPU and peak RSS of that one
child via os.wait4 -> rusage. Each repeat shuffles case order; within each pair the engine
order is randomized. Correctness is re-checked on every timed run against the reference digest.
"""
import argparse, fcntl, hashlib, json, math, os, platform, random, statistics, subprocess, sys, time
from pathlib import Path

WRAP = None  # optional tiny rsswrap launcher path; when set, child peak RSS/CPU come from it

def run_child(argv, stdin_bytes, timeout):
    """Spawn argv, feed stdin, capture stdout; measure wall, child CPU and child peak RSS via os.wait4."""
    import selectors
    t0 = time.perf_counter()
    rfd = None
    wfd = None
    if WRAP:
        rfd, wfd = os.pipe()
        env = dict(ENV, RSSWRAP_FD=str(wfd))
        p = subprocess.Popen([WRAP, *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, pass_fds=(wfd,))
        os.close(wfd)
    else:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV)
    out = bytearray(); timed_out = False
    sel = selectors.DefaultSelector()
    os.set_blocking(p.stdin.fileno(), False); os.set_blocking(p.stdout.fileno(), False)
    sel.register(p.stdout, selectors.EVENT_READ, "out")
    view = memoryview(stdin_bytes); sent = 0
    if len(stdin_bytes): sel.register(p.stdin, selectors.EVENT_WRITE, "in")
    else: p.stdin.close()
    deadline = t0 + timeout
    open_out = True
    while open_out:
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            timed_out = True; p.kill(); 
        for key, _ in sel.select(timeout=max(0.0, min(remaining, 1.0)) if not timed_out else 0.1):
            if key.data == "out":
                chunk = os.read(p.stdout.fileno(), 1 << 20)
                if chunk: out += chunk
                else:
                    sel.unregister(p.stdout); open_out = False
            else:
                try:
                    sent += os.write(p.stdin.fileno(), view[sent:sent + (1 << 20)])
                except BrokenPipeError:
                    sent = len(view)
                if sent >= len(view):
                    sel.unregister(p.stdin); p.stdin.close()
        if timed_out and not open_out: break
    sel.close()
    _, st, ru = os.wait4(p.pid, 0)
    wall = time.perf_counter() - t0
    p.stdout.close()
    cpu = ru.ru_utime + ru.ru_stime; rss = ru.ru_maxrss
    if WRAP:
        txt = b""
        while True:
            ch = os.read(rfd, 4096)
            if not ch: break
            txt += ch
        os.close(rfd)
        kv = dict(x.split("=") for x in txt.decode().split())
        rss = int(kv["RSSKB"]); cpu = int(kv["CPU_US"]) / 1e6
    return {"exit": os.waitstatus_to_exitcode(st), "status": "timeout" if timed_out else "ok", "stdout": bytes(out),
            "wall_s": wall, "cpu_s": cpu, "maxrss_kb": rss}

def pct(xs, q):
    xs = sorted(xs)
    if len(xs) == 1: return xs[0]
    pos = (len(xs) - 1) * q
    lo = math.floor(pos); hi = math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--cq", required=True)
    ap.add_argument("--jq", default="/usr/bin/jq")
    ap.add_argument("--fixtures", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--refs", required=True)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rsswrap", default="")
    o = ap.parse_args()
    global WRAP
    WRAP = o.rsswrap or None
    sys.path.insert(0, str(Path(o.repo) / "research/crust-query/full"))
    import race38_local as H
    global ENV; ENV = H.ENV
    cases = H.ensure_fixtures(o.fixtures, o.spec)
    refs = json.loads(Path(o.refs).read_text())
    engines = {"cq": [o.cq], "jq": [o.jq]}
    rng = random.Random(o.seed)
    raw = []
    names = list(cases)
    # warm the page cache once per fixture set (untimed correctness-neutral read)
    for f in Path(o.fixtures).glob("*.json*"):
        f.read_bytes()
    for rep in range(o.repeats):
        order = names[:]; rng.shuffle(order)
        for key in order:
            args, stdin_text, _ = cases[key]
            pair = ["cq"] if key == "defs" else ["cq", "jq"]
            rng.shuffle(pair)
            for pos, eng in enumerate(pair):
                rec = run_child([*engines[eng], *args], stdin_text.encode(), o.timeout)
                rc = rec["exit"]
                timed_out = rec["status"] == "timeout"
                out = rec["stdout"]
                wall = rec["wall_s"]
                ru_cpu = rec["cpu_s"]
                ru_rss = rec["maxrss_kb"]
                digest = hashlib.sha256(out).hexdigest() if rc == 0 and not timed_out else None
                raw.append({"repeat": rep, "case": key, "engine": eng, "pair_pos": pos, "exit": rc,
                            "status": "timeout" if timed_out else ("ok" if rc == 0 else f"exit {rc}"),
                            "sha256": digest, "matches_ref": digest == refs[key]["sha256"],
                            "wall_s": round(wall, 6), "cpu_s": round(ru_cpu, 6),
                            "maxrss_kb": ru_rss})
        print(f"repeat {rep+1}/{o.repeats} done", file=sys.stderr, flush=True)
    summary = {}
    for key in names:
        row = {}
        for eng in ("cq", "jq"):
            rs = [r for r in raw if r["case"] == key and r["engine"] == eng]
            if not rs: continue
            cpu = [r["cpu_s"] for r in rs]; wall = [r["wall_s"] for r in rs]; rss = [r["maxrss_kb"] for r in rs]
            row[eng] = {"n": len(rs), "all_correct": all(r["matches_ref"] for r in rs),
                        "statuses": sorted({r["status"] for r in rs}),
                        "cpu_median_ms": round(statistics.median(cpu) * 1000, 3),
                        "cpu_q1_ms": round(pct(cpu, .25) * 1000, 3), "cpu_q3_ms": round(pct(cpu, .75) * 1000, 3),
                        "cpu_min_ms": round(min(cpu) * 1000, 3), "cpu_max_ms": round(max(cpu) * 1000, 3),
                        "wall_median_ms": round(statistics.median(wall) * 1000, 3),
                        "wall_q1_ms": round(pct(wall, .25) * 1000, 3), "wall_q3_ms": round(pct(wall, .75) * 1000, 3),
                        "maxrss_median_kb": statistics.median(rss), "maxrss_max_kb": max(rss)}
            row[eng]["cpu_iqr_ms"] = round(row[eng]["cpu_q3_ms"] - row[eng]["cpu_q1_ms"], 3)
        if "jq" in row and row["jq"]["all_correct"] and row["cq"]["all_correct"]:
            # paired per-repeat speedups (same repeat index)
            sp = []
            for rep in range(o.repeats):
                c = [r["cpu_s"] for r in raw if r["case"] == key and r["engine"] == "cq" and r["repeat"] == rep]
                j = [r["cpu_s"] for r in raw if r["case"] == key and r["engine"] == "jq" and r["repeat"] == rep]
                if c and j and c[0] > 0: sp.append(j[0] / c[0])
            row["paired_cpu_speedup_median"] = round(statistics.median(sp), 3)
            row["paired_cpu_speedup_min"] = round(min(sp), 3)
            row["paired_cpu_speedup_max"] = round(max(sp), 3)
            row["cq_wins_cpu"] = row["cq"]["cpu_median_ms"] < row["jq"]["cpu_median_ms"]
            row["cq_wins_wall"] = row["cq"]["wall_median_ms"] < row["jq"]["wall_median_ms"]
        summary[key] = row
    paired = [k for k in names if "paired_cpu_speedup_median" in summary[k]]
    agg = {
        "paired_cases": len(paired),
        "cq_cpu_wins": sum(summary[k]["cq_wins_cpu"] for k in paired),
        "cq_wall_wins": sum(summary[k]["cq_wins_wall"] for k in paired),
        "sum_cq_cpu_median_ms": round(sum(summary[k]["cq"]["cpu_median_ms"] for k in paired), 3),
        "sum_jq_cpu_median_ms": round(sum(summary[k]["jq"]["cpu_median_ms"] for k in paired), 3),
        "sum_cq_wall_median_ms": round(sum(summary[k]["cq"]["wall_median_ms"] for k in paired), 3),
        "sum_jq_wall_median_ms": round(sum(summary[k]["jq"]["wall_median_ms"] for k in paired), 3),
        "geomean_paired_cpu_speedup": round(math.exp(statistics.mean(math.log(summary[k]["paired_cpu_speedup_median"]) for k in paired)), 3),
        "median_paired_cpu_speedup": round(statistics.median(summary[k]["paired_cpu_speedup_median"] for k in paired), 3),
        "cq_losses": [k for k in paired if not summary[k]["cq_wins_cpu"]],
        "peak_rss_cq_kb_max_over_cases": max(summary[k]["cq"]["maxrss_median_kb"] for k in names),
        "peak_rss_jq_kb_max_over_paired": max(summary[k]["jq"]["maxrss_median_kb"] for k in paired),
        "cases_cq_rss_above_jq": [k for k in paired if summary[k]["cq"]["maxrss_median_kb"] > summary[k]["jq"]["maxrss_median_kb"]],
        "all_runs_correct": all(r["matches_ref"] for r in raw if not (r["case"] == "defs" and r["engine"] == "jq")),
    }
    agg["aggregate_cpu_speedup"] = round(agg["sum_jq_cpu_median_ms"] / agg["sum_cq_cpu_median_ms"], 3)
    agg["aggregate_wall_speedup"] = round(agg["sum_jq_wall_median_ms"] / agg["sum_cq_wall_median_ms"], 3)
    report = {"schema": "cq-paired-shuffled-bench/v1", "repeats": o.repeats, "seed": o.seed,
              "cq": o.cq, "cq_sha256": H.sha256_file(o.cq), "cq_bytes": Path(o.cq).stat().st_size,
              "jq": o.jq, "jq_sha256": H.sha256_file(o.jq),
              "jq_version": subprocess.run([o.jq, "--version"], capture_output=True, text=True).stdout.strip(),
              "python": platform.python_version(), "machine": platform.machine(), "cpu_count": os.cpu_count(),
              "loadavg_end": os.getloadavg(), "rsswrap": WRAP, "aggregate": agg, "cases": summary, "raw": raw}
    Path(o.out).write_text(json.dumps(report, indent=2))
    print(json.dumps(agg, indent=2))

if __name__ == "__main__":
    main()
