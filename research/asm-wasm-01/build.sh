#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
rm -rf native/checked_debit_x86_64.o native/libchecked_debit.so wasm/checked_debit.wasm results
mkdir -p results
bash scripts/build_once.sh
python3 scripts/repro_check.py
python3 scripts/create_receipt.py
python3 -m unittest discover -s tests -v 2>&1 | tee results/test-run.log
python3 scripts/create_receipt.py
python3 scripts/verify_receipt.py
printf '\nBUILD COMPLETE\n'
