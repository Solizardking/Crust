#!/bin/sh
# Every check this package makes, without the negative controls.
#   sh tools/verify_package.sh <path-to-a-checkout-of-Solizardking-Crust-at-the-pinned-commit>
#
# Steps, each one checked:
#   1. the checkout's HEAD is the commit evidence/PIN.txt names
#   2. every file in the package matches evidence/FILES.sha256, and no unexpected file is present
#   3. the three input files are byte-identical to the copies published at the pinned commit
#   4. the canonical-versus-platform comparison reports no canonical difference
#   5. both digest audits re-check at least 8 digests and none fails
#   6. every captured evidence file matches a fresh run of the command in its header
#   7. the claim table has the expected rows and verdicts and every evidence file exists
#
# Exit codes: 0 all of the above passed; 1 any of them failed; 2 the checkout argument is unusable.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
root=${1:-}
status=0

if [ -z "$root" ] || [ ! -d "$root" ]; then
  echo "usage: sh tools/verify_package.sh <checkout of Solizardking/Crust at the pinned commit>" >&2
  echo "       the argument is the path to the checkout, not this folder" >&2
  exit 2
fi

if command -v sha256sum >/dev/null 2>&1; then
  SHA256="sha256sum"
else
  SHA256="shasum -a 256"
fi
sha_of() { $SHA256 "$1" | awk '{print $1}'; }

pin=$(sed -n 's/^pin //p' "$here/evidence/PIN.txt")
if [ -z "$pin" ]; then
  echo "FAIL evidence/PIN.txt does not name a commit" >&2
  exit 1
fi

echo "== 1. checkout is at the pinned commit"
head=$(git -C "$root" rev-parse HEAD 2>/dev/null)
if [ -z "$head" ]; then
  echo "FAIL $root is not a git checkout, so the pin cannot be verified"
  exit 1
fi
if [ "$head" != "$pin" ]; then
  echo "FAIL checkout is at $head, this package pins $pin"
  exit 1
fi
echo "OK   $head"
tracked=$(git -C "$root" status --porcelain --untracked-files=no 2>/dev/null)
if [ -n "$tracked" ]; then
  echo "FAIL the checkout has modified tracked files, so its working tree is not the pinned commit:"
  printf '%s\n' "$tracked" | sed -n '1,5s/^/  /p'
  status=1
else
  echo "OK   no tracked file is modified"
fi
untracked=$(git -C "$root" status --porcelain 2>/dev/null | sed -n 's/^?? //p')
if [ -n "$untracked" ]; then
  echo "WARN untracked files in the checkout, which the checks do not read:"
  printf '%s\n' "$untracked" | sed -n '1,5s/^/  /p'
fi

echo
echo "== 2. files in this package are unchanged"
while read -r want path; do
  [ -n "${path:-}" ] || continue
  if [ ! -f "$here/$path" ]; then
    echo "FAIL missing from the package: $path"
    status=1
    continue
  fi
  got=$(sha_of "$here/$path")
  if [ "$got" = "$want" ]; then
    echo "OK   $path"
  else
    echo "FAIL $path changed since evidence/FILES.sha256 was written"
    status=1
  fi
done < "$here/evidence/FILES.sha256"
for f in $(cd "$here" && find . -type f ! -name FILES.sha256 ! -path './evidence/FILES.sha256' \
             ! -path '*/__pycache__/*' | sed 's|^\./||' | sort); do
  if ! grep -q "  $f\$" "$here/evidence/FILES.sha256"; then
    echo "FAIL unexpected file in the package (not in evidence/FILES.sha256): $f"
    status=1
  fi
done

echo
echo "== 3. the three input files are the copies published at the pinned commit"
fresh=$(mktemp -d)
sh "$here/tools/capture_evidence.sh" "$root" "$fresh" >/dev/null || status=1
sed -n 's/^/  /p' "$fresh/receipt-binding.txt"
grep -q '^FAIL' "$fresh/receipt-binding.txt" && status=1

echo
echo "== 4. canonical versus platform-specific fields"
python3 "$here/tools/compare_receipts.py" \
  --left "$here/evidence/receipt-mac.json" \
  --right "$here/evidence/receipt-linux.json" || status=1

echo
echo "== 5. digest audit, macOS receipt"
python3 "$here/tools/audit_evidence.py" "$here/evidence/receipt-mac.json" --root "$root" \
  --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust \
  --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs \
  --min-checked 8 || status=1

echo
echo "== 5. digest audit, Linux receipt"
python3 "$here/tools/audit_evidence.py" "$here/evidence/receipt-linux.json" --root "$root" \
  --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust \
  --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs \
  --min-checked 8 || status=1

echo
echo "== 6. stored evidence matches a fresh run of the command in its header"
for f in compare.txt replay-numbers.txt platform-values.txt audit-receipt-mac.txt \
         audit-receipt-linux.txt cmp-receipts.txt receipt-binding.txt receipt-values.txt \
         crosscheck.txt compiler-pin.txt no-network-grep.txt FILES.sha256; do
  if cmp -s "$fresh/$f" "$here/evidence/$f"; then
    echo "OK   evidence/$f"
  else
    echo "FAIL evidence/$f does not match a fresh run"
    status=1
  fi
done
rm -rf "$fresh"

echo
echo "== 6a. the commit that carries this folder is the one evidence/commit-check.txt describes"
topo=$(git -C "$here" rev-parse --show-toplevel 2>/dev/null)
if [ -z "$topo" ]; then
  echo "SKIP this folder is not inside a git checkout, so the commit cannot be inspected"
else
  git -C "$topo" show --name-only --format='' HEAD | sort > "$topo/.commit-check-actual" 2>/dev/null
  sed -n '/^\$ git show --name-only/,/^\$ git log/p' "$here/evidence/commit-check.txt" \
    | grep -v '^\$' | grep -v '^$' | sort > "$topo/.commit-check-expected" 2>/dev/null
  if cmp -s "$topo/.commit-check-actual" "$topo/.commit-check-expected"; then
    echo "OK   the commit's file list matches evidence/commit-check.txt"
  else
    echo "FAIL the commit's file list does not match evidence/commit-check.txt:"
    diff "$topo/.commit-check-expected" "$topo/.commit-check-actual" | sed -n '1,6s/^/  /p'
    status=1
  fi
  signs=$(git -C "$topo" log -1 --format=%B | grep -c '^Signed-off-by:')
  if [ "$signs" = "1" ]; then
    echo "OK   one Signed-off-by trailer in the commit message"
  else
    echo "FAIL expected 1 Signed-off-by trailer, found $signs"
    status=1
  fi
  rm -f "$topo/.commit-check-actual" "$topo/.commit-check-expected"
fi

echo
echo "== 6b. the comparison tool and the direct reader agree"
python3 "$here/tools/crosscheck_values.py" "$here/evidence/replay-numbers.txt" \
  "$here/evidence/receipt-values.txt" || status=1

echo
echo "== 7. claim table has the expected rows and verdicts, each backed by its evidence file"
( cd "$here" && python3 tools/verify_claims.py README.md --root . \
    --expect-rows 18 --expect-verdict 'terbukti=15,tidak terbukti=1,tidak dijalankan=2' ) || status=1

echo
if [ "$status" -ne 0 ]; then
  echo "PACKAGE: FAIL"
  exit 1
fi
echo "PACKAGE: PASS"
exit 0
