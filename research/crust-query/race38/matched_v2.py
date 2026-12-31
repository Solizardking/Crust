#!/usr/bin/env python3
"""Matched v2 comparison of CQ, kjq 0.2.0 and jq 1.8.2 on Kova's pinned 38-case harness.

    CQ_RACE_PINSET=v2 KOVA_REPO=/path/to/kova python3 matched_v2.py receipt.json \\
        --kova-bin /path/to/kova-0.3.0/kova --cq-repo /path/to/Crust-at-CQ-pin --repeats 3

Kova v0.3.0 (commit 63de1390) is the harness and the compiler of kjq. The pins in
repins-v2.json are enforced by run_race.py: the Kova checkout, its three harness
files, kjq 0.2.0, jq 1.8.2 and the CQ commit. Nothing is fetched for CQ: build.py
lowers the pinned Crust source through the in-repo hermetic host and emit_c to C
and gcc builds it in release mode (-O3 -std=c11).

All 38 cases are compared with pinned jq (and `defs`, which jq refuses, with the
empty-output digest) before any timer starts. A wrong answer, error, timeout or
unsupported case stays in the table and gets no speed number of its own: like
Kova's harness, it is charged the slowest correct median for that case. Every
sample is published. The contenders take turns first; the case order is fixed.
"""
import argparse
import hashlib
import json
import os
import platform
import socket
import subprocess as sp
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from statistics import geometric_mean, median
import math
import random

HERE = Path(__file__).resolve().parent
LIMIT = 120
EMPTY = hashlib.sha256(b"").hexdigest()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def output(args):
    return sp.check_output(args, text=True, stderr=sp.STDOUT).strip()


def cq_build(repo, out, log):
    """Cold release build of pinned CQ: same command as full/build.py, measured like Kova's builds."""
    import resource
    import time

    argv = [sys.executable, str(repo / "research/crust-query/full/build.py"), "--out", str(out)]
    env = dict(PATH="/usr/bin:/bin", HOME=str(log.parent), LC_ALL="C", TZ="UTC", TMPDIR=str(log.parent))
    start = time.monotonic_ns()
    with log.open("w") as handle:
        proc = sp.Popen(argv, cwd=repo, env=env, stdout=handle, stderr=handle, stdin=sp.DEVNULL)
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
    wall = time.monotonic_ns() - start
    if proc.returncode:
        raise SystemExit("CQ build failed; see " + str(log))
    return dict(command="python3 research/crust-query/full/build.py --out <OUT>", cwd="CQ_REPO", wall_s=round(wall / 1e9, 4),
                cpu_s=round((usage.ru_utime + usage.ru_stime), 4), max_rss_mib=round(usage.ru_maxrss / 1024, 1))


def answer(cmd, case, checks):
    """Parity digest. The pinned harness checks.answer() calls case.stdin.encode(),
    which crashes on the cases whose stdin is a Path (the input file, already passed
    as an argument). Feed that file on stdin exactly as the timed run does, so the
    parity check covers all 38 cases instead of dying on the second one."""
    data = Path(case.stdin).read_bytes() if isinstance(case.stdin, Path) else case.stdin.encode()
    proc = sp.run(['prlimit', '--cpu=240:240', f'--data={16 << 30}', *cmd, *case.args],
                  input=data, capture_output=True, env=checks.ENV, timeout=1440)
    if checks.stopped(proc.returncode):
        return 'stopped'
    if proc.returncode:
        return f'exit {proc.returncode}'
    return hashlib.sha256(proc.stdout).hexdigest()


def dispersion(values):
    """Median-centred spread of one case's repeat samples, so a loss or win can be
    read against run-to-run noise instead of the median alone."""
    med = median(values)
    return dict(min=round(min(values), 6), max=round(max(values), 6),
                mad=round(median(abs(v - med) for v in values), 6),
                spread_ratio=round(max(values) / min(values), 4) if min(values) > 0 else None)


