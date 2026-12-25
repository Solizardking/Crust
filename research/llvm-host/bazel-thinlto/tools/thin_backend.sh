#!/bin/bash
# One distributed-ThinLTO backend: -O3 optimisation + codegen of one module
# against its individual index. Writes the Bazel unused-inputs list: every
# module this one did not import, so edits to those do not re-run it.
set -euo pipefail
clang="$1"; triple="$2"; bc="$3"; idx="$4"; imports="$5"; all="$6"; unused="$7"; obj="$8"; ir="${9:-}"
"$clang" --target="$triple" -O3 -fPIC -c -x ir "$bc" -fthinlto-index="$idx" -o "$obj" \
  -Wno-override-module -Wno-unused-command-line-argument
if [[ -n "$ir" ]]; then
  # Post--O3 IR of this module (same index, same pipeline), for the exports check.
  "$clang" --target="$triple" -O3 -S -emit-llvm -x ir "$bc" -fthinlto-index="$idx" -o "$ir" \
    -Wno-override-module -Wno-unused-command-line-argument
fi
{ grep -vxF -f "$imports" "$all" || true; } | { grep -vxF "$bc" || true; } > "$unused"
