# SPDX-License-Identifier: Apache-2.0
"""Independent PO-CONF-01 check. Takes a local, read-only M0 directory."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from compiler import interp, ir
from compiler.codegen_py import generate_python
from compiler.version import compiler_sha256

REVISION = "2acc24336b513ec2db0075030740ed82ff66ad36"
TREE = "4467c37ea2eedf34245cd89f1fc4f0cf65f2201b"
COMPILER = "0fb974b9d9339192c8e77e047fe4e3333621eabea07a8c055ef4a4222c5187b5"
PINS = {
    "observation.crust": "4fe7f8fb31d7d3a2fd54c38fb634449f4473738fc0053feb2529eb7993f3f422",
    "receipt.json": "27952edae4c4c86e0e3f0fcaa8d1189cef0ff0a19c49791597c99ecd2db55c5d",
    "replay.py": "bae45123ab1638ea2bc6ea2937cfedb932477a429b838aa5d862a6244acb8189",
}
PYTHON = "d4e6819ae2408367253a77317f78b30cea9f29f7c43e1d3be15c4b09e56f978b"
IR = "37f59637bbcd5021992b51f032d48fc3ef43ff876a5a9d8ace907b52be1d29be"


def reference(name, args):
    if name == "observation_fresh":
        observed, now, age = args
        # Integer interval clipped at zero. A future sample is outside it.
        return max(0, now - age) <= observed <= now
    if name == "median_three":
        # Remove one occurrence of each extreme, including when all tie.
        return sum(args) - min(args) - max(args)
    if name == "display_spread":
        return max(args) - min(args)
    raise ValueError(name)


def original():
    # Keep M0 ordering to reconstruct the published result digest.
    for triple in product(range(1, 17), repeat=3):
        yield "median_three", triple
    for pair in product(range(1, 33), repeat=2):
        yield "display_spread", pair
    for times in product(range(16), range(16), (0, 1, 4, 8)):
        yield "observation_fresh", times


def additional():
    # Disjoint from M0. The original positive samples omit zero.
    values = (0, 2, 9, 100)
    for triple in product(values, repeat=3):
        if 0 in triple or 100 in triple:
            yield "median_three", triple
    for pair in product(values, repeat=2):
        if 0 in pair or 100 in pair:
            yield "display_spread", pair
    for times in product((0, 94, 95, 96, 99, 100, 101), (100,), (0, 1, 5, 101)):
        yield "observation_fresh", times


def equal(label, actual, expected):
    # Python would otherwise count integer 1 as a successful True.
    if type(actual) is not type(expected) or actual != expected:
        raise ValueError(f"{label}: got {actual!r}, expected {expected!r}")


def measure(cases, backends):
    counts = Counter()
    streams = {key: sha256() for key in ("reference", *backends)}
    for name, args in cases:
        expected = reference(name, args)
        row = {"reference": expected}
        for key, run in backends.items():
            row[key] = run(name, args)
            equal(f"{key} {name}{args}", row[key], expected)
        for key, value in row.items():
            line = json.dumps([name, args, value], separators=(",", ":"))
            streams[key].update((line + "\n").encode())
        counts[name] += 1
    return {
        "cases": dict(counts),
        "comparisons": sum(counts.values()) * len(backends),
        "sha256": {key: h.hexdigest() for key, h in streams.items()},
    }


def review(folder):
    inputs = {}
    for filename, pin in PINS.items():
        data = (folder / filename).read_bytes()
        equal(filename, sha256(data).hexdigest(), pin)
        inputs[filename] = data
    equal("compiler sources", compiler_sha256(), COMPILER)
    receipt = json.loads(inputs["receipt.json"])
    equal("compiler tree", receipt["compiler_tree"], TREE)
    equal("source", receipt["source_sha256"], PINS["observation.crust"])
    module = interp.load_module(inputs["observation.crust"].decode("utf-8"))
    lowered = ir.dumps(ir.lower_module(module, {}))
    equal("IR", sha256(lowered.encode()).hexdigest(), IR)
    generated = generate_python(module, {})
    equal("Python", sha256(generated.encode()).hexdigest(), PYTHON)
    namespace = {}
    exec(compile(generated, "<pinned M0>", "exec"), namespace)
    paths = {
        "interpreter": lambda name, args: interp.call(module, name, *args),
        "python": lambda name, args: namespace[name](*args),
    }
    baseline = measure(original(), paths)
    counts = baseline["cases"]
    equal("case counts", counts, receipt["fixture_counts"])
    equal("cases", sum(counts.values()), receipt["ordinary_fictional_cases"])
    equal("comparisons", baseline["comparisons"], receipt["backend_comparisons"])
    for key, digest in baseline["sha256"].items():
        equal(key, digest, receipt["result_sha256"])
    return {
        "schema": "po-conf-01/host/v1",
        "revision": REVISION,
        "inputs_sha256": PINS,
        "compiler_tree": TREE,
        "compiler_sha256": COMPILER,
        "generated_python_sha256": PYTHON,
        "ir_json_sha256": IR,
        "original": baseline,
        "additional": measure(additional(), paths),
        "not_run": ["sBPF execution", "formal proofs", "validator runtime"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("m0", type=Path)
    print(json.dumps(review(parser.parse_args().m0), indent=2, sort_keys=True))
