"""Does a faster compiler or prover still give the same answers? Two checkouts, side by side.

    python3 repeat.py compile OLD NEW     every .crust file of OLD, plain and optimized: the same bytes or the same error?
    python3 repeat.py prove OLD NEW       small programs, each also with 12 damaged copies in both modes: the same whole answer?
    python3 repeat.py time OLD NEW        five rounds each, in turn, one process per run, CPU seconds
"""
import dataclasses
import hashlib
import json
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time

SMALL = ["benchmarks/program-examples/counter.crust", "benchmarks/program-examples/transfer_sol.crust", "evidence/bot04-lantern-vault-creasylol/lantern_vault.crust",
         "evidence/bot04-lantern-vault-creasylol/refuse_missing_else.crust", "examples/bitcoin/research/scope_review.crust",
         "examples/build10-reusable-starter/negative_programs/broken_cap_overflow.crust", "examples/build10-reusable-starter/negative_programs/broken_replay_epoch.crust",
         "examples/fair-launch/fair_launch_rules.crust", "examples/programs/agent_budget.crust", "examples/programs/key_vault.crust", "examples/programs/piggy_bank.crust",
         "examples/programs/ticket_reservation.crust"]
TIMED = [("optimize", "examples/launchpad/launchpad.crust"), ("compile", "examples/launchpad/launchpad.crust"), ("optimize", "examples/programs/token_escrow.crust"),
         *(("prove", f"examples/programs/{n}.crust") for n in ("piggy_bank", "agent_budget", "escrow", "ticket_reservation", "token_escrow", "swap_pool"))]


def sha(x):
    return hashlib.sha256(x if isinstance(x, bytes) else json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()


def clean(x):
    """The whole answer of the prover, without how long it took, how often it asked Z3, and the hash of the compiler's own source."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if k not in ("seconds", "queries", "compiler_sha256")}
    return [clean(v) for v in x] if isinstance(x, (list, tuple)) else x


def worker(kind, tree, source, file):
    sys.path[:0] = [tree, tree + "/sdk/python"]
    from compiler.program_sbpf import compile_program
    text, folder = (Path(source) / file).read_text(), (Path(source) / file).parent
    if kind == "bytes":
        for fast in (False, True):
            try:
                print(json.dumps([fast, "program", sha(compile_program(text, "both", fast, base_dir=folder).elf)]))
            except Exception as error:
                print(json.dumps([fast, "refused", f"{type(error).__name__}: {error}"]))
        return
    if kind == "answers":
        from verify.program import prove_program
        for fast in (False, True):
            good = compile_program(text, "both", fast)
            for copy in range(-1, 12):
                made, rng = good, random.Random(f"{file}{fast}{copy}")
                if copy >= 0:
                    data = bytearray(good.elf)
                    at = 0x78 + rng.randrange(len(data) * 3 // 4 - 0x78)
                    data[at] = rng.choice([data[at] ^ (1 << rng.randrange(8)), rng.randrange(256)])
                    made = dataclasses.replace(good, elf=bytes(data))
                try:
                    got = clean(prove_program(text, made, "both", 1, fast))
                    print(json.dumps([fast, got["status"], sha(got)]))
                except Exception as error:
                    print(json.dumps([fast, "refused", f"{type(error).__name__}: {error}"]))
        return
    made = compile_program(text) if kind == "prove" else None
    start = time.process_time()
    if kind == "prove":
        from verify.program import prove_program
        start = time.process_time()
        answer = prove_program(text, made)["status"]
    else:
        answer = sha(compile_program(text, "both", kind == "optimize").elf)
    print(json.dumps([round(time.process_time() - start, 4), answer]))


def run(kind, tree, source, file):
    done = subprocess.run([sys.executable, "-B", __file__, "worker", kind, tree, source, file], cwd=tree, capture_output=True, text=True, check=True)
    return [json.loads(line) for line in done.stdout.splitlines()]


def main(word, old, new):
    old, new = (str(Path(p).resolve()) for p in (old, new))
    if word == "time":
        rows = []
        for kind, file in TIMED:
            seconds, answers = {old: [], new: []}, set()
            for turn in range(5):
                for tree in ((new, old) if turn % 2 else (old, new)):
                    (cpu, answer), = run(kind, tree, old, file)
                    seconds[tree].append(cpu)
                    answers.add(answer)
            a, b = statistics.median(seconds[old]), statistics.median(seconds[new])
            rows.append({"what": kind, "program": file, "old_cpu_seconds": seconds[old], "new_cpu_seconds": seconds[new], "times_faster": round(a / b, 2), "same_answer": len(answers) == 1})
        return rows
    files = SMALL if word == "prove" else sorted(f for f in subprocess.run(["git", "-C", old, "ls-files", "*.crust"], capture_output=True, text=True, check=True).stdout.splitlines())
    kinds, different = {}, []
    for file in files:
        a, b = (run("answers" if word == "prove" else "bytes", tree, old, file) for tree in (old, new))
        different += [file] * (a != b)
        for row in a:
            kinds[row[1]] = kinds.get(row[1], 0) + 1
    return {"files": len(files), "answers": kinds, "files_with_a_difference": different}


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        worker(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] in ("compile", "prove", "time"):
        print(json.dumps(main(*sys.argv[1:]), indent=1))
    else:
        raise SystemExit(__doc__)
