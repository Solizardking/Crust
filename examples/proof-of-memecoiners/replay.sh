#!/bin/sh
# Prove the three programs and their changed versions again, and compare with the recorded receipts.
# Works on macOS and Linux. Uses no network, wallet or key. Takes a few minutes.
#
#   git clone https://github.com/Solizardking/Crust crust-m0
#   git -C crust-m0 checkout 69e50b904809702a056ae5f2b307ee19c3cb7bc8
#   python3 -m venv venv && . venv/bin/activate && python -m pip install z3-solver==4.15.4.0
#   sh replay.sh crust-m0 out
set -eu
[ $# -eq 2 ] || { sed -n '2,9p' "$0"; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$1" && pwd)
mkdir "$2" || { echo "Choose a new output folder."; exit 2; }
out=$(cd "$2" && pwd)
pin=69e50b904809702a056ae5f2b307ee19c3cb7bc8
[ "$(git -C "$repo" rev-parse HEAD)" = "$pin" ] || { echo "Check out $pin first."; exit 2; }
[ -z "$(git -C "$repo" status --porcelain)" ] || { echo "The checkout has local changes."; exit 2; }
[ "$(python3 -c 'import z3; print(z3.get_version_string())')" = 4.15.4 ] || { echo "Install z3-solver==4.15.4.0."; exit 2; }

prove() { # name, source, expected exit
  code=0
  (cd "$repo" && python3 crust program "$2" --out-dir "$out/$1") > "$out/$1.log" 2>&1 || code=$?
  echo "$code" > "$out/$1.exit"
}
for p in agent_budget token_escrow launch_curve; do prove "$p" "examples/programs/$p.crust" & done
for f in "$here"/evidence/broken/*.crust "$here"/evidence/gaps/*.crust; do prove "$(basename "$f" .crust)" "$f" & done
wait

failed=0
check() { # name, expected exit, program, recorded receipt
  if [ "$(cat "$out/$1.exit")" = "$2" ] && python3 - "$out/$1/$3.proof.json" "$4" "$out/$1/$3.so" <<'P'
import hashlib, json, pathlib, sys
mine, recorded = (json.load(open(p)) for p in sys.argv[1:3])
elf = pathlib.Path(sys.argv[3])
if mine["status"] == "proved" and hashlib.sha256(elf.read_bytes()).hexdigest() != mine["elf_sha256"]:
    sys.exit("the ELF is not the one in its receipt")
bad = [k for k in sorted(set(mine) | set(recorded)) if k != "seconds" and mine.get(k) != recorded.get(k)]
sys.exit("differs: " + ", ".join(bad) if bad else 0)
P
  then echo "same    $1"; else echo "DIFFERS $1 (see $out/$1.log)"; failed=1; fi
}
for p in agent_budget token_escrow launch_curve; do check "$p" 0 "$p" "$here/evidence/m0/$p.proof.json"; done
for f in "$here"/evidence/broken/*.proof.json; do n=$(basename "$f" .proof.json); check "$n" 1 "${n%%-*}" "$f"; done
for f in "$here"/evidence/gaps/*.proof.json; do n=$(basename "$f" .proof.json); check "$n" 0 "${n%%-*}" "$f"; done

if command -v lean > /dev/null && lean --version | grep -q 'version 4\.36\.0'; then
  cd "$here/evidence/lean"
  if lean AgentBudgetAudit.lean | cmp - audit.txt; then echo "same    Lean model and axioms"; else echo "DIFFERS Lean model"; failed=1; fi
  if lean FalseClaim.lean > "$out/false_claim.txt"; then echo "DIFFERS Lean accepted the false claim"; failed=1; else
    cmp "$out/false_claim.txt" false_claim.txt && echo "same    Lean refuses the false claim" || failed=1; fi
else
  echo "NOT RUN Lean 4.36.0 is not installed"
fi
exit $failed
