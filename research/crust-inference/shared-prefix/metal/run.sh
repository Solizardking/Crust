#!/bin/sh
set -eu
cd "$(dirname "$0")"
test "$(uname -s)" = Darwin || { echo "Apple Metal requires macOS." >&2; exit 1; }
xcrun swiftc -O -framework Metal run.swift -o /tmp/crust-metal-replay
/tmp/crust-metal-replay attention.metal
