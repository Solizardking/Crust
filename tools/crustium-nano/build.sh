#!/bin/sh
# SPDX-License-Identifier: MIT
# Fetch the pinned, reviewed upstream source separately; no implicit network.
set -eu
cd "$(dirname "$0")"
archive=${1:?usage: sh build.sh path/to/quickjs-ng-v0.19.0.tar.gz}
archive="$(realpath "$archive")"
expected=255855fc8253b6db19f7e2155d0e2b0282a60a1005202c9974c57b66619d33c9
printf '%s  %s\n' "$expected" "$archive" | sha256sum -c -
mkdir -p .build/tmp .build/qjs
export TMPDIR="$PWD/.build/tmp"
tar -xzf "$archive" --strip-components=1 -C .build/qjs
cc -std=c11 -D_GNU_SOURCE -O2 -I.build/qjs nano.c .build/qjs/quickjs.c .build/qjs/dtoa.c .build/qjs/libregexp.c .build/qjs/libunicode.c -s -lm -ldl -pthread -Wl,-Bstatic -lz -Wl,-Bdynamic -o nano
