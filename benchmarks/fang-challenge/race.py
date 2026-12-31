"""Races Crust, Fang and stock Agave 4.5.1 over the pinned 60 blocks on this machine. See RACE.md.

    python3 benchmarks/fang-challenge/race.py --bin DIR --crust crust-fang-replay --files DIR --logs DIR [--rows rows.txt] [--one-by-one] tune|race|mistakes

DIR of --bin holds the programs `agave`, `fang` and `spin.so`; --files is a folder in memory with the finished blocks in `small`.
With --one-by-one no engine may look at a block before it is done with the one before.
Each run is one line in LOGS/runs.jsonl, also a slow one or one that failed, and what the program said is beside it.
"""
import argparse
import json
import mmap
import os
from pathlib import Path
import re
import statistics
import subprocess
import time

CPUS = sorted(os.sched_getaffinity(0))
SWAPS, BLOCKS, UNITS, ACCOUNTS = 1050000, 60, 852864580, 57850
MEMORY = "thp:always,dirty_decay_ms:-1,muzzy_decay_ms:-1"
# The settings of day.sh in the pinned commit, except RS_CHECKED: 0 runs Fang's own machine code without asking its proved checker, which is not built here
FANG = dict(word.split("=") for word in """RS_OPT=2200255 RS_SYS=95 RS_SETUP=236 RS_SHAPE=58755 RSX_FLAT=63 RSX_PRE=3 RS_G2=115 RSX_CROSS=5679 RS_KF=25 RSX_SIG8=1
    RS_GUESS=1 RSX_SYSC=62 RS_CHECKED=0 RS_HUGETEXT=2 RS_LATER=2 RSX_FOOTER=3 RSX_VOTES=59 RSX_STREAM=524289 RSX_STREAM_SOON=1 RSX_STREAM_AHEAD=1
    RSX_STREAM_LOOK=16 RSX_STREAM_WIN=20000""".split())
