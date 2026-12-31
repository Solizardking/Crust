#!/usr/bin/env bash
# run_agave.sh RATTLESNAKE BIN FILES LOGS PART : stock Agave on the pinned 60 blocks, for agave_receipt.py. See M1-AGAVE.md.
# RATTLESNAKE is the pinned checkout, BIN the folder with its programs `nasdaqday` and `agave`, FILES a new folder in memory (1 GB), LOGS a folder.
# PART: record (make the blocks, write the hashes down), rounds (compare four times), mistakes, forged. THREADS=N for swaps and for signatures (3).
set -euo pipefail
day=$(cd "$1/research/nasdaq-day" && pwd) bin=$(cd "$2" && pwd); mkdir -p "$3" "$4"; files=$(cd "$3" && pwd) logs=$(cd "$4" && pwd) threads=${THREADS:-3}
run(){ # LOG BLOCKS [options]
  local log=$logs/$1.txt blocks=$2 r=0; shift 2; mkdir -p "$files/accounts"
  python3 -B "$day/tools/start.py" env MALLOC_CONF=thp:always,dirty_decay_ms:-1,muzzy_decay_ms:-1 "$bin/agave" "$blocks" --engine=agave "--threads=$threads" \
    "--checks=$threads" "--files=$files/accounts" "--books=$blocks/books.txt" "$@" > "$log" 2>&1 || r=$?
  rm -r "$files/accounts"; echo "$(basename "$log") exit $r"
}
make(){ "$bin/nasdaqday" make "$files/frame" "$files/$1" "--swap=$day/../swap/swap.so" "${@:2}"; }
case $5 in
  record) mkdir -p "$files/frame"; tar -xJf "$day/frame.tar.xz" -C "$files/frame"; make small --swaps=1050000
    run recorded "$files/small" "--record=$files/small.banks" --banks-only
    python3 -B "$day/tools/hashes.py" "$files/small/slots.idx" "$files/small.banks" > "$logs/rows.txt"; "$bin/nasdaqday" fill "$files/small" "$files/small.banks";;
  rounds) for i in 2 3 4 5; do run "round-$i" "$files/small"; done;;
  mistakes) slot=$(python3 -c 'import sys; print(int.from_bytes(open(sys.argv[1], "rb").read()[384 * 6:][:8], "little"))' "$files/small/slots.idx")
    for what in signature transaction entry order certificate bankhash account; do run "mistake-$what" "$files/small" "--plant=$what:$slot:0"; done;;
  forged) make good --swaps=52500; make forged --swaps=52500 --forge=40000
    for what in good forged; do run "$what" "$files/$what" "--record=$files/$what.banks" --banks-only; done;;
  *) echo "no part $5" >&2; exit 2;;
esac
