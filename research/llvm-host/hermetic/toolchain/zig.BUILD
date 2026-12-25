package(default_visibility = ["//visibility:public"])

exports_files(["ziglang/zig"])

# Clang only needs its own builtin headers.
filegroup(
    name = "clang_headers",
    srcs = glob(["ziglang/lib/include/**"]),
)

filegroup(
    name = "zig_std",
    srcs = glob([
        "ziglang/lib/std/**",
        "ziglang/lib/compiler_rt/**",
        "ziglang/lib/*.zig",
    ]),
)
