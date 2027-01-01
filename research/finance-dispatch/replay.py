"""Rebuild a candidate and compare the exact same paired synthetic inputs."""
import argparse
import hashlib
import json
import random
import struct
from pathlib import Path

import solders
from compiler.sbpf_finance_full import full_image
from native.finance_full_score import NAMES, _realistic, _word, stats
from native.finance_reference import reference
from native.finance_rematch import Pair
from dispatch import candidate, sha

ROOT = Path(__file__).resolve().parent
U = 2**64 - 1


def replay(count=1000, seed=798806):
    baseline = full_image()
    image, _ = candidate(baseline)
    pair = Pair(baseline, image)  # labels crust/rootbit denote baseline/candidate here
    rng = random.Random(seed)
    trace = hashlib.sha256()
    digest = hashlib.sha256()
    per_op = {}
    sums = [[0, 0], [0, 0]]
    counts = [0, 0]
    for op, name in NAMES.items():
        samples = [[[], []], [[], []]]  # accepted/rejected; baseline/candidate
        for _ in range(count):
            values = [op, *(_realistic(rng, op) if rng.random() < 0.7 else [_word(rng) for _ in range(9)])]
            expected = reference(values)
            a, b = pair.run("crust", values), pair.run("rootbit", values)
            want = (expected is not None, struct.pack("<6Q", *(expected or (U,) * 6)))
            if a[:2] != want or b[:2] != want or b[2] > a[2]:
                raise AssertionError(f"mismatch or CU regression: {op} {values}")
            bucket = int(expected is None)
            counts[bucket] += 1
            for i, result in enumerate((a, b)):
                samples[bucket][i].append(result[2])
                sums[bucket][i] += result[2]
            trace.update(struct.pack("<10Q", *values))
            digest.update(struct.pack("<?QQ", a[0], a[2], b[2]) + a[1])
        per_op[name] = {kind: {"count": len(samples[b][0]),
                                "baseline": stats(samples[b][0]) if samples[b][0] else None,
                                "candidate": stats(samples[b][1]) if samples[b][1] else None,
                                "cu_saved_min": min((a-c for a,c in zip(*samples[b])), default=None)}
                        for b,kind in enumerate(("accepted","rejected"))}
    unknown = []
    for op in (0, 15, 16, U):
        values = [op] + [0]*9
        a,b = pair.run("crust", values), pair.run("rootbit", values)
        if a[:2] != (False, b"\xff"*48) or b[:2] != a[:2] or b[2] > a[2]:
            raise AssertionError(f"unknown opcode regression: {op}")
        unknown.append({"opcode":op,"baseline_cu":a[2],"candidate_cu":b[2]})
    return {"schema":"crust/finance-dispatch-research/v1",
            "scope":"local LiteSVM paired baseline/candidate (not a new competitor comparison), synthetic accounts and ephemeral keys",
            "solders":solders.__version__,"seed":seed,"per_operation_count":count,
            "baseline":{"elf_bytes":len(baseline),"sha256":sha(baseline)},
            "candidate":{"elf_bytes":len(image),"sha256":sha(image)},
            "input_sha256":trace.hexdigest(),"paired_results_sha256":digest.hexdigest(),
            "mismatches":0,"cu_regressions":0,"per_operation":per_op,
            "aggregate":{kind:{"count":counts[b],"baseline_cu_sum":sums[b][0],"candidate_cu_sum":sums[b][1],
                                "baseline_mean":round(sums[b][0]/counts[b],4) if counts[b] else None,
                                "candidate_mean":round(sums[b][1]/counts[b],4) if counts[b] else None}
                         for b,kind in enumerate(("accepted","rejected"))},"unknown_opcodes":unknown}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--count",type=int,default=1000)
    p.add_argument("--seed",type=int,default=798806)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.count <= 0: p.error("count must be positive")
    report=json.dumps(replay(a.count,a.seed),indent=2)+"\n"
    if a.output:
        with a.output.open("x") as f: f.write(report)
    else: print(report,end="")


if __name__ == "__main__": main()
