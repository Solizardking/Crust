#!/usr/bin/env bash
# Run from the repository root. Requires preinstalled, checksum-verified
# Anza platform-tools v1.54 and the pinned Solders runtime.
set -euo pipefail
: "${SBF_PLATFORM_TOOLS:?Point to the extracted Anza platform-tools v1.54}"
T="$(cd "$SBF_PLATFORM_TOOLS" && pwd -P)"
export PATH="$T/llvm/bin:$T/rust/bin:$PATH"
export RUSTC="$T/rust/bin/rustc"
export CARGO_TARGET_SBPFV3_SOLANA_SOLANA_LINKER="$T/llvm/bin/ld.lld"
out=$(mktemp -d)
export CARGO_TARGET_DIR="$out/target"
"$RUSTC" --version
python3 -m crustcli compile stdlib/token.crust --target sbpf-token --out "$out/crust.so"
for level in 3 z; do
  CARGO_PROFILE_RELEASE_OPT_LEVEL="$level" cargo build --locked --release \
    --target sbpfv3-solana-solana --manifest-path benchmarks/ctc1-pinocchio/Cargo.toml
  "$T/llvm/bin/llvm-objcopy" --strip-all \
    "$CARGO_TARGET_DIR/sbpfv3-solana-solana/release/ctc1_pinocchio.so" "$out/pinocchio-$level.so"
  python3 -m native.token_replay "$out/crust.so" --compare "$out/pinocchio-$level.so" > "$out/comparison-$level.json"
done
printf '%s\n' "$out"
