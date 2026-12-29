#!/bin/bash
# Reuse a previous Mac replay environment without downloading or modifying it.
set -euo pipefail
cd "$(dirname "$0")/.."
py="${1:-python3.12}"
"$py" -c 'import solders; assert solders.__version__ == "0.29.0"'
mkdir -p "$HOME/Crust-replays"
out=$(mktemp -d "$HOME/Crust-replays/cv06.XXXXXXXX")
echo "Evidence directory: $out"
git rev-parse HEAD > "$out/revision.txt"
"$py" -B -m unittest discover -s tests -p 'test_cv06.py'
for name in cv06 cv06_spl; do
  "$py" -B -m "native.$name" > "$out/$name.json"
  diff -u "evidence/cv06-offline/$name.json" "$out/$name.json"
done
echo 'PASS: 10,000 scheduled cases, counter restart, 10 rollback controls and 12 SPL reference operations match.'
