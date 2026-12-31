#!/usr/bin/env bash
# End-to-end 5-language SolanaBench v0.1.0 reproduction entrypoint.
# Usage:
#   ./reproduce.sh [--suite oracle|matched|both] [--samples 10|10000] [--skip-lean] [--with-proofs] [--with-kernel-proofs] [--jobs 4]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
SUITE="matched"; SAMPLES=10000; SKIP_LEAN=0; PROOFS=0; KPROOFS=0; JOBS=4
while [ $# -gt 0 ]; do
  case "$1" in
    --suite) SUITE="$2"; shift 2 ;;
    --samples) SAMPLES="$2"; shift 2 ;;
    --skip-lean) SKIP_LEAN=1; shift ;;
    --with-proofs) PROOFS=1; shift ;;
    --with-kernel-proofs) KPROOFS=1; shift ;;
    --jobs) JOBS="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

case "$SUITE" in matched|oracle|both) ;; *) echo "Invalid suite" >&2; exit 2 ;; esac
if [ "$KPROOFS" = 1 ]; then PROOFS=1; fi
if [ "$SKIP_LEAN" = 1 ] && [ "$PROOFS" = 1 ]; then echo "Cannot check proofs with --skip-lean" >&2; exit 2; fi
if ! [[ "$JOBS" =~ ^[1-9][0-9]*$ && "$SAMPLES" =~ ^[1-9][0-9]*$ ]] || (( SAMPLES < 10 || SAMPLES > 10000 )); then echo "Invalid sample count or jobs" >&2; exit 2; fi
CRUST_REV="566109af104b81d76e9ea4697ddf41fdb96b1768"
SKIP_LEAN="$SKIP_LEAN" CRUST_REV="$CRUST_REV" bash "$ROOT/scripts/fetch.sh"

WORK="$ROOT/.work"
mkdir -p "$WORK"

run_suite() {
  local name="$1" lean_mod="$2"
  echo "=== Suite: $name (samples=$SAMPLES) ==="
  python3 -IB "$ROOT/scripts/compile_crust.py" "$ROOT/implementations/crust-$name" "$ROOT/.deps/crust-$CRUST_REV" "$WORK/crust-$name" "$CRUST_REV"
  if [ "$name" = oracle ] || [ "$SKIP_LEAN" = 1 ]; then
    # 4-way (all 48 workloads)
    rm -rf "$WORK/four-$name" && mkdir -p "$WORK/four-$name"
    seq 0 47 | xargs -P "$JOBS" -I{} node "$ROOT/scripts/replay.mjs" \
      --suite "$name" --samples "$SAMPLES" --arms root,rt,rs,crust --workload {} \
      --base-dir "$ROOT/.deps/mycelium" --crust-dir "$WORK/crust-$name" --out "$WORK/four-$name" >/dev/null
    python3 -IB "$ROOT/scripts/summarize.py" "$WORK/four-$name" "$WORK/receipt-four-$name.json" --suite "$name" --samples "$SAMPLES" --crust-build "$WORK/crust-$name/crust-build.json"
  fi

  if [ "$SKIP_LEAN" = "0" ]; then
    local lflags=()
    [ "$PROOFS" = "1" ] && lflags+=(--proofs)
    [ "$KPROOFS" = "1" ] && lflags+=(--kernel-proofs)
    python3 -IB "$ROOT/scripts/compile_lean.py" "$ROOT/implementations/lean-$name" "$lean_mod" "$WORK/lean-$name" ${lflags[@]+"${lflags[@]}"}
    for prof in certify default; do
      rm -rf "$WORK/five-$name-$prof" && mkdir -p "$WORK/five-$name-$prof"
      seq 0 47 | xargs -P "$JOBS" -I{} node "$ROOT/scripts/replay.mjs" \
        --suite "$name" --samples "$SAMPLES" --arms root,rt,rs,crust,lean --workload {} \
        --base-dir "$ROOT/.deps/mycelium" --crust-dir "$WORK/crust-$name" --lean-dir "$WORK/lean-$name/$prof" \
        --out "$WORK/five-$name-$prof" >/dev/null
      python3 -IB "$ROOT/scripts/summarize.py" "$WORK/five-$name-$prof" "$WORK/receipt-five-$name-$prof.json" \
        --suite "$name" --samples "$SAMPLES" --crust-build "$WORK/crust-$name/crust-build.json" --lean-build "$WORK/lean-$name/$prof/lean-build.json"
    done
  fi
}

case "$SUITE" in
  oracle)  run_suite oracle  SolanaBench ;;
  matched) run_suite matched SolanaBenchMatched ;;
  both)    run_suite oracle  SolanaBench; run_suite matched SolanaBenchMatched ;;
  *) echo "Unknown suite: $SUITE" >&2; exit 2 ;;
esac
echo "Done. Receipts written under $WORK/receipt-*.json"
