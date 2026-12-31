#!/bin/sh
# Replays the three consensus proofs at their exact commits. It reads, builds and compares. It has no key, signs nothing and changes no checkout of yours.
# Needs Git, Python 3.10+, and Lean 4.36.0 from https://lean-lang.org. Rust is not needed for this part.
# Usage: sh v0-replay.sh NEW_EMPTY_FOLDER
set -eu
for tool in git python3 lean lake; do command -v $tool >/dev/null || { echo "$tool is not on your PATH"; exit 2; }; done
case "$(lean --version)" in *"version 4.36.0"*) ;; *) echo "this needs Lean 4.36.0"; exit 2;; esac
out=${1:?name a new folder}; mkdir "$out"; cd "$out"; exec 3>report.txt
say() { echo "$*"; echo "$*" >&3; }
hash() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
say "machine $(uname -sm)  python $(python3 --version)  $(lean --version)"
git clone -q --filter=blob:none --no-checkout https://github.com/Solizardking/Crust.git repo
bad=0
while read -r pr commit folder module; do
  git -C repo fetch -q origin "$commit"; git -C repo worktree add -q --detach "../$pr" "$commit"
  cd "$pr/research/$folder"
  while read -r want name; do
    if [ ! -f "$name" ]; then say "$pr MISSING $name"; case "$name" in m0/lean-audit.log|m0/python-tests.log) ;; *) bad=1;; esac; continue; fi
    [ "$(hash "$name" | cut -d' ' -f1)" = "$want" ] || { say "$pr DIFFERENT $name"; bad=1; }
  done < SHA256SUMS
  cd lean
  if lake build > "../../../../$pr-build.log" 2>&1; then say "$pr Lean build ok"; else say "$pr Lean build FAILED, see $pr-build.log"; bad=1; fi
  # One thread: with more, leanchecker 4.36.0 itself crashed in 6 of 24 runs here. It never refused a proof.
  if LEAN_NUM_THREADS=1 lake env leanchecker "$module" > "../../../../$pr-kernel.log" 2>&1; then say "$pr leanchecker ok"; else say "$pr leanchecker FAILED or missing, see $pr-kernel.log"; bad=1; fi
  if lake env lean CheckAxioms.lean > "../../../../$pr-axioms.log" 2>&1; then say "$pr axioms ok"; else say "$pr axioms FAILED, see $pr-axioms.log"; bad=1; fi
  cd ../../../..
done <<LIST
1407 7c213fc987ff349f1cbbb74aee7fc06b07789ee8 afterglow CrustAfterglow
1409 ad5867f19d71bb9fd786caee69dbeeca2aa034cf votor-lab VotorLab
1411 f9579678e45fa67dd5b42ac1abfba1d5d37e64e7 tower-fast TowerFast
LIST
say "The two files that #1407 lists and never committed are expected to be missing. Anything else is a real difference."
if [ $bad = 0 ]; then say "RESULT same as the Linux replay"; else say "RESULT different: stop and send report.txt"; fi
exit $bad
