"""Smoke test: enter.py must resolve `digest` from scoreboard_inputs, not builds.

    python3 test_enter_digest.py

At pinned Kova v0.3.0, bench/build_vs_run/builds.py no longer exports `digest`;
bench/scoreboard_inputs.py does (see HARNESS-V2-COMPATIBILITY.md). The old
enter.py called builds.digest(...) and died at hash-collection time, after the
whole race had run. This test builds a minimal stub Kova bench tree with that
exact layout — builds has no digest, scoreboard_inputs exports one — loads
enter.py the way a reproducer does (KOVA_REPO set, enter.py's own directory
importable), and asserts the symbol enter.py uses is scoreboard_inputs.digest.
It runs no race and needs no real Kova checkout.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

BUILDS_STUB = '''\
"""Stub of pinned Kova v0.3.0 bench/build_vs_run/builds.py: no digest here."""


def run(*args, **kwargs):
    raise NotImplementedError("stub builds.run must not be called by a smoke test")


environment = {}
KOVA = None
CACHE = None
SUITES = {}
SOURCES = {}
'''

SCOREBOARD_STUB = '''\
"""Stub of pinned Kova v0.3.0 bench/scoreboard_inputs.py: digest lives here."""
import hashlib
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
'''

PROBE = '''\
import enter
import scoreboard_inputs
from build_vs_run import builds

# The fixture must mirror the pin, or the test below proves nothing.
assert not hasattr(builds, "digest"), "stub builds.py must not export digest"
assert enter.digest is scoreboard_inputs.digest, \\
    "enter.digest must resolve via scoreboard_inputs, got %r" % (enter.digest,)
assert enter.digest.__module__ == "scoreboard_inputs"
print(enter.digest(__import__("sys").argv[1]))
'''


def write_stub_kova(root):
    bench = root / "bench"
    package = bench / "build_vs_run"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "builds.py").write_text(BUILDS_STUB)
    (package / "checks.py").write_text("")
    (package / "measure.py").write_text("")
    (package / "run.py").write_text("def main():\n    pass\n")
    (bench / "scoreboard_inputs.py").write_text(SCOREBOARD_STUB)


def main():
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        write_stub_kova(root / "kova")
        sample = root / "sample.bin"
        sample.write_bytes(b"cq race38 digest smoke test\n")
        env = dict(os.environ, KOVA_REPO=str(root / "kova"))
        env.pop("CQ_RACE_PINSET", None)  # pin checks need a real checkout; not this test
        result = subprocess.run(
            [sys.executable, "-c", PROBE, str(sample)],
            cwd=HERE, env=env, capture_output=True, text=True,
        )
        assert result.returncode == 0, (
            "enter.py does not resolve digest via scoreboard_inputs:\n" + result.stderr
        )
        want = hashlib.sha256(sample.read_bytes()).hexdigest()
        assert result.stdout.strip() == want, (result.stdout, want)
    print("enter.py resolves digest via scoreboard_inputs; builds.digest not used")


if __name__ == "__main__":
    main()
