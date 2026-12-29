#!/bin/bash
# Apple Silicon only. Use a fresh virtual environment and a temporary local ledger.
set -euo pipefail
version=${1-4.3.2}
if [[ $# -gt 1 || ( "$version" != 4.3.2 && "$version" != 4.4.2 && "$version" != 4.5.2 ) ]]; then
  echo "Usage: bash $0 [4.3.2|4.4.2|4.5.2]" >&2
  exit 2
fi
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || {
  echo 'This replay requires an Apple Silicon Mac running natively.' >&2
  exit 2
}
python3.12 --version
if [[ "${CRUST_SUITE:-0}" == 1 ]]; then
  mkdir -p "$HOME/Crust-replays"
  dir=$(mktemp -d "$HOME/Crust-replays/agave-$version.XXXXXXXX")
else
  dir=$(mktemp -d)
fi
echo "Replay directory: $dir"
git rev-parse HEAD | tee "$dir/revision.txt"
if [[ "$version" != 4.3.2 ]]; then
  # For 4.5.2 upstream publishes only Linux binaries for this release.
  validator=${AGAVE_VALIDATOR:-$(command -v solana-test-validator || true)}
  if [[ ! -f "$validator" || ! -x "$validator" ]]; then
    echo "Set AGAVE_VALIDATOR to a trusted local $version solana-test-validator executable." >&2
    exit 2
  fi
  actual=$("$validator" --version)
  if [[ "$actual" != "solana-test-validator $version "* ]]; then
    echo "Expected solana-test-validator $version, found $actual" >&2
    exit 2
  fi
else
  curl -fsSL --max-time 180 \
    https://github.com/anza-xyz/agave/releases/download/v4.3.2/solana-release-aarch64-apple-darwin.tar.bz2 \
    -o "$dir/agave.tar.bz2"
  (
    cd "$dir"
    echo '5439bd2a42c9e8b39923377361a14c9267f6ce699308f9255fb71c3017af76fd  agave.tar.bz2' | shasum -a 256 -c -
    tar -xjf agave.tar.bz2 solana-release/bin/solana-test-validator
  )
  validator="$dir/solana-release/bin/solana-test-validator"
fi
shasum -a 256 "$validator" | tee "$dir/validator.sha256"
python3.12 -m venv "$dir/venv"
py="$dir/venv/bin/python"
"$py" -m pip install --only-binary=:all: -r native/requirements-replay.txt
"$py" -m crustcli compile native/examples/checked_debit.crust --target sbpf-canary --out "$dir/checked-debit.so"
shasum -a 256 "$dir/checked-debit.so" | tee "$dir/elf.sha256"
set --
if [[ "${CRUST_SUITE:-0}" == 1 ]]; then
  "$py" scripts/check_program_library.py | tee "$dir/library.json"
  "$py" -m unittest discover -s tests -p 'test_agave_suite.py'
  set -- --suite
fi
"$py" -m native.agave_replay "$@" --agave-version "$version" --validator "$validator" \
  --elf "$dir/checked-debit.so" --log-dir "$dir/logs" | tee "$dir/replay.txt"
if [[ "${CRUST_SUITE:-0}" == 1 ]]; then
  "$py" scripts/summarize_agave.py "$dir/replay.txt" | tee "$dir/summary.json"
fi
