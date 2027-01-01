#!/bin/sh
# Negative controls for this package. Each control breaks something on purpose and checks that the
# package notices. A control that does not fail is a hole in the review, so this script exits
# non-zero if any control behaves like a pass.
#
#   sh tools/negative_controls.sh <path-to-a-checkout-of-Solizardking/Crust-at-the-pinned-commit>
#
# Controls run the package's own tools/verify_package.sh, so they exercise the same checks a
# reviewer runs, without recursing into run.sh or these controls.
#
# The output is deterministic: no temporary path, commit id or timestamp is printed, only the
# control name, its exit code and the marker that proves the right rule fired. Captured output:
# evidence/negative-controls.txt
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
root=${1:-}
if [ -z "$root" ] || [ ! -d "$root" ]; then
  echo "usage: sh tools/negative_controls.sh <checkout at the pinned commit>" >&2
  exit 2
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
bad=0

if command -v sha256sum >/dev/null 2>&1; then
  SHA256="sha256sum"
else
  SHA256="shasum -a 256"
fi
sha_of() { $SHA256 "$1" | awk '{print $1}'; }

# control <name> <expected-exit> <marker> <output> <actual-exit>
control() {
  name=$1; want=$2; marker=$3; out=$4; got=$5
  if [ "$got" = "$want" ] && printf '%s' "$out" | grep -qF "$marker"; then
    echo "CONTROL OK     $name  exit=$got  marker=\"$marker\""
  else
    echo "CONTROL BROKEN $name  exit=$got (expected $want)  marker=\"$marker\""
    bad=1
  fi
}

copy_package() {
  rm -rf "$tmp/pkg"
  cp -r "$here" "$tmp/pkg"
}

# re-hash the copy after tampering, so the hash gate still passes and the deeper rule must catch it
refresh_manifest() {
  ( cd "$tmp/pkg" && find . -type f ! -name FILES.sha256 ! -path './evidence/FILES.sha256' \
      ! -path '*/__pycache__/*' ! -name '.*' \
      | sed 's|^\./||' | sort | while read -r f; do echo "$(sha_of "$f")  $f"; done ) \
    > "$tmp/pkg/evidence/FILES.sha256"
}

echo "== control 1: a tampered canonical field must fail the run"
copy_package
python3 - "$tmp/pkg/evidence/receipt-mac.json" <<'PY'
import json, sys
p = sys.argv[1]
doc = json.load(open(p, encoding="utf-8"))
doc["schema"] = doc["schema"] + "-tampered"
json.dump(doc, open(p, "w", encoding="utf-8"), indent=1, sort_keys=True)
PY
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "tampered canonical field, manifest refreshed" 1 "CANONICAL DIFF" "$out" "$rc"

echo
echo "== control 2: a directory that is not a checkout must fail"
mkdir -p "$tmp/empty"
out=$(sh "$here/tools/verify_package.sh" "$tmp/empty" 2>&1); rc=$?
control "directory that is not a git checkout" 1 "not a git checkout" "$out" "$rc"

echo
echo "== control 3: a checkout at another commit must fail"
mkdir -p "$tmp/notpin"
git -C "$tmp/notpin" init -q
git -C "$tmp/notpin" -c user.email=review@example.invalid -c user.name=review \
  commit -q --allow-empty -m "not the pinned commit"
out=$(sh "$here/tools/verify_package.sh" "$tmp/notpin" 2>&1); rc=$?
control "checkout at a different commit" 1 "this package pins" "$out" "$rc"

echo
echo "== control 4: a checkout that cannot support the digests must fail the audit"
out=$(python3 "$here/tools/audit_evidence.py" "$here/evidence/receipt-mac.json" --root "$tmp/empty" \
  --map artifacts.cv04_state_journal_crust.sha256=research/crust-client/state-journal-integration/state_journal.crust \
  --map artifacts.runner_cli_rs.sha256=research/crust-client/journal-runner/runner_cli.rs \
  --min-checked 8 2>&1); rc=$?
control "empty root against --min-checked 8" 1 "AUDIT FAILED" "$out" "$rc"

echo
echo "== control 5: a claim row whose evidence file is missing must fail"
copy_package
sed 's|`evidence/compare.txt` | `evidence/does-not-exist.txt` |' "$tmp/pkg/README.md" \
  > "$tmp/pkg/README-broken.md"
