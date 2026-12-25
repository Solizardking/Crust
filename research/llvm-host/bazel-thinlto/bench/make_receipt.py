"""Assemble crust-polyglot-llvm-receipt/v1 from bench results + toolchain facts.

    python3 bench/make_receipt.py --results bench/results/*.json \
        [--extra name=path.json ...] --out bench/receipt.json

Run from research/llvm-host/bazel-thinlto after the benches, with the Bazel server idle.
Toolchain facts are read from the Bazel external repositories this workspace
pinned (paths come from `bazel info output_base`).
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BAZEL = os.environ.get("BAZEL", "bazel")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def out(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return (r.stdout or r.stderr).strip()


def fit(xs, ys):
    """Least-squares y = a + b*x."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return my - b * mx, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", nargs="+", type=Path, required=True)
    ap.add_argument("--extra", action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    base = Path(out([BAZEL, "info", "output_base"], cwd=HERE))
    ext = base / "external"
    llvm = ext / "+llvm+llvm_toolchain"
    zig_dir = ext / "hermetic_cc_toolchain++toolchains+zig_config"
    py = next((ext / d for d in sorted(os.listdir(ext))
               if d.startswith("rules_python++python+python_3_12_") and "host" not in d), None)
    py_bin = py / "bin/python3" if py else None
    lock = json.loads((HERE / "MODULE.bazel.lock").read_text()) if (HERE / "MODULE.bazel.lock").exists() else {}

    toolchains = {
        "bazel": {"version": out([BAZEL, "--version"], cwd=HERE),
                  "pinned_by": "research/llvm-host/bazel-thinlto/.bazelversion",
                  "bazelisk_sha256": sha(out(["which", BAZEL]))},
        "zig": {"version": out([str(zig_dir / "zig"), "version"]),
                "clang_inside_zig_cc": out([str(zig_dir / "zig"), "cc", "--version"]).splitlines()[0],
                "release_tarball_sha256": "958ed7d1e00d0ea76590d27666efbf7a932281b3d7ba0c6b01b0ff26498f667f",
                "binary_sha256": sha(zig_dir / "zig"),
                "pinned_by": "hermetic_cc_toolchain 4.3.0 (zig_sdk.bzl VERSION + HOST_PLATFORM_SHA256)"},
        "llvm": {"release": "20.1.8",
                 "release_tarball": "LLVM-20.1.8-Linux-ARM64.tar.xz",
                 "release_tarball_sha256": "b855cc17d935fdd83da82206b7a7cfc680095efd1e9e8182c4a05e761958bef8",
                 "clang_version": out([str(llvm / "bin/clang-20"), "--version"]).splitlines()[0],
                 "tools_sha256": {t: sha(llvm / "bin" / t) for t in sorted(os.listdir(llvm / "bin"))
                                  if not (llvm / "bin" / t).is_symlink()},
                 "pinned_by": "research/llvm-host/bazel-thinlto/tools/llvm.bzl"},
        "python": {"version": out([str(py_bin), "--version"]) if py_bin else None,
                   "interpreter_sha256": sha(py_bin.resolve()) if py_bin else None,
                   "pinned_by": "rules_python 2.5.2 python.toolchain(python_version = 3.12)"},
        "bazel_modules": {"hermetic_cc_toolchain": "4.3.0", "rules_python": "2.5.2",
                          "rules_cc": "0.2.14 (requested)", "platforms": "1.0.0"},
        "module_lock_sha256": sha(HERE / "MODULE.bazel.lock") if lock else None,
    }
    mem = Path("/proc/meminfo").read_text().splitlines()[0] if Path("/proc/meminfo").exists() else None
    host = {"uname": " ".join(platform.uname()), "machine": platform.machine(),
            "cpus": os.cpu_count(), "meminfo": mem,
            "os_release": out(["sh", "-c", ". /etc/os-release; echo $PRETTY_NAME"]),
            "root_fs": out(["df", "-h", "/"]).splitlines()[-1]}

    runs = []
    for p in sorted(a.results):
        runs.append(json.loads(p.read_text()))
    runs.sort(key=lambda r: r["generated"]["total_lines"])

    table = []
    for r in runs:
        e = r.get("edit_rebuild", {})
        table.append({
            "loc": r["generated"]["total_lines"],
            "lines_by_language": r["generated"]["lines"],
            "modules": r["generated"]["modules"],
            "clean_build_thin_s": r["clean_build_thin"]["seconds"],
            "full_lto_tail_s": r["full_lto_tail_after_shared_bitcode"]["seconds"],
            "noop_thin_s": r["noop_rebuild_thin"]["seconds"],
            "edit_thin_s": {k: v["thinlto"]["seconds"] for k, v in e.items()},
            "edit_thin_backends_rerun": {k: v["thinlto"].get("thin_backends_rerun") for k, v in e.items()},
            "edit_full_s": {k: v["full_lto"]["seconds"] for k, v in e.items()},
            "binary_bytes": r["sizes_bytes"],
            "runs_ok": r["run_thin"]["exit"] == 0 and r["run_full"]["exit"] == 0,
            "exports_checked": r["exports_check"]["exports_checked"],
            "exports_failures": r["exports_check"]["failures"],
            "repro": r["reproducibility"],
        })

    extrap = None
    if len(table) >= 2:
        xs = [t["loc"] for t in table]
        target = 10_000_000
        series = {"clean_build_thin_s": [t["clean_build_thin_s"] for t in table],
                  "noop_thin_s": [t["noop_thin_s"] for t in table]}
        for lang in ("cpp", "zig", "crust"):
            series[f"edit_thin_{lang}_s"] = [t["edit_thin_s"].get(lang) for t in table]
            series[f"edit_full_{lang}_s"] = [t["edit_full_s"].get(lang) for t in table]
        extrap = {"label": "EXTRAPOLATION, NOT MEASURED",
                  "method": "least-squares linear fit y = a + b*LoC over the measured sizes on this "
                            "2-vCPU aarch64 sandbox, evaluated at 10,000,000 LoC; same generator mix, "
                            "no remote cache, no remote execution. Real 10M builds need a real host "
                            "with remote cache/execution; treat as an order-of-magnitude guide only.",
                  "at_loc": target, "fits": {}}
        for k, ys in series.items():
            if any(y is None for y in ys):
                continue
            a0, b0 = fit(xs, ys)
            extrap["fits"][k] = {"a_s": round(a0, 3), "b_s_per_loc": b0,
                                 "predicted_s_at_10M": round(a0 + b0 * target, 1)}

    receipt = {
        "schema": "crust-polyglot-llvm-receipt/v1",
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "claim": ("Host binaries are executable evidence only. No proof claim attaches to "
                  "optimised host code; Crust proof claims stay with the sBPF path."),
        "repo_commit_base": out(["git", "rev-parse", "HEAD"], cwd=HERE),
        "pipeline": {
            "cpp": "cc_library via hermetic_cc_toolchain (zig c++) -O3 -flto=thin -> ThinLTO bitcode objects",
            "zig": "zig build-obj -OReleaseFast -femit-llvm-bc -> clang -x ir -O3 -flto=thin (summary)",
            "crust": "crust_llvm.py (research lowering on pinned CPython) -> clang -x ir -O3 -flto=thin",
            "link": "ld.lld --thinlto-index-only (one action) -> per-module clang -O3 -fthinlto-index "
                    "backend (one action each, unused_inputs_list = modules not imported) -> "
                    "cc_binary link with zig c++ (-rdynamic keeps Crust exports)",
            "full_lto_baseline": "llvm-link all -> opt -passes=internalize,lto<O3> -> clang codegen -> same link",
        },
        "toolchains": toolchains,
        "host": host,
        "table": table,
        "extrapolation_10M": extrap,
        "runs": runs,
    }
    for item in a.extra:
        name, path = item.split("=", 1)
        receipt[name] = json.loads(Path(path).read_text())
    a.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
