#!/usr/bin/env python3
"""Check a machine for the local validator tests and print the commands. This program starts no validator."""
import argparse
import platform
import shutil
import subprocess
from pathlib import Path

COMMIT = "cc3309b573fc46ea7e5beece3bcfb2b455cf3599"
TESTS = ("test_alpenglow_4", "test_alpenglow_4_1_offline", "test_cluster_partition_1_1_1_alpenglow", "test_restart_node_alpenglow",
         "test_alpenglow_imbalanced_stakes_catchup", "test_alpenglow_basic_equivocation")


def report(agave):
    git = lambda *a: subprocess.run(["git", "-C", str(agave), *a], capture_output=True, text=True).stdout  # noqa: E731
    source = git("show", f"{COMMIT}:local-cluster/tests/local_cluster.rs")
    free = shutil.disk_usage(agave).free / 1e9
    yield "Linux (network namespaces)", platform.system() == "Linux"
    yield f"Agave is at {COMMIT[:12]}", git("rev-parse", "HEAD").strip() == COMMIT
    yield "Agave has no local changes", not git("status", "--porcelain", "--untracked-files=no").strip()
    yield "the six tests are there", all(f"fn {t}()" in source for t in TESTS)
    yield f"30 GB free ({free:.0f} GB)", free >= 30
    yield "cargo and unshare are installed", bool(shutil.which("cargo") and shutil.which("unshare"))


def commands():
    yield "cargo test --release --locked -p solana-local-cluster --test local_cluster --no-run"
    for t in TESTS:
        yield f"unshare -rn sh -c 'ip link set lo up && cargo test --release --locked --offline -p solana-local-cluster --test local_cluster {t} -- --exact --nocapture'"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agave", type=Path, required=True)
    for name, ok in report(p.parse_args().agave):
        print("ok  " if ok else "NO  ", name)
    print("\nAfter the owner's yes, in the Agave folder. The first line needs the network, the others can't use it:\n")
    print("\n".join(commands()))
