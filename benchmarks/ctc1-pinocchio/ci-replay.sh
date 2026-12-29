#!/usr/bin/env bash
# Fixed-input replay of the locked CTC1 benchmark. No deploy path, keys or RPC.
# Run from the repository root:
#   SBF_PLATFORM_TOOLS=/path/to/platform-tools bash benchmarks/ctc1-pinocchio/ci-replay.sh [REPORT]
# Exits nonzero if any artifact, digest, verdict vector or CU summary drifts
# from workload-v1.json / environment-v1.json.
set -euo pipefail
here=benchmarks/ctc1-pinocchio
out=$(bash "$here/reproduce.sh" | tail -n 1)
python3 "$here/check_lock.py" "$out" --report "${1:-$out/report-v1.json}"
