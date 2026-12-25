"""Time incremental rebuilds of a generated Crust x C++ x Zig module graph.

    python3 research/llvm-host/hermetic/bench.py --bazel PATH --units 11 106

Each unit is one Crust, one C++ and one Zig module. Every unit's C++ calls its own
Crust module, the next unit's, and one shared Crust module. Timings depend on the
machine, so this report is separate from the deterministic replay receipt.
"""
import argparse
import collections
import json
import os
import platform
import shutil
import statistics
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from replay import BAZEL_SHA256, HERE, REPO, sha

FUNCTIONS = 8


def crust_unit(k, salt=0):
    out = [f"// Generated unit {k}."]
    for j in range(FUNCTIONS):
        previous = f"leaf{k}_{j - 1}(x)" if j else "x"
        out += [f"fn leaf{k}_{j}(x: u64) -> u64 {{",
                f"    let a = {previous} % {1000003 + 2 * j + k};",
                f"    let b = a * {3 + j} + {k + j + (salt if j == 3 else 0)};",
                f"    if b % 2 == 0 {{ b / 2 }} else {{ b + {j + 1} }}",
                "}"]
    return "\n".join(out) + "\n"


def shared(extra=0):
    out = ["fn mix(a: u64, b: u64) -> u64 { (a % 4294967296) * 31 + b % 4294967296 }"]
    return "\n".join(out + [f"fn unused{i}(a: u64) -> u64 {{ a }}" for i in range(extra)]) + "\n"


def cc_unit(k, units):
    n = (k + 1) % units
    out = [f'#include "u{k}_leaf.h"', f'#include "u{n}_leaf.h"', '#include "shared.h"', "",
           f'extern "C" int32_t glue{k}(uint64_t x, uint64_t *out) {{', "    uint64_t total = 0, one = 0;"]
    for j in range(FUNCTIONS):
        out += [f"    if (crust_leaf{k if j % 2 else n}_{j}(x + {j}, &one)) return 1;",
                "    if (crust_mix(total, one, &total)) return 1;"]
    return "\n".join(out + ["    *out = total;", "    return 0;", "}"]) + "\n"


def zig_unit(k):
    out = [f'const leaf = @import("u{k}_leaf");', f"extern fn glue{k}(u64, *u64) callconv(.c) i32;", "",
           f"export fn unit{k}(x: u64, out: *u64) callconv(.c) i32 {{", "    var total: u64 = 0;", "    var one: u64 = 0;",
           f"    if (glue{k}(x, &total) != 0) return 1;"]
    for j in range(FUNCTIONS):
        out += [f"    if (leaf.crust_leaf{k}_{j}(total +% {j}, &one) != 0) return 1;",
                f"    total = (total ^ one) *% {2 * j + 3};"]
    return "\n".join(out + ["    out.* = total;", "    return 0;", "}"]) + "\n"


def write_graph(root, units):
    """Returns the number of generated source lines."""
    root.mkdir()
    build = ['load("//:defs.bzl", "cc_module", "crust_module", "polyglot_library", "zig_module")',
             'crust_module(name = "shared", src = "shared.crust")']
    files = {"shared.crust": shared(), "exports.map": "{ global: entry; local: *; };\n"}
    modules = [":shared", ":entry"]
    for k in range(units):
        files.update({f"u{k}_leaf.crust": crust_unit(k), f"u{k}_glue.cc": cc_unit(k, units), f"u{k}_top.zig": zig_unit(k)})
        build += [f'crust_module(name = "u{k}_leaf", src = "u{k}_leaf.crust")',
                  f'cc_module(name = "u{k}_glue", src = "u{k}_glue.cc", deps = [":u{k}_leaf", ":u{(k + 1) % units}_leaf", ":shared"])',
                  f'zig_module(name = "u{k}_top", src = "u{k}_top.zig", deps = [":u{k}_leaf"])']
        modules += [f":u{k}_leaf", f":u{k}_glue", f":u{k}_top"]
    entry = ["#include <stdint.h>", 'extern "C" {'] + [f"int32_t unit{k}(uint64_t, uint64_t *);" for k in range(units)]
    entry += ["int32_t entry(uint64_t x, uint64_t *out) {", "    uint64_t t = x, o;"]
    entry += [f"    if (unit{k}(t, &o)) return 1; t ^= o;" for k in range(units)] + ["    *out = t;", "    return 0;", "}", "}"]
    files["entry.cc"] = "\n".join(entry) + "\n"
    build.append('cc_module(name = "entry", src = "entry.cc")')
    build += [f'polyglot_library(name = "{m}", exports = "exports.map", lto = "{m}", modules = {json.dumps(modules)})'
              for m in ("native", "thin")]
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    (root / "BUILD.bazel").write_text("\n".join(build) + "\n", encoding="utf-8")
    return sum(text.count("\n") for text in files.values())


