"""Pinned LLVM toolchain repository (module extension).

Downloads the official LLVM 20.1.8 Linux release (sha256-pinned) and extracts
only the tools this experiment runs, with the pinned rules_python interpreter
(the host has no xz, and the full tree is ~10 GiB unpacked).
"""

LLVM_VERSION = "20.1.8"

_RELEASES = {
    "linux-aarch64": struct(
        url = "https://github.com/llvm/llvm-project/releases/download/llvmorg-20.1.8/LLVM-20.1.8-Linux-ARM64.tar.xz",
        sha256 = "b855cc17d935fdd83da82206b7a7cfc680095efd1e9e8182c4a05e761958bef8",
        prefix = "LLVM-20.1.8-Linux-ARM64",
    ),
    "linux-x86_64": struct(
        url = "https://github.com/llvm/llvm-project/releases/download/llvmorg-20.1.8/LLVM-20.1.8-Linux-X64.tar.xz",
        sha256 = "",  # not exercised in this experiment; fill in before use
        prefix = "LLVM-20.1.8-Linux-X64",
    ),
}

TOOLS = ["clang-20", "lld", "opt", "llvm-as", "llvm-dis", "llvm-link", "llvm-nm", "llvm-bcanalyzer"]
LINKS = {"clang": "clang-20", "ld.lld": "lld"}

_BUILD = """
package(default_visibility = ["//visibility:public"])
exports_files(glob(["bin/*"]))
filegroup(name = "all", srcs = glob(["bin/*"]))
filegroup(name = "clang", srcs = ["bin/clang-20"])
filegroup(name = "lld", srcs = ["bin/lld"])
filegroup(name = "opt", srcs = ["bin/opt"])
filegroup(name = "llvm_as", srcs = ["bin/llvm-as"])
filegroup(name = "llvm_dis", srcs = ["bin/llvm-dis"])
filegroup(name = "llvm_link", srcs = ["bin/llvm-link"])
filegroup(name = "llvm_nm", srcs = ["bin/llvm-nm"])
"""

def _host_key(rctx):
    os = rctx.os.name.lower()
    arch = rctx.os.arch.lower()
    if "linux" not in os:
        fail("this experiment pins Linux LLVM releases only")
    return "linux-aarch64" if arch in ("aarch64", "arm64") else "linux-x86_64"

def _llvm_repo_impl(rctx):
    rel = _RELEASES[_host_key(rctx)]
    if not rel.sha256:
        fail("no pinned sha256 for this host")
    rctx.download(url = rel.url, output = "llvm.tar.xz", sha256 = rel.sha256)
    python = rctx.path(rctx.attr._python)
    script = rctx.path(rctx.attr._extract)
    res = rctx.execute(
        [python, script, "llvm.tar.xz", rel.prefix, "."] + TOOLS,
        timeout = 3600,
    )
    if res.return_code != 0:
        fail("LLVM extract failed:\n" + res.stdout + res.stderr)
    rctx.delete("llvm.tar.xz")
    for link, target in LINKS.items():
        rctx.symlink("bin/" + target, "bin/" + link)
    rctx.file("BUILD.bazel", _BUILD)
    rctx.file("VERSION", LLVM_VERSION + "\n" + rel.sha256 + "\n")

llvm_repo = repository_rule(
    implementation = _llvm_repo_impl,
    attrs = {
        "_python": attr.label(default = "@python_3_12_host//:python"),
        "_extract": attr.label(default = "//tools:llvm_extract.py"),
    },
)

def _llvm_ext_impl(mctx):
    llvm_repo(name = "llvm_toolchain")
    return mctx.extension_metadata(reproducible = True)

llvm = module_extension(implementation = _llvm_ext_impl)
