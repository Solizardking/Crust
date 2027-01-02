#!/bin/sh
# The validator's local tests, from three drafts and main at exact commits, merged in a new folder. Linux and macOS.
# It needs git and Python 3.10 or newer. It installs two pinned packages into that folder, starts no node, uses no wallet, and votes for nothing.
#   sh validator_local.sh /tmp/crust-validator
set -eu
to=${1:?"a new folder"}
from=${CRUST:-https://github.com/Solizardking/Crust.git}
test ! -e "$to" || { echo "$to is already there"; exit 1; }
git init -q "$to"
cd "$to"
for commit in 1b43b79427ae4cd02219707df2546585517fdd97 44812cb23e9c 29f2e6bd62fa b77447ed6d57; do
  case $commit in
    1b43*) git fetch -q "$from" main; git checkout -q -B try $commit ;;
    *) ref=$(case $commit in 4481*) echo 1437 ;; 29f2*) echo 1439 ;; *) echo 1441 ;; esac)
       git fetch -q "$from" "refs/pull/$ref/head"
       git -c user.name=local -c user.email=local@localhost merge -q --no-edit "$(git rev-parse $commit)" ;;
  esac
done
tree=$(git rev-parse 'HEAD^{tree}')
python3 -m venv .venv
.venv/bin/pip install -q --disable-pip-version-check --only-binary=:all: -r research/cv_state_01/requirements.txt
{
  echo "machine   $(uname -s) $(uname -m)"
  echo "python    $(.venv/bin/python -c 'import platform; print(platform.python_version())')"
  echo "tree      $tree"
  # each file alone, three at a time
  export PYTHONPATH=.:sdk/python
  ls research/cv17/test_*.py | sed 's/\.py$//; s,/,.,g' | xargs -P 3 -I NAME sh -c '.venv/bin/python -m unittest NAME > NAME.log 2>&1; echo "$? $(grep "^Ran" NAME.log) NAME"' | sort -k 7 > results.txt
  awk '{ n += $3; bad += $1 != 0 } END { print "tests     " n " in " NR " files"; print "failed    " bad + 0 " files" }' results.txt
  grep -v "^0" results.txt || true
} | tee report.txt
grep -q "^failed    0 files" report.txt || { echo "RESULT    something failed. That is a result too"; exit 1; }
echo "RESULT    all tests passed on this machine"
