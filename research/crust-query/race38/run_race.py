"""Run Kova's build_vs_run harness unmodified, passing any proxy settings to its download steps only."""
import os
import sys
from pathlib import Path

if not os.environ.get('KOVA_REPO'):
    raise SystemExit('set KOVA_REPO to a checkout of github.com/kovalang-org/kova')
sys.path[:0] = [str(Path(os.environ['KOVA_REPO']).resolve() / 'bench')]
from build_vs_run import builds
import json
import subprocess

# Opt in for the new race; historical receipts and default harness unchanged.
if os.environ.get("CQ_RACE_PINSET") == "v2":
    pin = json.loads((Path(__file__).resolve().parent / "repins-v2.json").read_text())
    checkout = Path(os.environ["KOVA_REPO"]).resolve()
    actual = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    if actual != pin["kova"]["commit"]:
        raise SystemExit("CQ race v2 requires the pinned Kova 0.3.0 checkout")
    for path, key in (("sources.json", "sources_json_git_blob"), ("builds.py", "builds_py_git_blob"), ("checks.py", "checks_py_git_blob")):
        digest = subprocess.check_output(["git", "hash-object", str(checkout / "bench/build_vs_run" / path)], text=True).strip()
        if digest != pin["kova"][key]:
            raise SystemExit("CQ race v2 harness file differs: " + path)
    builds.SOURCES["kjq"] = [pin["kjq"]["repo"], pin["kjq"]["commit"]]
    builds.SOURCES["jq"] = [pin["jq"]["archive"], pin["jq"]["commit"], pin["jq"]["archive_sha256"]]
KEYS = [k for k in os.environ if k.lower() in ('https_proxy','http_proxy','no_proxy','ssl_cert_file','cargo_http_cainfo','git_ssl_cainfo')]
original_run, original_env = builds.run, builds.environment
def run(args, **kw):
    if kw.get('env') is not None and list(map(str, args[:2])) in (['cargo','fetch'], ['go','build']):
        kw['env'] = dict(kw['env'], **{k: os.environ[k] for k in KEYS})
    return original_run(args, **kw)
builds.run = run
from build_vs_run import run as harness
if __name__ == "__main__":
    harness.main()
