#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
py="${1:-python3.12}"
validator="${AGAVE_VALIDATOR:-$PWD/../agave-4.5.2/target/release/solana-test-validator}"
export PYTHONDONTWRITEBYTECODE=1
"$py" -c 'import solders, sys; sys.exit(0 if solders.__version__ == "0.29.0" else 1)'
mkdir -p "$HOME/Crust-replays"
out=$(mktemp -d "$HOME/Crust-replays/cv07.XXXXXXXX")
echo "Evidence directory: $out"
git rev-parse HEAD > "$out/revision.txt"
shasum -a 256 "$validator" > "$out/validator.sha256"
"$py" -m unittest discover -s tests -p test_cv07.py
if "${LEAN_BIN:-lean}" --version 2>/dev/null | grep -q 'version 4.36.0,'; then
  "$py" -m native.cv07 > "$out/reference.json"
  diff -u research/cv07/reference.json "$out/reference.json"
  echo "Local Lean and LiteSVM replay matched"
  echo local > "$out/reference-mode.txt"
else
  echo "Lean 4.36.0 unavailable. Comparing with pinned reference only."
  echo pinned > "$out/reference-mode.txt"
fi
"$py" -c 'from compiler.sbpf_canary import compile_sbpf; from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(compile_sbpf(Path("native/examples/checked_debit.crust").read_text()))' "$out/debit.so"
"$py" -m native.agave_replay --cv07 --agave-version 4.5.2 --validator "$validator" \
  --elf "$out/debit.so" --log-dir "$out/logs" > "$out/agave.json"
"$py" -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))["cv07"], indent=2))' "$out/agave.json"
