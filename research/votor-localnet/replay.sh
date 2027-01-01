#!/bin/sh
# Builds the five checkers and judges the three recorded runs again. Linux or Mac.
# It starts no node, has no key, signs and sends nothing. It downloads Rust crates and one Agave source file,
# and writes only to the new folder that you name. Needs Python 3.11+, Lean 4.36.0 and rustup, and 1 GB of free disk.
# Usage: sh research/votor-localnet/replay.sh NEW_FOLDER
set -eu
for tool in python3 lean lake cargo curl; do command -v $tool >/dev/null || { echo "$tool is not on your PATH"; exit 2; }; done
case "$(lean --version)" in *"version 4.36.0"*) ;; *) echo "this needs Lean 4.36.0"; exit 2;; esac
here=$(cd "$(dirname "$0")/.." && pwd); mkdir "$1"; out=$(cd "$1" && pwd)
hash() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
(cd "$here/votor-localnet" && hash -c SHA256SUMS > "$out/files.log") || { echo "a file is different: see $out/files.log"; exit 1; }
curl -sSf -o "$out/merkle_tree.rs" https://raw.githubusercontent.com/anza-xyz/agave/cc3309b573fc46ea7e5beece3bcfb2b455cf3599/ledger/src/shred/merkle_tree.rs
[ "$(hash "$out/merkle_tree.rs" | cut -d' ' -f1)" = 596e3c3eb24631ca937081d4a471e3f1fd9d0f3c522e78e533ff857b29125d53 ] || { echo "Agave's file is another one"; exit 1; }
for part in afterglow afterglow-v2 votor-lab; do mkdir -p "$out/research/$part"; cp -R "$here/$part/lean" "$out/research/$part/lean"; (cd "$out/research/$part/lean" && lake build) > "$out/$part.log" 2>&1 || { tail "$out/$part.log"; exit 1; }; echo "ok   Lean: $part"; done
cargo +1.100.1 build --release --locked --manifest-path "$here/afterglow/agave/Cargo.toml" --target-dir "$out/agave" > "$out/agave.log" 2>&1 || { tail "$out/agave.log"; exit 1; }
MERKLE_TREE_RS="$out/merkle_tree.rs" cargo +1.100.1 build --release --locked --manifest-path "$here/afterglow-v2/agave/Cargo.toml" --target-dir "$out/tree" > "$out/tree.log" 2>&1 || { tail "$out/tree.log"; exit 1; }
echo "ok   Agave crates"
l=lean/.lake/build/bin
CRUST_VOTOR_TOOLS="$out/research/votor-lab/$l/votor-lab-check $out/agave/release/crust-afterglow-reference $out/research/afterglow/$l/crust-afterglow-check $out/tree/release/crust-ancestry-reference $out/research/afterglow-v2/$l/crust-ancestry-check" \
  python3 -B -m unittest discover -s "$here/votor-localnet" -p "test_*.py"
echo "RESULT same as the recorded results"
