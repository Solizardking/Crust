"""Measure the polyglot ThinLTO pipeline at one synthetic size.

    python3 bench/bench.py --loc 50000 --out bench/results/50k.json [--no-repro]

Per size: generate -> bazel clean -> clean build (ThinLTO binary + exports
check) -> full-LTO tail -> no-op rebuild -> one-file edit per language
(C++, Zig, Crust) timed separately for ThinLTO and full LTO -> second clean
build and byte-for-byte comparison of both binaries.

"Clean" means `bazel clean` (all build outputs gone) with warm toolchain
caches: the Bazel repository cache (pinned archives) and zig's own libc /
libc++ cache (see README.md). Run from research/llvm-host/bazel-thinlto.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
GEN = HERE / "gen_out"
BAZEL = os.environ.get("BAZEL", "bazel")


def sh(cmd, check=True):
    t0 = time.monotonic()
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    dt = time.monotonic() - t0
    if check and r.returncode != 0:
        sys.stderr.write(r.stdout[-4000:] + r.stderr[-8000:])
        raise SystemExit(f"command failed: {' '.join(cmd)}")
    return dt, r


def loadavg():
    try:
        return Path("/proc/loadavg").read_text().split()[0]
    except OSError:
        return None


def bazel_build(*targets):
    before = loadavg()
    dt, r = sh([BAZEL, "build", *targets])
    m = re.search(r"INFO: (\d+) processes?: (.*)", r.stderr)
    # loadavg is recorded because the sandbox is shared: other workloads can
    # run concurrently and inflate wall-clock times.
    return {"seconds": round(dt, 2), "processes": int(m.group(1)) if m else None,
            "process_detail": m.group(2) if m else None,
            "loadavg_1m_before": before, "loadavg_1m_after": loadavg()}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def objs():
    root = HERE / "bazel-bin/gen_out/thin.idx"
    return {str(p): p.stat().st_mtime_ns for p in root.rglob("*.o")}


def du(path):
    total = 0
    for p in Path(path).rglob("*"):
        if p.is_file() and not p.is_symlink():
            total += p.stat().st_size
    return total


EDITS = {
    # (file, old, new-with-{v}) -- a semantic one-line change in the first fn
    "cpp": ("cpp/m0.cc", "  r += ", "  r += {v}u + "),
    "zig": ("zig/z0.zig", "    return acc;", "    return acc +% {v};"),
    "crust": ("crust/c0.crust", "else { c + 0 }", "else { c + {v} }"),
}


def edit(lang, v):
    rel, old, new = EDITS[lang]
    p = GEN / rel
    text = p.read_text()
    if v is None:
        p.write_text(p.with_suffix(p.suffix + ".orig").read_text())
        p.with_suffix(p.suffix + ".orig").unlink()
        return
    orig = p.with_suffix(p.suffix + ".orig")
    if not orig.exists():
        orig.write_text(text)
    base = orig.read_text()
    assert old in base, (lang, old)
    p.write_text(base.replace(old, new.replace("{v}", str(v)), 1))


def run_bin(name):
    r = subprocess.run([str(HERE / "bazel-bin/gen_out" / name)], capture_output=True, text=True)
    return {"exit": r.returncode, "stdout": r.stdout.strip()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loc", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-repro", action="store_true")
    a = ap.parse_args()
    res = {"loc_target": a.loc, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def save():
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n")

    sh([sys.executable, "gen/generate.py", "--loc", str(a.loc), "--out", "gen_out"])
    res["generated"] = json.loads((GEN / "gen_meta.json").read_text())
    save()
    sh([BAZEL, "clean"])
    res["clean_build_thin"] = bazel_build("//gen_out:app_thin", "//gen_out:exports_check")
    save()
    res["full_lto_tail_after_shared_bitcode"] = bazel_build("//gen_out:app_full")
    res["run_thin"] = run_bin("app_thin")
    res["run_full"] = run_bin("app_full")
    res["exports_check"] = json.loads((HERE / "bazel-bin/gen_out/exports_check.json").read_text())
    res["exports_check"].pop("results", None)
    h1 = {"app_thin": sha(HERE / "bazel-bin/gen_out/app_thin"),
          "app_full": sha(HERE / "bazel-bin/gen_out/app_full")}
    res["sizes_bytes"] = {
        "app_thin": (HERE / "bazel-bin/gen_out/app_thin").stat().st_size,
        "app_full": (HERE / "bazel-bin/gen_out/app_full").stat().st_size,
        "bitcode_and_objects_tree": du(HERE / "bazel-bin/gen_out"),
    }
    save()
    res["noop_rebuild_thin"] = bazel_build("//gen_out:app_thin")
    res["noop_rebuild_full"] = bazel_build("//gen_out:app_full")
    save()
    res["edit_rebuild"] = {}
    total_mods = None
    for lang in ("cpp", "zig", "crust"):
        before = objs()
        total_mods = len(before)
        edit(lang, 1)
        thin = bazel_build("//gen_out:app_thin")
        after = objs()
        thin["thin_backends_rerun"] = sum(1 for k, v in after.items() if before.get(k) != v)
        thin["modules"] = total_mods
        edit(lang, 2)
        full = bazel_build("//gen_out:app_full")
        edit(lang, None)
        bazel_build("//gen_out:app_thin", "//gen_out:app_full")  # restore, untimed
        res["edit_rebuild"][lang] = {"file": EDITS[lang][0], "thinlto": thin, "full_lto": full}
        save()
    if not a.no_repro:
        sh([BAZEL, "clean"])
        res["clean_build_2"] = bazel_build("//gen_out:app_thin", "//gen_out:app_full")
        h2 = {"app_thin": sha(HERE / "bazel-bin/gen_out/app_thin"),
              "app_full": sha(HERE / "bazel-bin/gen_out/app_full")}
        res["reproducibility"] = {"build_1": h1, "build_2": h2, "identical": h1 == h2}
    else:
        res["reproducibility"] = {"build_1": h1, "build_2": None, "identical": None,
                                  "skipped": "second clean build not run at this size"}
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save()
    print(json.dumps({"loc": res["generated"]["total_lines"],
                      "clean": res["clean_build_thin"]["seconds"],
                      "repro": res["reproducibility"]["identical"]}))


if __name__ == "__main__":
    main()
