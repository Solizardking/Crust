#!/bin/sh
# Reproduce every verdict in README.md from this folder.
#   sh run.sh <path-to-a-checkout-of-Solizardking/Crust-at-the-pinned-commit>
#
# It runs tools/verify_package.sh (pin, package hashes, receipt binding, comparison, digest
# audits, evidence regeneration, claim table), then the negative controls, and exits non-zero if
# any of it fails. Exit codes: 0 everything passed; 1 something failed; 2 the argument is not a
# directory.
set -u
here=$(cd "$(dirname "$0")" && pwd)
root=${1:-}

if [ -z "$root" ] || [ ! -d "$root" ]; then
  echo "usage: sh run.sh <checkout of Solizardking/Crust at the pinned commit>" >&2
  echo "       the argument is the path to the checkout, not this folder" >&2
  exit 2
fi

# there is no switch that skips the controls: a run without them would report PASS on a package
# whose controls never ran, which is exactly what this review exists to prevent
if [ "${SKIP_CONTROLS:-}" != "" ]; then
  echo "FAIL SKIP_CONTROLS is not a supported option; the controls always run" >&2
  exit 1
fi

status=0
sh "$here/tools/verify_package.sh" "$root" || status=1

echo
echo "== 8. negative controls"
fresh=$(mktemp -d)
printf '%s\n' '$ sh tools/negative_controls.sh <checkout>' > "$fresh/negative-controls.txt"
sh "$here/tools/negative_controls.sh" "$root" >> "$fresh/negative-controls.txt" 2>&1
nc=$?
echo "exit=$nc" >> "$fresh/negative-controls.txt"
[ "$nc" -eq 0 ] || status=1
if cmp -s "$fresh/negative-controls.txt" "$here/evidence/negative-controls.txt"; then
  echo "OK   evidence/negative-controls.txt"
  sed -n 's/^CONTROL OK/  CONTROL OK/p; s/^NEGATIVE CONTROLS/  NEGATIVE CONTROLS/p' \
    "$here/evidence/negative-controls.txt"
else
  echo "FAIL evidence/negative-controls.txt does not match a fresh run"
  status=1
fi
rm -rf "$fresh"

echo
if [ "$status" -ne 0 ]; then
  echo "RESULT: FAIL - a step above did not pass; see the first FAIL line"
  exit 1
fi
echo "RESULT: PASS - pinned checkout, unchanged package, inputs bound to the published copies,"
echo "               stored evidence reproduced, no canonical difference, 8 digests re-checked"
echo "               per receipt, claim table as expected, all 10 controls failing as required"
exit 0
