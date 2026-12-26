"""Run Kova's build_vs_run harness unmodified, passing any proxy settings to its download steps only."""
import os
import sys
from pathlib import Path

if not os.environ.get('KOVA_REPO'):
    raise SystemExit('set KOVA_REPO to a checkout of github.com/kovalang-org/kova')
sys.path[:0] = [str(Path(os.environ['KOVA_REPO']).resolve() / 'bench')]
from build_vs_run import builds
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
