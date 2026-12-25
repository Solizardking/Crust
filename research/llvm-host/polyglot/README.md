# C++ × Zig × Crust local polyglot experiment

The prototype exercises a native C ABI shared by three languages. Crust lowers via the existing typed frontend and LLVM 17, Zig emits a native object, C++ links both. LLVM versions used by different frontends need not match in this **object-link** experiment; shared IR/ThinLTO is a separate research step.

Use the locally pinned Linux x86-64 toolchain: Zig 0.15.2, Bazel 8.4.2, LLVM 17, GCC/G++ and Python. The Zig release manifest is at https://ziglang.org/download/index.json and Bazel's binary checksum is at https://releases.bazel.build/8.4.2/release/bazel-8.4.2-linux-x86_64.sha256. Record their hashes, the compiler version and target. No production infrastructure or deployed programs involved.

The first benchmark is a three-module local graph. Measure a cold build, no-op rebuild and one leaf edit, and verify the executable actually changes and still computes the updated expectation. This does not demonstrate hermetic remote action caching or cross-language LTO until the toolchain/sysroot and input closures are fully pinned.

## Measured first graph, Linux x86-64

The tool archives were fetched from official sources and matched the published SHA-256 values. Native Zig + native Crust linked with a C++ harness. The local Make graph successfully ran cold, warm no-op, a Zig leaf edit, and restored input. The leaf edit rebuilt only Zig and the final link: Crust and C++ object digests stayed identical. Restoring the leaf reproduced all original object and executable bytes. `receipt.json` records the measurements. Cold means a fresh output graph, not a cold machine or toolchain cache.

To reproduce from repository root, stage the files in a disposable directory, not a checkout:

```sh
work=$(mktemp -d)
cp research/llvm-host/polyglot/{main.cc,leaf.zig,Makefile,MODULE.bazel,BUILD.bazel} "$work/"
cp research/llvm-host/{checked_add.crust,lower.py,compile_host.py} "$work/"
git archive 70cb54b6d86a9ab56465de844a9b5a422a8e7ef7 compiler > "$work/compiler_src.tar"
cd "$work"
make -j3 PYTHON=python3 ZIG=/absolute/path/to/zig
./polyglot.bin 50
make -j3 PYTHON=python3 ZIG=/absolute/path/to/zig
```

Bazel's experimental BUILD graph is included but its execution is blocked: Bazel 8.4.2 could not establish TLS trust to its official central registry during module resolution. No certificate check was disabled. Supply a correctly trusted registry connection and declared, pinned toolchain/sysroot inputs before describing the build as hermetic. Cross-language LLVM bitcode linkage/ThinLTO and the 10M+ line workload are still pending. The current benchmark deliberately links native objects instead of claiming common LLVM bitcode compatibility.

For the full four-condition comparison, copy `benchmark.py` into the fresh staging directory before building and run `ZIG=/absolute/path/to/zig PYTHON=python3 python3 benchmark.py`. A second fresh staging directory also passed the incremental assertions, but its Zig object and final binary digests differed from the first directory. Cross-path reproducibility is therefore **not established**; investigate Zig's path-dependent metadata before claiming hermetic builds.
