#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p results
python3 scripts/toolchain_check.py
clang -c -fPIC -Wall -Wextra -Werror native/checked_debit_x86_64.S -o native/checked_debit_x86_64.o
clang -shared -nostdlib -Wl,--no-undefined -Wl,-z,defs -o native/libchecked_debit.so native/checked_debit_x86_64.o
clang --target=wasm32-unknown-unknown -O2 -Wall -Wextra -Werror -nostdlib -fno-builtin \
  -Wl,--no-entry -Wl,--export-memory -Wl,--initial-memory=131072 -Wl,--max-memory=131072 -Wl,--strip-all \
  -Wl,--export=checked_debit_bae -Wl,--export=checked_debit_bea \
  -Wl,--export=checked_debit_abe -Wl,--export=checked_debit_aeb \
  -Wl,--export=checked_debit_eba -Wl,--export=checked_debit_eab \
  wasm/checked_debit.c -o wasm/checked_debit.wasm
python3 scripts/run_differential.py
node wasm/inspect.mjs wasm/checked_debit.wasm > results/wasm-module-inspection.json
objdump -d native/checked_debit_x86_64.o > results/native-disassembly.txt
llvm-objdump -d wasm/checked_debit.wasm > results/wasm-disassembly.txt
nm -D --defined-only native/libchecked_debit.so > results/native-exports.txt
nm -D --undefined-only native/libchecked_debit.so > results/native-undefined-symbols.txt
readelf -h native/libchecked_debit.so > results/native-elf-header.txt
python3 - <<'PYTEXT'
from pathlib import Path
for name in ("native-disassembly.txt", "wasm-disassembly.txt", "native-elf-header.txt"):
    path = Path("results") / name
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")
PYTEXT