def ratio_ci(cases_summary, cases, other, mode='cpu', draws=10000, seed=20261231):
    """Deterministic bootstrap over cases for the geometric-mean CQ-vs-other ratio.
    Resamples whole cases (the unit the geometric mean averages over), not samples."""
    logs = [math.log(max(cases_summary[k][f'costs_{mode}_s'][other], 0.01) /
                     max(cases_summary[k][f'costs_{mode}_s']['cq'], 0.01)) for k in cases]
    rng = random.Random(seed)
    means = sorted(math.exp(sum(rng.choice(logs) for _ in logs) / len(logs)) for _ in range(draws))
    return dict(draws=draws, seed=seed, ci95=[round(means[int(0.025 * draws)], 4),
                                              round(means[int(0.975 * draws) - 1], 4)])


def serialise(receipt):
    """Readable JSON: sections keep indentation; cases and samples take one line per entry."""
    lines = ["{"]
    items = list(receipt.items())
    for i, (key, value) in enumerate(items):
        comma = "," if i < len(items) - 1 else ""
        if key in ("cases", "samples"):
            lines.append(f'  "{key}": {{')
            entries = list(value.items())
            for j, (name, entry) in enumerate(entries):
                c = "," if j < len(entries) - 1 else ""
                lines.append(f'    {json.dumps(name)}: {json.dumps(entry, separators=(",", ":"))}{c}')
            lines.append(f"  }}{comma}")
        elif key in ("summary", "machine", "builds", "build_samples"):
            inner = json.dumps(value, indent=2).splitlines()
            lines.append(f'  "{key}": {inner[0]}')
            lines.extend("  " + line for line in inner[1:-1])
            lines.append("  " + inner[-1] + comma)
        else:
            lines.append(f'  "{key}": {json.dumps(value, separators=(",", ":"))}{comma}')
    lines.append("}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path, help="receipt path to write")
    parser.add_argument("--kova-bin", required=True, type=Path, help="pinned Kova 0.3.0 compiler executable")
    parser.add_argument("--cq-repo", required=True, type=Path, help="Crust checkout at the pinned CQ commit")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    os.environ["CQ_RACE_PINSET"] = "v2"
    if not os.environ.get("KOVA_REPO"):
        parser.error("set KOVA_REPO to the pinned Kova 0.3.0 checkout")
    os.environ["KOVA_REPO"] = str(Path(os.environ["KOVA_REPO"]).resolve())
    pin = json.loads((HERE / "repins-v2.json").read_text())

    import run_race  # noqa: F401  (adds the harness to sys.path and enforces repins-v2.json)
    from build_vs_run import builds, checks, measure
    from scoreboard_inputs import digest

    cq_repo = args.cq_repo.resolve()
    kova_bin = args.kova_bin.resolve()
    actual = output(["git", "-C", str(cq_repo), "rev-parse", "HEAD"])
    if actual != pin["cq"]["commit"]:
        raise SystemExit(f"CQ race v2 requires the pinned CQ commit {pin['cq']['commit']}, got {actual}")
    dirty = output(["git", "-C", str(cq_repo), "status", "--porcelain", "--", "research"])
    if dirty:
        raise SystemExit("CQ checkout has tracked changes under research/:\n" + dirty)
    version = output([str(kova_bin), "version"])
    if not version.startswith("kova 0.3.0 "):
        raise SystemExit("expected the pinned Kova 0.3.0 compiler, got: " + version)

    builds.KOVA = kova_bin
    builds.CACHE.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    names = ["cq", "jq", "kjq"]

    with tempfile.TemporaryDirectory(dir=builds.CACHE) as name:
        work = Path(name)
        # --- untimed: build every contender, then check output parity on all 38 cases
        for contender in ("jq", "kjq"):
            builds.prepare(work, contender)
        programs = {}
        for contender in ("jq", "kjq"):
            programs[contender], _ = builds.build(work, contender)

        def build_cq(measured_dir):
            cq_bin = measured_dir / "cq"
            measured_dir.mkdir(parents=True, exist_ok=True)
            reading = cq_build(cq_repo, cq_bin, measured_dir / "build.log")
            return [str(cq_bin)], reading

        log = lambda text: print(text, flush=True)
        programs["cq"], _ = build_cq(work / "check-cq")
        with checks.one_cpu():
            cases = checks.filters(work)
            answers = {key: {n: answer(programs[n], case, checks) for n in names} for key, case in cases.items()}
            want = {key: (EMPTY if key == "defs" else answers[key]["jq"]) for key in cases}
            if any(len(value) != 64 for value in want.values()):
                raise SystemExit("jq failed a reference filter")
            parity = {}
            for key in cases:
                row = {n: "correct" if answers[key][n] == want[key] else (
                    answers[key][n] if len(answers[key][n]) != 64 else "other output") for n in names}
                parity[key] = dict(expected=want[key], **row)
                log(f"check {key}: " + ", ".join(f"{n}={v}" for n, v in row.items()))
            wrong = {n: {k: r[n] for k, r in parity.items() if r[n] != "correct"} for n in names}

        # --- timed: fresh release build and N repeats, contenders take turns
        rows = {n: dict(builds=[], runs={k: [] for k in cases}) for n in names}
        binaries = {n: programs[n] for n in names}
        states = [measure.host()]
        order = list(names)
        for turn in range(args.repeats):
            log(f"repeat {turn + 1}/{args.repeats}: builds")
            for contender in order:
                if contender == "cq":
                    binaries["cq"], reading = build_cq(work / f"timed-cq-{turn + 1}")
                    rows["cq"]["builds"].append(reading)
                else:
                    log(f"build {turn + 1} {contender}")
                    # The timed build is only measured; the checked binary from the untimed build is what runs.
                    _, reading = builds.build(work, contender, measure.compile_time)
                    rows[contender]["builds"].append(reading)
            with checks.one_cpu():
                for key, case in cases.items():
                    log(f"run {turn + 1} {key}")
                    for contender in order:
                        bad = wrong[contender].get(key)
                        sample = measure.timed_run("kjq", binaries[contender], cases[key], bad)
                        rows[contender]["runs"][key].append(sample)
                    order = order[1:] + order[:1]
            order = order[1:] + order[:1]
            states.append(measure.host())
            # keep what exists if a later repeat fails
            partial = dict(status="in_progress", repeats_done=turn + 1, rows=rows)
            args.output.with_suffix(".partial.tmp").write_text(json.dumps(partial, indent=2))
        # The scratch tree is deleted when this block ends, so hash the binaries now.
        binary_info = {n: dict(sha256=digest(binaries[n][0]), bytes=Path(binaries[n][0]).stat().st_size,
                               executable=Path(binaries[n][0]).name) for n in names}
        build_info = {n: rows[n]["builds"] for n in names}

    # --- summaries; wrong answers are charged the slowest correct median for the case
    def median_cpu(sample_rows, key, contender):
        return median(s["seconds"] for s in sample_rows[contender]["runs"][key])

    def median_wall(sample_rows, key, contender):
        return median(s["wall_seconds"] for s in sample_rows[contender]["runs"][key])

    def costs(sample_rows, key, contender, field=median_cpu):
        times = {n: field(sample_rows, key, n) for n in names}
        right = [t for n, t in times.items() if key not in wrong[n]]
        if not right:
            raise SystemExit(f"no correct answer for {key}")
        t = times[contender]
        return t if key not in wrong[contender] or t == LIMIT else max(t, max(right))

    # This VM reports wait4 CPU time in 0.01 s steps and some short runs read 0.
    # Per-case values keep the raw readings. Only geometric means floor a zero at
    # one tick, which makes the floored program look slower, never faster.
    CPU_TICK = 0.01
    tick = lambda x: x if x > 0 else CPU_TICK

    cases_summary = {}
    for key in cases:
        entry = dict(costs_cpu_s={n: round(costs(rows, key, n), 6) for n in names},
                     costs_wall_s={n: round(costs(rows, key, n, median_wall), 6) for n in names},
                     dispersion_cpu_s={n: dispersion([r["seconds"] for r in rows[n]["runs"][key]]) for n in names},
                     dispersion_wall_s={n: dispersion([r["wall_seconds"] for r in rows[n]["runs"][key]]) for n in names},
                     cq_vs_kjq_cpu_ratio=round(costs(rows, key, "kjq") / costs(rows, key, "cq"), 4)
                     if costs(rows, key, "cq") > 0 else None,
                     cq_vs_jq_cpu_ratio=round(costs(rows, key, "jq") / costs(rows, key, "cq"), 4)
                     if costs(rows, key, "cq") > 0 else None)
        for mode in ("cpu", "wall"):
            entry[f"cq_loses_to_{mode}"] = [n for n in ("kjq", "jq")
                                            if entry[f"costs_{mode}_s"]["cq"] > entry[f"costs_{mode}_s"][n]]
        cases_summary[key] = entry

    geometric_cpu = {n: round(geometric_mean(tick(cases_summary[k]["costs_cpu_s"][n]) for k in cases), 6) for n in names}
    geometric_wall = {n: round(geometric_mean(cases_summary[k]["costs_wall_s"][n] for k in cases), 6) for n in names}
    paired = [k for k in cases if k not in wrong["jq"]]
    paired_cpu = {"cases": len(paired)}
    paired_wall = {"cases": len(paired)}
    for contender in ("cq", "jq", "kjq"):
        paired_cpu[contender] = round(geometric_mean(tick(median_cpu(rows, k, contender)) for k in paired), 6)
        paired_wall[contender] = round(geometric_mean(median_wall(rows, k, contender) for k in paired), 6)
    for table in (paired_cpu, paired_wall):
        table["cq_vs_jq"] = round(table["jq"] / table["cq"], 4)
        table["cq_vs_kjq"] = round(table["kjq"] / table["cq"], 4)
    builds_summary = {}
    for n in names:
        if n == "cq":
            builds_summary[n] = dict(
                command=rows["cq"]["builds"][0]["command"], cwd="CQ_REPO at " + pin["cq"]["commit"],
                release_flags="-std=c11 -D_POSIX_C_SOURCE=200809L -O3 -Wno-unused-parameter",
                per_repeat=[{k: b[k] for k in ("wall_s", "cpu_s", "max_rss_mib")} for b in rows["cq"]["builds"]],
                median_wall_s=round(median(b["wall_s"] for b in rows["cq"]["builds"]), 4),
                median_cpu_s=round(median(b["cpu_s"] for b in rows["cq"]["builds"]), 4),
            )
        else:
            builds_summary[n] = dict(
                command=builds.LANES[n][1], configure=builds.CONFIGURE.get(n),
                per_repeat=[{k: round(b[k] / (1e9 if k == "wall_ns" else 1e6), 4) if k in ("wall_ns", "cpu_us") else b[k]
                             for k in ("wall_ns", "cpu_us", "max_rss_kib")} for b in rows[n]["builds"]],
                median_wall_s=round(median(b["wall_ns"] for b in rows[n]["builds"]) / 1e9, 4),
                median_cpu_s=round(median(b["cpu_us"] for b in rows[n]["builds"]) / 1e6, 4),
            )

    if any(r["limited"] for n in names for k in cases for r in rows[n]["runs"][k]):
        raise SystemExit("a timed run reached the 120 s cap; samples would need a limited flag")
    receipt = dict(
        schema="crust/cq-race38-matched-v2/v1",
        date=datetime.now(timezone.utc).date().isoformat(),
        scope=("matched same-machine comparison of CQ, kjq 0.2.0 and jq 1.8.2 on Kova v0.3.0's 38-case harness; "
               "output parity is checked on all 38 cases before timing; wrong or refused answers (jq on defs) "
               "are charged the slowest correct median for their case; no run reached the 120 s cap; samples "
               "hold [cpu_s, wall_s] per repeat; jq's own unit tests not run; local measurements only, not a "
               "cross-machine ranking"),
        harness=dict(repo="https://github.com/kovalang-org/kova", commit=pin["kova"]["commit"],
                     blobs={k: pin["kova"][k] for k in ("sources_json_git_blob", "builds_py_git_blob", "checks_py_git_blob")}),
        pins=pin,
        driver=dict(path="research/crust-query/race38/matched_v2.py", sha256=sha256(__file__)),
        machine=dict(
            started=started, finished=datetime.now(timezone.utc).isoformat(),
            hostname=socket.gethostname(), cpu=next(
                line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")),
            cpus=len(os.sched_getaffinity(0)), kernel=platform.release(),
            memory=Path("/proc/meminfo").read_text().splitlines()[0],
            system=platform.freedesktop_os_release(), python=platform.python_version(),
            affinity=sorted(os.sched_getaffinity(0)),
            versions=dict(cc=output(["cc", "--version"]).splitlines()[0],
                          gcc=output(["gcc", "--version"]).splitlines()[0],
                          ld=output(["ld", "--version"]).splitlines()[0],
                          make=output(["make", "--version"]).splitlines()[0],
                          kova=version),
            kova_sha256=digest(kova_bin),
            load_avg=[dict(load=s["load"], memory=s["memory"]) for s in states],
        ),
        binaries=binary_info,
        builds=builds_summary,
        repeats=args.repeats,
        cases_total=len(cases),
        parity=dict(correct={n: len(cases) - len(wrong[n]) for n in names},
                    wrong=wrong, jq_own_tests="not run: the matched race corpus is the 38 cases"),
        summary=dict(
            cpu_clock_note=("this VM reports wait4 CPU time in 0.01 s steps and some short samples read 0; per-case "
                            "values are raw, and geometric means replace a zero CPU reading with one 0.01 s tick"),
            geometric_mean_costs_cpu_s=geometric_cpu,
            geometric_mean_costs_wall_s=geometric_wall,
            cq_vs_kjq_cpu=round(geometric_cpu["kjq"] / geometric_cpu["cq"], 4),
            cq_vs_jq_cpu=round(geometric_cpu["jq"] / geometric_cpu["cq"], 4),
            cq_vs_kjq_wall=round(geometric_wall["kjq"] / geometric_wall["cq"], 4),
            cq_vs_jq_wall=round(geometric_wall["jq"] / geometric_wall["cq"], 4),
            paired_37_raw_cpu_s=paired_cpu,
            paired_37_raw_wall_s=paired_wall,
            cq_losses_vs_kjq=[k for k, v in cases_summary.items() if "kjq" in v["cq_loses_to_cpu"]],
            cq_losses_vs_jq=[k for k, v in cases_summary.items() if "jq" in v["cq_loses_to_cpu"]],
            cq_losses_wall_vs_kjq=[k for k, v in cases_summary.items() if "kjq" in v["cq_loses_to_wall"]],
            cq_losses_wall_vs_jq=[k for k, v in cases_summary.items() if "jq" in v["cq_loses_to_wall"]],
            cq_wins_vs_kjq=[k for k, v in cases_summary.items() if v["costs_cpu_s"]["cq"] < v["costs_cpu_s"]["kjq"]],
            cq_wins_vs_jq=[k for k, v in cases_summary.items() if v["costs_cpu_s"]["cq"] < v["costs_cpu_s"]["jq"]],
            cq_wins_wall_vs_kjq=[k for k, v in cases_summary.items() if v["costs_wall_s"]["cq"] < v["costs_wall_s"]["kjq"]],
            cq_wins_wall_vs_jq=[k for k, v in cases_summary.items() if v["costs_wall_s"]["cq"] < v["costs_wall_s"]["jq"]],
            cq_loss_margins_vs_kjq={k: cases_summary[k]["cq_vs_kjq_cpu_ratio"]
                                    for k in cases_summary if "kjq" in cases_summary[k]["cq_loses_to_cpu"]},
            ratio_ci95_cpu=dict(kjq=ratio_ci(cases_summary, cases, "kjq"),
                                jq=ratio_ci(cases_summary, cases, "jq")),
            ratio_ci95_wall=dict(kjq=ratio_ci(cases_summary, cases, "kjq", "wall"),
                                 jq=ratio_ci(cases_summary, cases, "jq", "wall")),
        ),
        cases=cases_summary,
        # One [cpu_s, wall_s] sample per repeat: the scaled reading of that timed run, as in enter.py receipts.
        samples={k: {n: [[round(r["seconds"], 6), round(r["wall_seconds"], 6)] for r in rows[n]["runs"][k]]
                      for n in names} for k in cases},
        build_samples=build_info,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialise(receipt))
    args.output.with_suffix(".partial.tmp").unlink(missing_ok=True)
    print(json.dumps(receipt["summary"], indent=2))
    print("wrote", args.output)


if __name__ == "__main__":
    main()
