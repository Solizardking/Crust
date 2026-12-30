#!/usr/bin/env python3
"""Remove each guard of the price pause in turn, build the program again and run the Rust tests of the rule.

    python guards.py CHECKOUT                 # percolator-prog with price-pause.patch applied

A test has to fail for every guard. Needs cargo-build-sbf with platform tools v1.52, and a built
`cargo test --test crust_price_pause --no-run`. Works on a copy, a few minutes for each guard. No network, no key.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CHECKOUT = Path(sys.argv[1]).resolve()
base = (CHECKOUT / "src/v16_program.rs").read_text(encoding="utf-8")


def cut(a, which=0):
    parts=base.split(a); assert len(parts)>which+1,a
    return a.join(parts[:which+1])+a.join(['']+parts[which+1:])[len(a):]
one='            require_current_price_view(&cfg, &group, asset_index_usize)?;\n'
A='            require_current_prices_for_positions_view(&cfg, &group, &account_a)?;\n            require_current_prices_for_positions_view(&cfg, &group, &account_b)?;\n'
closure='''                if require_current_prices_for_positions_view(cfg, group, portfolio).is_err() {
                    return Err(V16Error::LockActive);
                }
'''
hold='''                            oracle_profile.oracle_target_publish_time =
                                oracle_profile_before.oracle_target_publish_time;
'''
ins='            require_current_price_view(cfg, group, asset_index)?;\n        }\n        Ok(false)'
M=[('single trade',cut(A,which=0).replace(one,'')),
('batch trade',cut(A,which=1).replace('                require_current_price_view(&cfg, &group, asset_index)?;\n','',1)),
('conversion',cut(closure,which=0)),('reduce alone',cut(closure,which=1)),
('insurance',base.replace(ins,'        }\n        Ok(false)')),('held-back time',cut(hold)),
('exit needed',base.replace('cfg.permissionless_resolve_stale_slots == 0\n            || !oracle_v16::profile_is_hybrid(&profile)','!oracle_v16::profile_is_hybrid(&profile)')),
('settings',base.replace('hybrid_soft_stale_slots != constants::NO_AFTER_HOURS_SLOTS\n            || conf','hybrid_soft_stale_slots == 0\n            || conf'))]


def main():
    deps = CHECKOUT / "target/debug/deps"
    test = max((f for f in deps.glob("crust_price_pause-*") if not f.suffix), key=os.path.getmtime)
    survived = []
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "program"
        shutil.copytree(CHECKOUT, work, ignore=shutil.ignore_patterns("debug", ".git"))
        for name, text in M:
            if text == base:
                raise SystemExit(f"{name}: the guard was not found")
            (work / "src/v16_program.rs").write_text(text, encoding="utf-8")
            subprocess.run(["cargo-build-sbf", "--tools-version", "v1.52", "--arch", "v0", "--", "--locked"], cwd=work, check=True, capture_output=True)
            run = subprocess.run([test], cwd=CHECKOUT, env={**os.environ, "PERCOLATOR_FUZZ_SBF": str(work / "target/deploy/percolator_prog.so")}, capture_output=True, text=True)
            failed = re.findall(r"test (\S+) \.\.\. FAILED", run.stdout)
            survived += [] if failed else [name]
            print(f"{name}: {', '.join(failed) or 'NOT NOTICED'}", flush=True)
    return len(survived)


if __name__ == "__main__":
    raise SystemExit(main())
