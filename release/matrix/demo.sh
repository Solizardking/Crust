#!/bin/sh
# Four demos in a row, each from the exact commit in the matrix. Reads only: no wallet, no key, no node, nothing is sent.
#
#     sh release/matrix/demo.sh FOLDER     FOLDER must not exist yet. Needs git, Python 3.12 or newer, and the internet for the first minute
set -eu
case $# in 1) ;; *) sed -n '2,4p' "$0"; exit 2 ;; esac
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
python3 -c "import sys; sys.exit(sys.version_info < (3, 12))" || { echo "python3 here is $(python3 --version). It needs 3.12 or newer"; exit 2; }
[ ! -e "$1" ] || { echo "$1 exists already"; exit 2; }
mkdir -p "$1"; folder=$(CDPATH='' cd -- "$1" && pwd)
top=$(git -C "$here" rev-parse --show-toplevel)

say() { printf '\n\033[1m%s\033[0m\n%s\n\n' "$1" "$2"; }
at() {  # the files of one commit, without touching your checkout
    git -C "$top" cat-file -e "$1^{commit}" 2>/dev/null || git -C "$top" fetch -q --depth=1 origin "$1"
    mkdir "$folder/$2"; git -C "$top" archive "$1" | tar -x -C "$folder/$2"
}

echo "$(uname -sm), $(python3 --version)"
at 1b43b79427ae4cd02219707df2546585517fdd97 validator
at 4741d3137b4296a3fb93fbaf13d9825bc0d12ae7 client
at cbe9d39f15d028f10f9ea6ff34a41c504d9d541b crust402
at 126d70f752723856ed6a98b098a2599c670fdff4 catalog
python3 -m venv "$folder/python"
"$folder/python/bin/pip" --disable-pip-version-check install -q --only-binary=:all: -r "$folder/validator/research/cv_state_01/requirements.txt"
python() { "$folder/python/bin/python" -B -W ignore "$@"; }

say "1. Validator, on main" "168 transactions of a private Agave 4.5.2 chain, run again by Crust. Local. It does not vote."
cd "$folder/validator"
PYTHONPATH=.:sdk/python python -m unittest research.cv17.test_block_replay > "$folder/validator.txt" 2>&1 || { cat "$folder/validator.txt"; exit 1; }
tail -n 3 "$folder/validator.txt"
say "2. Lean client, draft 1447" "What a public server said, and what we worked out again from it. Nothing is called final."
cd "$folder/client/research/crust-client/look"
python look.py screen recording.json
python lookup.py check lookup.json > "$folder/lookup.json"
cmp "$folder/lookup.json" lookup-receipt.json
echo "One asset and its transaction: the same as in the receipt"
say "3. Crust402, draft 1443" "A made-up payment. No payment was made."
cd "$folder/crust402/research/crust402/settlement"
python view.py
say "4. Program catalog, draft 1453" "228,000 calls of 19 compiled programs in a local test machine. No security review."
cd "$folder/catalog"
python examples/catalog/lives.py check
python examples/catalog/catalog.py check 2> "$folder/catalog.txt"
say "Then: the matrix" "What each product rests on, and what is missing."
python3 "$here/matrix.py" check
echo
echo "All four ran."
