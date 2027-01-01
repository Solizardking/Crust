#!/bin/sh
# Downloads each commit fresh, makes a new Python, runs the evidence again and compares it byte for byte. Linux or Mac.
# It has no key, starts no node, signs and sends nothing. It writes only to the new folder that you name. Needs git and uv, 1 GB of disk.
# Usage: sh release/triage/replay.sh NEW_FOLDER [THE_PERCOLATOR_PROGRAM_OF_M27.so]
set -eu
from=https://github.com/Solizardking/Crust.git
for tool in git uv; do command -v $tool >/dev/null || { echo "$tool is not on your PATH"; exit 2; }; done
mkdir "$1"; out=$(cd "$1" && pwd); program=${2:+$(cd "$(dirname "$2")" && pwd)/$(basename "$2")}
hash() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi | cut -d' ' -f1; }
get() {  # folder, commit
    git init -q "$out/$1"; cd "$out/$1"; git remote add origin "$from"
    git config core.sparseCheckout true; printf '/*\n!/marketing/\n!/site/\n!/benchmarks/graphics/\n' > .git/info/sparse-checkout
    git fetch -q --depth 1 --filter=blob:none origin "$2"; git checkout -q FETCH_HEAD; [ "$(git rev-parse HEAD)" = "$2" ]
}
get validator c58f91b39077af7d06d0282e5ae314e24fd1b725      # #1430, on top of #1427 and #1394
get oracle 27dfe09a1de6bf32ce12b87ad679c67b44723a75         # #1385, on top of #1355 and #1351
uv venv -q -p 3.12 "$out/python"; python=$out/python/bin/python
uv pip install -q -p "$python" blake3==1.0.8 cryptography==50.0.0 solders==0.29.0 z3-solver==5.5.0.0 zstandard==0.26.0
echo "machine $(uname -sm), $("$python" -V)" | tee "$out/report.txt"
export PYTHONDONTWRITEBYTECODE=1; failed=0
say() { echo "$*" | tee -a "$out/report.txt"; }
same() {  # title, folder, receipt, command: what it prints must be the receipt
    title=$1; cd "$out/$2"; want=$3; shift 3
    if PYTHONPATH=.:sdk/python "$python" -B "$@" > "$out/new.json" 2> "$out/$title.log" && cmp -s "$out/new.json" "$want"; then say "same   $title  $(hash "$want")"; else say "OTHER  $title, see $title.log"; failed=1; fi
}
runs() {  # title, folder, command: it must end well
    title=$1; cd "$out/$2"; shift 2
    if PYTHONPATH=.:sdk/python "$python" -B "$@" > "$out/$title.log" 2>&1; then say "passed $title: $(tail -n 1 "$out/$title.log")"; else say "FAILED $title, see $title.log"; failed=1; fi
}
v=research/cv17; o=research/percolator-oracle/m30
same "168 transactions in 68 blocks" validator $v/block-replay-receipt.json -m research.cv17.block_replay
same "68 bank hashes" validator $v/whole-bank-receipt.json -m research.cv17.whole_bank
same "68 clean restarts" validator $v/clean-restart-receipt.json -m research.cv17.clean_restart
runs "clock over 27 epochs, Crust's side" validator -m unittest research.cv17.test_clock_epochs
same "price gate" oracle $o/gate/receipt.json $o/gate/gate_replay.py
if [ -n "$program" ]; then
    [ "$(hash "$program")" = 0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63 ] || { echo "another Percolator program"; exit 2; }
    export M27_ELF="$program"
    runs "45 passports" oracle $o/passport/passports.py check "$program" $o/passport/passports.json
    runs "price gate and market tests" oracle -m unittest discover -s $o -p "test_*.py"
else
    say "NOT RUN 45 passports, and 4 tests below: they need M27's Percolator program"
    runs "price gate tests" oracle -m unittest discover -s $o -p "test_*.py"
fi
[ $failed = 0 ] && say "RESULT the same" || { say "RESULT different"; exit 1; }
