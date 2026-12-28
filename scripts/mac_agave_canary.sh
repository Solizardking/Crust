#!/bin/bash
# Apple Silicon only. Use a fresh virtual environment and a temporary local ledger.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || {
  echo 'This replay requires an Apple Silicon Mac running natively.' >&2
  exit 2
}
python3.12 --version
dir=$(mktemp -d)
echo "Replay directory: $dir"
git rev-parse HEAD | tee "$dir/revision.txt"
curl -fsSL --max-time 180 \
  https://github.com/anza-xyz/agave/releases/download/v4.3.2/solana-release-aarch64-apple-darwin.tar.bz2 \
  -o "$dir/agave.tar.bz2"
(
  cd "$dir"
  echo '5439bd2a42c9e8b39923377361a14c9267f6ce699308f9255fb71c3017af76fd  agave.tar.bz2' | shasum -a 256 -c -
  tar -xjf agave.tar.bz2 solana-release/bin/solana-test-validator
)
python3.12 -m venv "$dir/venv"
py="$dir/venv/bin/python"
"$py" -m pip install --only-binary=:all: -r native/requirements-replay.txt
"$py" -m crustcli compile native/examples/checked_debit.crust --target sbpf-canary --out "$dir/checked-debit.so"
shasum -a 256 "$dir/checked-debit.so" | tee "$dir/elf.sha256"
"$py" -m native.agave_replay --validator "$dir/solana-release/bin/solana-test-validator" \
  --elf "$dir/checked-debit.so" --log-dir "$dir/logs" | tee "$dir/replay.txt"