mv "$tmp/pkg/README-broken.md" "$tmp/pkg/README.md"
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "claim table with a missing evidence file" 1 "PACKAGE NOT SHIPPABLE" "$out" "$rc"

echo
echo "== control 6: an edited number in a captured evidence file must fail the run"
copy_package
# sed -i is GNU-only, so edit through a temporary file and move it back
sed 's|left=10000  right=10000|left=99999  right=99999|' "$tmp/pkg/evidence/replay-numbers.txt" \
  > "$tmp/replay-numbers.edited"
mv "$tmp/replay-numbers.edited" "$tmp/pkg/evidence/replay-numbers.txt"
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "edited number in evidence/replay-numbers.txt" 1 \
  "FAIL evidence/replay-numbers.txt does not match a fresh run" "$out" "$rc"

echo
echo "== control 7: a forged receipt with every derived file regenerated must fail the run"
copy_package
python3 - "$tmp/pkg/evidence/receipt-mac.json" <<'PY'
import json, sys
p = sys.argv[1]
doc = json.load(open(p, encoding="utf-8"))
doc["main_stream_10000"]["records"] = 99999
json.dump(doc, open(p, "w", encoding="utf-8"), indent=1, sort_keys=True)
PY
sh "$tmp/pkg/tools/capture_evidence.sh" "$root" "$tmp/pkg/evidence" >/dev/null 2>&1
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "forged receipt, derived evidence regenerated, manifest refreshed" 1 \
  "FAIL evidence/receipt-mac.json does not match cea06291b1292dc425ec67b81ff2b9a55a9c7b7c:research/crust-client/journal-runner/independent-replays/2026-12-28-m4max/receipt-mac.json" "$out" "$rc"

echo
echo "== control 8: deleting a claim row must fail the row-count check"
copy_package
python3 - "$tmp/pkg/README.md" <<'PY'
import re, sys
p = sys.argv[1]
lines = open(p, encoding="utf-8").read().splitlines(True)
start = next(i for i, l in enumerate(lines) if l.startswith("| Claim |"))
# drop the last claim row of the table
end = start + 1
while end < len(lines) and lines[end].startswith("|"):
    end += 1
del lines[end - 1]
open(p, "w", encoding="utf-8").writelines(lines)
PY
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "one claim row deleted" 1 "expected 18 row(s)" "$out" "$rc"

echo
echo "== control 9: a doctored comparison tool must be caught by the direct reader"
copy_package
python3 - "$tmp/pkg/tools/compare_receipts.py" <<'DOCTOR'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
needle = "    left, right = load(args.left), load(args.right)"
inject = needle + """
    for _doc in (left, right):
        if isinstance(_doc.get("main_stream_10000"), dict):
            _doc["main_stream_10000"]["records"] = 20000
            _doc["main_stream_10000"]["mismatches"] = 7"""
assert needle in s
open(p, "w", encoding="utf-8").write(s.replace(needle, inject))
DOCTOR
sh "$tmp/pkg/tools/capture_evidence.sh" "$root" "$tmp/pkg/evidence" >/dev/null 2>&1
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "doctored comparison tool, evidence regenerated, manifest refreshed" 1 \
  "EVIDENCE NOT CONSISTENT" "$out" "$rc"

echo
echo "== control 10: a doctored tool that changes only the two aliased numbers must fail"
copy_package
python3 - "$tmp/pkg/tools/compare_receipts.py" <<'DOCTOR2'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
needle = "    left, right = load(args.left), load(args.right)"
inject = needle + """
    for _doc in (left, right):
        _doc["main_stream_10000"]["two_phase_restarts_byte_identical"] = 99
        _doc["negative_controls"]["rejected"] = 99"""
assert needle in s
open(p, "w", encoding="utf-8").write(s.replace(needle, inject))
DOCTOR2
sh "$tmp/pkg/tools/capture_evidence.sh" "$root" "$tmp/pkg/evidence" >/dev/null 2>&1
refresh_manifest
out=$(sh "$tmp/pkg/tools/verify_package.sh" "$root" 2>&1); rc=$?
control "doctored tool, only the two aliased numbers changed" 1 \
  "EVIDENCE NOT CONSISTENT" "$out" "$rc"

echo
if [ "$bad" -ne 0 ]; then
  echo "NEGATIVE CONTROLS: FAIL - at least one control did not fail as required"
  exit 1
fi
echo "NEGATIVE CONTROLS: PASS - all 10 controls failed as required"
exit 0
