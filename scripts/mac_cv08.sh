#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
py="${1:-python3.12}"
validator="${AGAVE_VALIDATOR:-$PWD/../agave-4.5.2/target/release/solana-test-validator}"
export PYTHONDONTWRITEBYTECODE=1
"$py" -c 'import solders, sys; sys.exit(0 if solders.__version__ == "0.29.0" else 1)'
"${LEAN_BIN:-lean}" --version | grep 'version 4.36.0,'
mkdir -p "$HOME/Crust-replays"
out=$(mktemp -d "$HOME/Crust-replays/cv08.XXXXXXXX")
echo "Evidence directory: $out"
git rev-parse HEAD > "$out/revision.txt"
"$py" -m unittest discover -s tests -p test_cv08.py
echo "Running 1000 blocks, interruption, recovery and Lean replay"
"$py" -m native.cv08 "$out" | tee "$out/ledger.json"
diff -u research/cv08/reference.json "$out/ledger.json"
echo "Ledger matched. Checking 100 isolated snapshots on Agave."
shasum -a 256 "$validator" > "$out/validator.sha256"
"$py" -c 'from compiler.sbpf_canary import compile_sbpf; from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(compile_sbpf(Path("native/examples/checked_debit.crust").read_text()))' "$out/debit.so"
"$py" -m native.agave_replay --cv08-db "$out/recovered.db" --agave-version 4.5.2 \
  --validator "$validator" --elf "$out/debit.so" --log-dir "$out/logs" > "$out/agave.json"
"$py" -c 'import json,sys; r=json.load(open(sys.argv[1]))["cv08"]; del r["rows"]; print(json.dumps(r, indent=2))' "$out/agave.json"
