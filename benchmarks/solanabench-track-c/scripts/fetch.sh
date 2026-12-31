#!/usr/bin/env bash
# Fetch and hash-verify pinned third-party artifacts into .deps/ (never redistributed in this kit).
# Optional env vars for offline / cached verification:
#   LOCAL_MYCELIUM_DIR  path to a checkout of useMycelium/mycelium-benchmarks@d02fb48 with release/
#   LOCAL_CRUST_REPO    path to a git clone of Solizardking/Crust containing commit $CRUST_REV
#   LOCAL_LEANSVM_REPO  path to a git clone of aeyakovenko/lean-svm containing commit $LEAN_REV
#   LOCAL_NODE_MODULES  path to an already-installed node_modules matching Mycelium's package-lock.json
#   SKIP_LEAN=1         skip fetching/building lean-svm (4-language mode)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEPS="$ROOT/.deps"
mkdir -p "$DEPS/mycelium" "$DEPS/node"

MYC_REV="d02fb48c52324bcb1117da4df01ad3aaf433ea6c"
CRUST_REV="${CRUST_REV:-566109af104b81d76e9ea4697ddf41fdb96b1768}"
LEAN_REV="f2dc7945dbd2af8a30c18a4a1fa6e33911d49995"

sha256_file() { python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$1"; }
verify_sha() {
  local got; got="$(sha256_file "$1")"
  if [ "$got" != "$2" ]; then echo "SHA-256 mismatch for $1: got $got expected $2" >&2; exit 1; fi
}

echo "[1/4] Mycelium SolanaBench v0.1.0 release assets + build metadata ($MYC_REV)"
if [ -n "${LOCAL_MYCELIUM_DIR:-}" ]; then
  cp "$LOCAL_MYCELIUM_DIR/release/anza-10000-sbpf.zip" "$DEPS/mycelium/"
  cp "$LOCAL_MYCELIUM_DIR/release/anza-10000.csv.gz" "$DEPS/mycelium/"
  cp "$LOCAL_MYCELIUM_DIR/results/v0.1.0/anza-10000/build.json" "$DEPS/mycelium/build.json"
  cp "$LOCAL_MYCELIUM_DIR/benchmarks/solana/package.json" "$DEPS/node/package.json"
  cp "$LOCAL_MYCELIUM_DIR/benchmarks/solana/package-lock.json" "$DEPS/node/package-lock.json"
else
  REL="https://github.com/useMycelium/mycelium-benchmarks/releases/download/v0.1.0"
  fetch_source() {
    [ ! -f "$2" ] || return 0
    curl --retry 2 -fsSL -H 'Accept: application/vnd.github.raw+json' \
      "https://api.github.com/repos/useMycelium/mycelium-benchmarks/contents/$1?ref=$MYC_REV" -o "$2.tmp"
    mv "$2.tmp" "$2"
  }
  [ -f "$DEPS/mycelium/anza-10000-sbpf.zip" ] || curl -fsSL "$REL/anza-10000-sbpf.zip" -o "$DEPS/mycelium/anza-10000-sbpf.zip"
  [ -f "$DEPS/mycelium/anza-10000.csv.gz" ]   || curl -fsSL "$REL/anza-10000.csv.gz"   -o "$DEPS/mycelium/anza-10000.csv.gz"
  fetch_source "results/v0.1.0/anza-10000/build.json" "$DEPS/mycelium/build.json"
  fetch_source "benchmarks/solana/package.json" "$DEPS/node/package.json"
  fetch_source "benchmarks/solana/package-lock.json" "$DEPS/node/package-lock.json"
fi
verify_sha "$DEPS/mycelium/anza-10000-sbpf.zip" "b1399ae50ed9f5cf15ca4c4122dd085bb95ca50640f6168cbd3e35b003445e31"
verify_sha "$DEPS/mycelium/anza-10000.csv.gz"   "8fbb8be8606c4f1d312781e2cd25d187d08edf9e1847e713821aedac543ef369"
verify_sha "$DEPS/mycelium/build.json"          "d51007b7f3ab376148552342f846ce86652b6e7b2e9c79c57b5a7b841c4bd9b5"
verify_sha "$DEPS/node/package.json" "f9a2bf3c5c51df921476abedbaf714ca77400fe57d7999a1b41abb671f8a1f2f"
verify_sha "$DEPS/node/package-lock.json"       "29559041290937830c971c974e7d11539461b0adaf6987aefb7cb11da217d20c"

# Extract and verify all 144 published baseline ELFs
python3 -I - "$DEPS/mycelium" <<'EOF'
import hashlib, json, pathlib, sys, zipfile
d = pathlib.Path(sys.argv[1])
b = json.loads((d / 'build.json').read_bytes())
out = d / 'elfs'; out.mkdir(exist_ok=True)
with zipfile.ZipFile(d / 'anza-10000-sbpf.zip') as z:
    for op in b['ops']:
        od = out / op['name']; od.mkdir(exist_ok=True)
        for arm, meta in op['builds'].items():
            blob = z.read(f"{op['name']}/{arm}.so")
            assert hashlib.sha256(blob).hexdigest() == meta['sha256'] and len(blob) == meta['bytes']
            (od / f"{arm}.so").write_bytes(blob)
print("  Verified 144 baseline ELFs from anza-10000-sbpf.zip")
EOF

echo "[2/4] Node runtime dependencies (litesvm@1.6.4, @solana/kit@8.7.0)"
if [ -n "${LOCAL_NODE_MODULES:-}" ]; then
  rm -rf "$DEPS/node/node_modules"
  ln -s "$LOCAL_NODE_MODULES" "$DEPS/node/node_modules"
elif [ ! -d "$DEPS/node/node_modules/litesvm" ]; then
  (cd "$DEPS/node" && npm ci --no-audit --no-fund >/dev/null)
fi
node - "$DEPS/node/node_modules" <<'JS'
const lv=require(process.argv[2]+'/litesvm/package.json').version;
const kv=require(process.argv[2]+'/@solana/kit/package.json').version;
if(lv!=='1.6.4'||kv!=='8.7.0') throw Error('Unexpected versions: '+lv+' '+kv);
console.log('  Verified Node', process.version, 'litesvm', lv, '@solana/kit', kv);
JS

echo "[3/4] Crust compiler ($CRUST_REV)"
CRUST_DIR="$DEPS/crust-$CRUST_REV"
if [ ! -d "$CRUST_DIR/compiler" ]; then
  mkdir -p "$CRUST_DIR"
  if [ -n "${LOCAL_CRUST_REPO:-}" ]; then
    git -C "$LOCAL_CRUST_REPO" archive "$CRUST_REV" compiler | tar -xf - -C "$CRUST_DIR"
  else
    git init -q "$CRUST_DIR/.git-tmp"
    git -C "$CRUST_DIR/.git-tmp" remote add origin https://github.com/Solizardking/Crust.git
    git -C "$CRUST_DIR/.git-tmp" fetch -q --depth 1 --filter=blob:none origin "$CRUST_REV"
    git -C "$CRUST_DIR/.git-tmp" archive FETCH_HEAD compiler | tar -xf - -C "$CRUST_DIR"
    rm -rf "$CRUST_DIR/.git-tmp"
  fi
fi
echo "  Ready: $CRUST_DIR/compiler"

if [ "${SKIP_LEAN:-0}" != "1" ]; then
  echo "[4/4] lean-svm compiler ($LEAN_REV, pinned by percolator-lean@8504f03)"
  if [ ! -e "$DEPS/lean-svm" ]; then
    if [ -n "${LOCAL_LEANSVM_REPO:-}" ]; then
      got="$(git -C "$LOCAL_LEANSVM_REPO" rev-parse HEAD)"
      if [ "$got" != "$LEAN_REV" ]; then echo "LOCAL_LEANSVM_REPO HEAD $got != $LEAN_REV" >&2; exit 1; fi
      ln -s "$LOCAL_LEANSVM_REPO" "$DEPS/lean-svm"
    else
      git init -q "$DEPS/lean-svm"
      git -C "$DEPS/lean-svm" fetch -q --depth 1 https://github.com/aeyakovenko/lean-svm "$LEAN_REV"
      git -C "$DEPS/lean-svm" checkout -q "$LEAN_REV"
    fi
  fi
  [ "$(git -C "$DEPS/lean-svm" rev-parse HEAD)" = "$LEAN_REV" ] || { echo "Unexpected lean-svm revision" >&2; exit 1; }
  echo "  Ready: $DEPS/lean-svm ($(git -C "$DEPS/lean-svm" rev-parse --short HEAD))"
fi
