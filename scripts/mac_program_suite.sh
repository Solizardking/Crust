#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CRUST_SUITE=1
export AGAVE_VALIDATOR="${AGAVE_VALIDATOR:-$PWD/../agave-4.5.2/target/release/solana-test-validator}"
exec bash scripts/mac_agave_canary.sh 4.5.2