# The first of each is what the authors' script takes for this many processors; Crust has only the number of its threads
N = len(CPUS)
TRIED = {"fang": [{"threads": t, "helpers": h} for t, h in ((N - 1, (N - 1) // 3), (N - 1, 0), (N - 1, 2), (N, 1), (N, 0), (N, 2))],
         "agave": [{"threads": t, "checks": c, "awake": a} for t, c, a in ((N * 3 // 4, N * 7 // 8, 200), (N * 3 // 4, N * 7 // 8, 0), (N, N, 200), (N, N, 0), (N // 2, N, 0), (N * 3 // 4, N, 0))],
         "crust": [{"threads": N}, {"threads": N - 1}]}


def command(o, engine, s, blocks):
    argv, env = _command(o, engine, s, blocks)
    if o.one_by_one:
        argv, env = (argv + ["--one-by-one"], env) if engine == "crust" else (argv, {**env, "ONE_BY_ONE": "1"})
    return argv, env


def _command(o, engine, s, blocks):
    if engine == "crust":
        return [o.crust, blocks, "--jobs", str(s["threads"]), "--out", o.files / "crust.json"], {}
    more = [f"--files={o.files / 'accounts'}", f"--books={blocks / 'books.txt'}"]
    if engine == "agave":
        env = {"LD_PRELOAD": str(o.bin / "spin.so"), "SPIN_US": str(s["awake"])} if s["awake"] else {}
        return [o.bin / "agave", blocks, "--engine=agave", f"--threads={s['threads']}", f"--checks={s['checks']}", *more], {"MALLOC_CONF": MEMORY, **env}
    every, workers = f"{CPUS[0]}-{CPUS[-1]}", ",".join(map(str, CPUS[1:s["threads"]]))
    env = {"MALLOC_CONF": MEMORY, **FANG, "RS_LATER_CPUS": f"{every},{every}", "RSX_STREAM_CPUS": f"{workers}/{CPUS[0]}", "RSX_STREAM_HELPERS": str(s["helpers"])}
    return [o.bin / "fang", blocks, "--engine=overlap", f"--threads={s['threads']}", *more], env


def touch():
    """What the authors' start.py does before the clock: writes once to the free memory. Here it is done for all three."""
    free = next(int(line.split()[1]) for line in open("/proc/meminfo") if line.startswith("MemFree")) << 10
    part = max(min(free - (3 << 30), 16 << 30), 0) // 8 & -(2 << 20)
    children = []
    for _ in range(8 if part else 0):
        if not (child := os.fork()):
            memory = mmap.mmap(-1, part)
            memory.madvise(mmap.MADV_HUGEPAGE)
            memory[::4096] = bytes(part // 4096)
            os._exit(0)
        children.append(child)
    for child in children:
        os.waitpid(child, 0)


def run(o, engine, setting, kind, name, plant=(), blocks=None):
    """One replay. Fang and Agave load their state, wait, and start their clock when the memory is ready; Crust starts afterwards and loads on the clock."""
    kind, name = ("alone-" * o.one_by_one + word for word in (kind, name))
    argv, env = command(o, engine, setting, blocks or o.files / "small")
    argv = [str(a) for a in [*argv, *plant]]
    (o.files / "accounts").mkdir(exist_ok=True)
    pipes = ()
    if engine != "crust":
        (wait, go), (ready, done) = pipes = os.pipe(), os.pipe()
        env["RS_GATE"] = f"{wait},{done}"
    else:
        touch()
    log = o.logs / f"{name}.txt"
    with open(log, "wb") as out:
        begin = time.monotonic()
        child = subprocess.Popen(argv, env=dict(os.environ, **env), stdout=out, stderr=subprocess.STDOUT, pass_fds=(wait, done) if pipes else ())
        if pipes:
            os.close(wait), os.close(done)
            if os.read(ready, 1) == b"R":
                touch()
                begin = time.monotonic()
                os.write(go, b"G")
            os.close(go), os.close(ready)
        _, status, used = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        outside = time.monotonic() - begin
    subprocess.run(["find", str(o.files / "accounts"), "-delete"], check=True)
    row = {"kind": kind, "name": name, "engine": engine, "setting": setting, "exit": child.returncode, "seconds_from_start_to_exit": round(outside, 3),
           "peak_mb": used.ru_maxrss >> 10, **read(o, engine, log.read_text("utf-8", "replace"))}
    if not plant and not blocks:
        with open(o.logs / "runs.jsonl", "a") as f:
            f.write(json.dumps(row) + "\n")
        print(name, setting, row["seconds"], "right" if row["right"] else "NOT RIGHT", flush=True)
    return row


def read(o, engine, text):
    """The engine's own clock, and whether it did all the work and came to the known result."""
    if engine == "crust":
        file = o.files / "crust.json"
        if not file.exists():
            return {"seconds": None, "right": False}
        found = json.loads(file.read_text())
        file.unlink()
        result = found["result"]
        rows = [f"{b['slot']} {b['bank_hash']} {b['units']}" for b in result.get("blocks", [])]
        right = (result["all_agree"] and found["one_by_one"] == o.one_by_one and result.get("accounts_in_books") == ACCOUNTS and rows == [" ".join(line.split()) for line in o.rows.read_text().splitlines()]
                 and sum(b["swaps"] for b in result["blocks"]) == SWAPS == sum(b["signatures"] for b in result["blocks"]))
        return {"seconds": round(found["seconds"], 3), "right": right, "seconds_until": found["seconds_until"], "eight_lanes": found["eight_lanes"]}
    said = re.findall(r"^RESULT (.*)$", text, re.M)
    if len(said) != 1:
        return {"seconds": None, "right": False}
    result = json.loads(said[0])
    right = (f"BOOKS {ACCOUNTS} accounts hold exactly what the list says" in text and "WRONG" not in text
             and f"RIGHT {BLOCKS} bank hashes and the compute units of every block are those of the window; {SWAPS} transactions, 0 of them failed" in text
             and (result["blocks"], result["transactions"], result["compute_units"]) == (BLOCKS, SWAPS, UNITS))
    row = {"seconds": round(result["ms"] / 1000, 3), "right": right, "seconds_until_cleaned": round(result["ms_until_all_is_cleaned"] / 1000, 3),
           "processor_seconds": round(result["processor_ms"] / 1000, 1), "ms_per_block": result["ms_per_block"]}
    if engine == "fang":
        programs = result["engine_report"]["later"]
        # All swaps in Fang's own machine code, none in an interpreter or in Agave's
        row["right"] &= programs["units_own"] > 0 == programs["units_agave"] == programs["units_interpreter"]
        row["units_in_own_machine_code"] = programs["units_own"]
    return row


def runs(o, kind):
    kind = "alone-" * o.one_by_one + kind
    return [r for line in (o.logs / "runs.jsonl").read_text().splitlines() if (r := json.loads(line))["kind"] == kind]


def best(o):
    """For each engine the setting with the lowest median of its trial runs."""
    found = {}
    for r in runs(o, "tune"):
        found.setdefault((r["engine"], json.dumps(r["setting"])), []).append(r["seconds"] if r["right"] else float("inf"))
    return {engine: json.loads(min((statistics.median(t), s) for (e, s), t in found.items() if e == engine)[1]) for engine in TRIED}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("bin", "crust", "files", "logs", "rows"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--rounds", type=int, default=7)
    p.add_argument("--only", choices=TRIED)
    p.add_argument("--one-by-one", action="store_true")
    p.add_argument("--later", type=Path, help="for mistakes: a folder with the two corpora of crust_mistakes.LATER, `0` and `1`")
    p.add_argument("part", choices=("tune", "race", "mistakes"))
    o = p.parse_args()
    o.logs.mkdir(parents=True, exist_ok=True)
    if o.part == "tune":
        for turn in (1, 2):
            for engine in [o.only] if o.only else TRIED:
                for n, setting in enumerate(TRIED[engine]):
                    run(o, engine, setting, "tune", f"tune-{engine}-{n}-{turn}")
    elif o.part == "race":
        settings, order = best(o), list(TRIED)
        for n in range(o.rounds + 1):                                                   # round 0 warms up and does not count; each round begins with another engine
            for engine in order[n % 3:] + order[:n % 3]:
                run(o, engine, settings[engine], "race" if n else "warm-up", f"race-{n}-{engine}")
    else:
        slot = int.from_bytes((o.files / "small/slots.idx").read_bytes()[384 * 6:][:8], "little")
        for engine in ("fang", "agave"):
            for what in ("signature", "transaction", "entry", "order", "certificate", "bankhash", "account"):
                row = run(o, engine, best(o)[engine], "mistake", f"mistake-{engine}-{what}", [f"--plant={what}:{slot}:0"])
                said = re.findall(r"^WRONG (.*)$", (o.logs / f"{'alone-' * o.one_by_one}mistake-{engine}-{what}.txt").read_text(), re.M)
                print(engine, what, "exit", row["exit"], (said or ["ACCEPTED OR ENDED WITHOUT A REASON"])[0][:170], flush=True)
        for engine in TRIED:
            for n in (0, 1):
                name = f"mistake-{engine}-later-{n}"
                run(o, engine, best(o)[engine], "mistake", name, blocks=o.later / str(n))
                print(name, re.findall(r"^(?:WRONG|refused:) (.*)$", (o.logs / f"{'alone-' * o.one_by_one}{name}.txt").read_text(), re.M), flush=True)


if __name__ == "__main__":
    main()