class PeakMemory(threading.Thread):
    """Samples the summed RSS of tool processes (Zig, Clang, LLD, Python) under the sandbox."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak, self.stop = 0, threading.Event()

    def run(self):
        page = os.sysconf("SC_PAGE_SIZE")
        while not self.stop.wait(0.05):
            total = 0
            for pid in filter(str.isdigit, os.listdir("/proc")):
                try:
                    command = Path(f"/proc/{pid}/cmdline").read_bytes()
                    if b"ziglang/zig" in command.split(b"\0")[0] or b"python3.12" in command.split(b"\0")[0]:
                        total += int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * page
                except (OSError, IndexError):
                    continue
            self.peak = max(self.peak, total)


class Graph:
    def __init__(self, bazel, temp, downloads, units):
        root = temp / f"graph-{units}"
        ignore = shutil.ignore_patterns("__pycache__", "bazel-*", "examples")
        shutil.copytree(REPO / "compiler", root / "compiler", ignore=ignore)
        shutil.copytree(HERE, root / "research/llvm-host/hermetic", ignore=ignore)
        self.root, self.dir, self.units = root, root / "research/llvm-host/hermetic", units
        self.lines = write_graph(self.dir / "graph", units)
        self.start = [str(bazel), f"--output_base={root / 'output'}", "--nohome_rc"]
        self.cache = f"--repository_cache={downloads}"
        self.log = root / "exec.json"
        self.run("build", self.cache, "//:driver.py", "@zig//:zig_std", "@python//:stdlib", "@crust//:compiler")

    def run(self, command, *args):
        done = subprocess.run([*self.start, command, *args], cwd=self.dir, text=True, capture_output=True)
        if done.returncode:
            raise RuntimeError(done.stderr)

    def build(self, mode, *flags):
        memory = PeakMemory()
        memory.start()
        began = time.perf_counter()
        self.run("build", self.cache, f"//graph:{mode}", f"--execution_log_json_file={self.log}", *flags)
        seconds = time.perf_counter() - began
        memory.stop.set()
        memory.join()
        actions, text, at = collections.Counter(), self.log.read_text(), 0
        decoder = json.JSONDecoder()
        while text[at:].strip():
            at += len(text[at:]) - len(text[at:].lstrip())
            entry, at = decoder.raw_decode(text, at)
            actions[entry["mnemonic"]] += not entry.get("cacheHit")
        return {"seconds": seconds, "actions": {k: n for k, n in sorted(actions.items()) if n}, "peak": memory.peak}

    def library(self, mode):
        return sha(self.dir / f"bazel-bin/graph/lib{mode}.so")

    def write(self, name, text):
        (self.dir / "graph" / name).write_text(text, encoding="utf-8")

    def measure(self, mode, repeats, clean_repeats):
        self.write("shared.crust", shared())
        self.write("u0_leaf.crust", crust_unit(0))
        report, clean = {}, []

        def scenario(name, edit, *flags, times=repeats):
            runs = []
            for i in range(times):
                edit(i)
                runs.append(self.build(mode, *flags))
            assert all(r["actions"] == runs[0]["actions"] for r in runs), name
            report[name] = {"median_seconds": round(statistics.median(r["seconds"] for r in runs), 2),
                            "all_seconds": [round(r["seconds"], 2) for r in runs],
                            "actions": runs[0]["actions"], "actions_total": sum(runs[0]["actions"].values()),
                            "peak_tool_rss_mb": round(max(r["peak"] for r in runs) / 1e6)}

        scenario("clean", lambda i: self.run("clean"), times=clean_repeats)
        original = self.library(mode)
        scenario("no_op", lambda i: None)
        scenario("comment_edit", lambda i: self.write("u0_leaf.crust", crust_unit(0) + f"// note {i}\n"))
        scenario("leaf_edit", lambda i: self.write("u0_leaf.crust", crust_unit(0, 100 + 2 * i)))
        leaf = self.library(mode)
        assert leaf != original, "the edit must reach the library"
        scenario("shared_interface_edit", lambda i: self.write("shared.crust", shared(i + 1)))
        edited = self.library(mode)

        # A stale cache entry would show up here as a different library.
        self.run("clean")
        self.build(mode)
        clean.append(self.library(mode) == edited)
        self.write("shared.crust", shared())
        self.run("clean")
        disk = f"--disk_cache={self.root / 'disk'}-{mode}"
        self.build(mode, disk)
        clean.append(self.library(mode) == leaf)
        scenario("clean_with_disk_cache", lambda i: self.run("clean"), disk)
        clean.append(self.library(mode) == leaf)
        assert all(clean), "incremental output differs from a clean build"
        report["incremental_equals_clean"] = True
        base = report["clean"]["median_seconds"]
        report["leaf_edit_speedup_vs_clean"] = round(base / report["leaf_edit"]["median_seconds"], 1)
        return report

    def close(self):
        subprocess.run([*self.start, "shutdown"], cwd=self.dir, capture_output=True)
        subprocess.run(["chmod", "-R", "u+w", str(self.root)], capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bazel", required=True, type=Path)
    parser.add_argument("--repository-cache", type=Path)
    parser.add_argument("--units", type=int, nargs="+", default=[11, 106])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--clean-repeats", type=int, default=2)
    options = parser.parse_args()
    if min(options.units) < 2:
        parser.error("a graph needs at least two units")
    if sha(options.bazel) != BAZEL_SHA256:
        parser.error("this is not the pinned Bazel 8.4.2 linux-x86_64 binary")
    cpu = next((line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), platform.machine())
    result = {"schema": "crust/llvm-host-incremental/v1", "scope": "one machine, generated synthetic modules",
              "machine": {"cpu": cpu, "cores": os.cpu_count()}, "repeats": options.repeats, "clean_repeats": options.clean_repeats, "graphs": []}
    with tempfile.TemporaryDirectory() as name:
        temp = Path(name)
        downloads = (options.repository_cache or temp / "downloads").resolve()
        for units in options.units:
            graph = Graph(options.bazel.resolve(), temp, downloads, units)
            try:
                result["graphs"].append({"units": units, "modules": 3 * units + 2, "source_lines": graph.lines,
                                         **{mode: graph.measure(mode, options.repeats, options.clean_repeats) for mode in ("native", "thin")}})
            finally:
                graph.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
