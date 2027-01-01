#!/bin/sh
# Regenerate every captured output in evidence/ from the two receipts and a checkout.
#   sh tools/capture_evidence.sh <checkout-at-the-pinned-commit> <output-directory>
#
# The output is deterministic: the checkout path is written as the literal <checkout>, no
# temporary path, timestamp or random value appears anywhere, and every number comes from the
# receipts or from files in the checkout. run.sh regenerates these files into a temporary
# directory and diffs them against the stored ones, so a stored number that no longer follows
# from the receipts is a failure rather than a stale claim.
#
# Files whose name starts with a dot (a .DS_Store dropped by an editor, for example) are not
# hashed here; tools/verify_package.sh lists any such file by name as unexpected, so one in the
# folder fails the run instead of passing unnoticed.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
root=${1:-}
out=${2:-}
if [ -z "$root" ] || [ ! -d "$root" ] || [ -z "$out" ] || [ ! -d "$out" ]; then
  echo "usage: sh tools/capture_evidence.sh <checkout> <output-directory>" >&2
  exit 2
fi

# sha256sum is not on macOS; shasum -a 256 is on both Linux and macOS
if command -v sha256sum >/dev/null 2>&1; then
  SHA256="sha256sum"
else
  SHA256="shasum -a 256"
fi
sha_of() { $SHA256 "$1" | awk '{print $1}'; }

COMPARE="python3 tools/compare_receipts.py --left evidence/receipt-mac.json --right evidence/receipt-linux.json"
SHOW_NUMBERS="$COMPARE --show schema,main_stream_10000,multi_stream_suite,negative_controls,seq_restore_boundary_probe --show-only"
SHOW_PLATFORM="$COMPARE --show toolchain.host_target,toolchain.python,toolchain.rustc,artifacts.native_runner_O0,artifacts.native_runner_O3 --show-only"
AUDIT="python3 tools/audit_evidence.py"
MAPS="--map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs --min-checked 8"
REPLAY=research/crust-client/journal-runner/independent-replays/2026-12-28-m4max

cd "$here" || exit 2

{ echo "\$ $COMPARE"; $COMPARE; echo "exit=$?"; } > "$out/compare.txt"

{ echo "\$ $SHOW_NUMBERS"; $SHOW_NUMBERS; echo "exit=$?"; } > "$out/replay-numbers.txt"

{ echo "\$ $SHOW_PLATFORM"; $SHOW_PLATFORM; echo "exit=$?"; } > "$out/platform-values.txt"

for side in mac linux; do
  { echo "\$ $AUDIT evidence/receipt-$side.json --root <checkout> $MAPS"
    $AUDIT "evidence/receipt-$side.json" --root "$root" $MAPS
    echo "exit=$?"; } > "$out/audit-receipt-$side.txt"
done

{ echo "\$ cmp evidence/receipt-mac.json evidence/receipt-linux.json"
  cmp evidence/receipt-mac.json evidence/receipt-linux.json
  echo "exit=$? (1 means the two files differ, which is what the claim says)"
} > "$out/cmp-receipts.txt"

# the three input files must be the bytes published at the pinned commit; the comparison is
# against the commit's own blobs, so a dirty working tree in the checkout cannot change the answer
PIN=$(sed -n 's/^pin //p' "$here/evidence/PIN.txt")
{
  echo "\$ sh tools/capture_evidence.sh <checkout> <dir>   # section: receipt binding"
  echo "  (compares evidence/<file> with git -C <checkout> cat-file -p $PIN:<path>)"
  for pair in "receipt-mac.json:receipt-mac.json" "receipt-linux.json:receipt-linux.json" \
              "replay-README.md:README.md"; do
    ours=${pair%%:*}
    theirs=${pair##*:}
    a=$(sha_of "$here/evidence/$ours")
    if git -C "$root" cat-file -e "$PIN:$REPLAY/$theirs" 2>/dev/null; then
      b=$(git -C "$root" cat-file -p "$PIN:$REPLAY/$theirs" | $SHA256 | awk '{print $1}')
    else
      b="<missing>"
    fi
    if [ "$a" = "$b" ]; then
      echo "OK   evidence/$ours  $a  =  $PIN:$REPLAY/$theirs"
    else
      echo "FAIL evidence/$ours does not match $PIN:$REPLAY/$theirs (ours $a, commit $b)"
    fi
  done
} > "$out/receipt-binding.txt"

# the headline numbers, read straight from the receipts by a reader that does not use the
# comparison tool, so the tool has to agree with an independent reader
{
  echo "\$ python3 tools/read_receipt_values.py evidence/receipt-mac.json evidence/receipt-linux.json"
  python3 tools/read_receipt_values.py evidence/receipt-mac.json evidence/receipt-linux.json
  echo "exit=$?"
} > "$out/receipt-values.txt"

# the two readers of the same numbers must agree with each other
{
  echo "\$ python3 tools/crosscheck_values.py evidence/replay-numbers.txt evidence/receipt-values.txt"
  python3 tools/crosscheck_values.py "$out/replay-numbers.txt" "$out/receipt-values.txt"
  echo "exit=$?"
} > "$out/crosscheck.txt"

# the compiler digest, compared with the same field recorded at the earlier documentary pin
{
  echo "\$ python3 tools/compiler_pin.py <checkout>"
  python3 tools/compiler_pin.py "$root"
  echo "exit=$?"
} > "$out/compiler-pin.txt"

# no network client anywhere in the package
{
  echo "\$ grep -nE -e curl -e wget -e socket -e urllib -e subprocess tools/*.py run.sh tools/verify_package.sh tools/negative_controls.sh"
  echo "  (tools/capture_evidence.sh is left out because it stores this grep's own pattern)"
  grep -nE -e curl -e wget -e socket -e urllib -e subprocess tools/*.py run.sh tools/verify_package.sh tools/negative_controls.sh
  echo "exit=$? (1 means no match, which is the claim)"
} > "$out/no-network-grep.txt"

# hashes of every file in the package except the manifest itself
( cd "$here" && find . -type f ! -name FILES.sha256 ! -path './evidence/FILES.sha256' \
    ! -path '*/__pycache__/*' ! -name '.*' \
    | sed 's|^\./||' | sort | while read -r f; do echo "$(sha_of "$f")  $f"; done ) \
  > "$out/FILES.sha256"

echo "captured: compare.txt replay-numbers.txt platform-values.txt audit-receipt-mac.txt audit-receipt-linux.txt cmp-receipts.txt receipt-binding.txt receipt-values.txt crosscheck.txt compiler-pin.txt no-network-grep.txt FILES.sha256"
