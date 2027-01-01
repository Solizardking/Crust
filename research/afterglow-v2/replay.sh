#!/bin/sh
# Builds and runs every check of this folder. Linux or Mac. It has no key, starts no node, signs and sends nothing.
# It downloads Rust crates and one Agave source file, and writes only to the new folder that you name.
# Needs Python 3.11+, Lean 4.36.0 and rustup, 4 GB of memory and 1 GB of free disk.
# Usage: sh research/afterglow-v2/replay.sh NEW_FOLDER
set -eu
for tool in python3 lean lake cargo curl; do command -v $tool >/dev/null || { echo "$tool is not on your PATH"; exit 2; }; done
case "$(lean --version)" in *"version 4.36.0"*) ;; *) echo "this needs Lean 4.36.0"; exit 2;; esac
here=$(cd "$(dirname "$0")/.." && pwd); mkdir "$1"; out=$(cd "$1" && pwd)
hash() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }
# Runs one step, keeps its output, and notes the time and the largest memory of a process in it.
cat > "$out/step.py" <<'P'
import resource, subprocess, sys, time
name, log, *cmd = sys.argv[1:]
start = time.monotonic()
with open(log, "w") as f:
    code = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (2**20 if sys.platform == "darwin" else 2**10)
print(f"{'ok  ' if code == 0 else 'FAIL'} {name}: {time.monotonic() - start:.1f} s, {peak:.0f} MiB")
sys.exit(code)
P
step() { name=$1; shift; python3 "$out/step.py" "$name" "$out/$(echo "$name" | tr ' ' '-').log" "$@" >> "$out/report.txt" || { tail -1 "$out/report.txt"; echo "RESULT different: see $out" | tee -a "$out/report.txt"; exit 1; }; tail -1 "$out/report.txt"; }
{ echo "machine $(uname -sm)"; python3 --version; lean --version; cargo +1.100.1 --version; } | tee "$out/report.txt"
(cd "$here/afterglow" && hash -c SHA256SUMS >"$out/v1-files.log" 2>&1) || grep -v ": OK" "$out/v1-files.log" | head -5
(cd "$here/afterglow-v2" && hash -c SHA256SUMS >"$out/v2-files.log") || { echo "a file of afterglow-v2 is different"; exit 1; }
curl -sSf -o "$out/merkle_tree.rs" https://raw.githubusercontent.com/anza-xyz/agave/cc3309b573fc46ea7e5beece3bcfb2b455cf3599/ledger/src/shred/merkle_tree.rs
[ "$(hash "$out/merkle_tree.rs" | cut -d' ' -f1)" = 596e3c3eb24631ca937081d4a471e3f1fd9d0f3c522e78e533ff857b29125d53 ] || { echo "Agave's file is another one"; exit 1; }
mkdir "$out/research" "$out/research/afterglow" "$out/research/afterglow-v2"
cp -R "$here/afterglow/lean" "$out/research/afterglow/lean"; cp -R "$here/afterglow-v2/lean" "$out/research/afterglow-v2/lean"
old=$out/research/afterglow/lean; new=$out/research/afterglow-v2/lean
step "Agave certificate crates" cargo +1.100.1 build --release --locked --manifest-path "$here/afterglow/agave/Cargo.toml" --target-dir "$out/agave"
step "Agave tree file" env MERKLE_TREE_RS="$out/merkle_tree.rs" cargo +1.100.1 build --release --locked --manifest-path "$here/afterglow-v2/agave/Cargo.toml" --target-dir "$out/tree"
step "Lean proof of certificates" sh -c "cd '$old' && lake build"
step "Lean proof of ancestry" sh -c "cd '$new' && lake build && lake env lean CheckAxioms.lean"
# One thread: with more, leanchecker 4.36.0 itself crashed in 6 of 24 runs here. It never refused a proof.
step "kernel replay" sh -c "cd '$new' && LEAN_NUM_THREADS=1 lake env leanchecker CrustAncestry"
a=$out/agave/release/crust-afterglow-reference; b=$old/.lake/build/bin/crust-afterglow-check; c=$out/tree/release/crust-ancestry-reference; d=$new/.lake/build/bin/crust-ancestry-check
step "one receipt" python3 -B "$here/afterglow-v2/receipt2.py" verify "$here/afterglow-v2/evidence/receipt.json" --evidence "$here/afterglow-v2/evidence/local-chain" --genesis-hash EZubH3TeG4QEFtMRJyjSdzsHZjehSi5X6wxaJQpWJtRt --agave "$a" --lean "$b" --agave-tree "$c" --lean-chain "$d"
step "qualification" python3 -B "$here/afterglow-v2/qualify2.py" --agave "$a" --lean "$b" --agave-tree "$c" --lean-dir "$new"
step "attacks" env CRUST_AFTERGLOW_TOOLS="$a $b $c $d" python3 -B -m unittest discover -s "$here/afterglow-v2/tests"
echo "RESULT same as qualification.json" | tee -a "$out/report.txt"
