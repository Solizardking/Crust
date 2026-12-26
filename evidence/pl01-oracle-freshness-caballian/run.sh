#!/bin/sh
# One-command reproducible replay for PL-01 (offline, synthetic fixtures only).
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=${CRUST_ROOT:-$(CDPATH= cd -- "$HERE/../.." && pwd)}
cd "$HERE"
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$ROOT"

python3 -m crustcli check oracle_freshness.crust > check.log 2>&1
python3 -m crustcli compact oracle_freshness.crust > oracle_freshness.compact.crust
python3 -m crustcli compile --target python oracle_freshness.crust \
    --out oracle_freshness.compiled.py > compile_py.log 2>&1
python3 -m crustcli compile --target ir-json oracle_freshness.crust \
    --out oracle_freshness.ir.json > compile_ir.log 2>&1
python3 make_fixtures.py > fixtures.log 2>&1
python3 check_pl01.py --crust-module oracle_freshness.compiled.py > verify.log 2>&1
python3 build_receipt.py > receipt.log 2>&1
printf 'PL-01 replay: '
cat verify.log
