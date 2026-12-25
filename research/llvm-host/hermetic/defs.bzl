"""Rules for one library built from Crust, C++ and Zig modules.

Each module makes a native -O3 object and a ThinLTO bitcode object; Bazel only
runs the one the link asks for. ThinLTO is distributed: a thin link writes one
index per module, then each backend is its own Bazel action. LLD's private
cache is not used, so every cache key covers the toolchain, flags and inputs.
"""

ModuleInfo = provider(fields = ["native", "bitcode"])
InterfaceInfo = provider(fields = ["header", "zig"])

_TARGET = "--target=x86_64-unknown-linux-gnu"
_CLANG = ["clang", _TARGET, "-O3", "-fPIC", "-c", "-Wno-override-module"]
_ZIG = ["build-obj", "-target", "x86_64-linux-gnu", "-mcpu", "baseline", "-O", "ReleaseFast", "-fPIC", "-fstrip"]

_TOOLS = {
    "_zig": attr.label(default = "@zig//:ziglang/zig", allow_single_file = True, executable = True, cfg = "exec"),
    "_clang_headers": attr.label(default = "@zig//:clang_headers"),
    "_zig_std": attr.label(default = "@zig//:zig_std"),
    "_python": attr.label(default = "@python//:bin/python3.12", allow_single_file = True, executable = True, cfg = "exec"),
    "_stdlib": attr.label(default = "@python//:stdlib"),
    "_compiler": attr.label(default = "@crust//:compiler"),
    "_driver": attr.label(default = "//:driver.py", allow_single_file = True),
    "_lowering": attr.label(default = "//:lower_u64.py", allow_single_file = True),
}

def _drive(ctx, step, args, inputs, outputs, mnemonic, env = {}, unused = None):
    """Runs a driver.py step under the pinned Python."""
    ctx.actions.run(
        executable = ctx.executable._python,
        arguments = ["-I", "-S", "-B", ctx.file._driver.path, step] + args,
        inputs = depset(inputs + [ctx.file._driver, ctx.executable._zig], transitive = [ctx.attr._stdlib.files]),
        outputs = outputs,
        mnemonic = mnemonic,
        env = env,
        unused_inputs_list = unused,
    )

def _clang(ctx, args, inputs, output, mnemonic):
    ctx.actions.run(
        executable = ctx.executable._zig,
        arguments = _CLANG + args + ["-o", output.path],
        inputs = inputs,
        outputs = [output],
        mnemonic = mnemonic,
    )

def _outputs(ctx):
    return (
        ctx.actions.declare_file(ctx.label.name + ".native.o"),
        ctx.actions.declare_file(ctx.label.name + ".thin.o"),
    )

def _crust_module(ctx):
    src = ctx.file.src
    ll = ctx.actions.declare_file(ctx.label.name + ".ll")
    header = ctx.actions.declare_file(ctx.label.name + ".h")
    zig = ctx.actions.declare_file(ctx.label.name + ".zig")
    compiler = ctx.files._compiler
    _drive(
        ctx,
        "crust",
        [src.path, ll.path, header.path, zig.path],
        [src, ctx.file._lowering] + compiler,
        [ll, header, zig],
        "CrustLower",
        env = {"CRUST_ROOT": compiler[0].dirname.rpartition("/")[0]},
    )
    native, thin = _outputs(ctx)
    _clang(ctx, ["-x", "ir", ll.path], [ll], native, "CrustNative")
    _clang(ctx, ["-flto=thin", "-x", "ir", ll.path], [ll], thin, "CrustBitcode")
    return [
        DefaultInfo(files = depset([ll, header, zig])),
        ModuleInfo(native = native, bitcode = thin),
        InterfaceInfo(header = header, zig = zig),
    ]

crust_module = rule(
    implementation = _crust_module,
    attrs = dict(_TOOLS, src = attr.label(mandatory = True, allow_single_file = [".crust"])),
)

def _cc_module(ctx):
    headers = ctx.files.hdrs + [d[InterfaceInfo].header for d in ctx.attr.deps]
    dirs = {h.dirname: None for h in headers}
    args = ["-std=c++17", "-ffreestanding", "-nostdlibinc", "-fno-exceptions", "-fno-rtti", "-Wall", "-Werror"]
    args += ["-resource-dir", ctx.executable._zig.dirname + "/lib"]
    for d in dirs:
        args += ["-iquote", d]
    inputs = depset([ctx.file.src] + headers, transitive = [ctx.attr._clang_headers.files])
    native, thin = _outputs(ctx)
    _clang(ctx, args + [ctx.file.src.path], inputs, native, "CcNative")
    _clang(ctx, args + ["-flto=thin", ctx.file.src.path], inputs, thin, "CcBitcode")
    return [ModuleInfo(native = native, bitcode = thin)]

cc_module = rule(
    implementation = _cc_module,
    attrs = dict(
        _TOOLS,
        src = attr.label(mandatory = True, allow_single_file = [".cc"]),
        hdrs = attr.label_list(allow_files = [".h"]),
        deps = attr.label_list(providers = [InterfaceInfo]),
    ),
)

def _zig_module(ctx):
    deps = {d.label.name: d[InterfaceInfo].zig for d in ctx.attr.deps}
    modules = []
    for name in deps:
        modules += ["--dep", name]
    modules.append("-Mroot=" + ctx.file.src.path)
    modules += ["-M%s=%s" % (name, f.path) for name, f in deps.items()]
    inputs = [ctx.file.src] + deps.values() + ctx.files._zig_std
    native, thin = _outputs(ctx)
    raw = ctx.actions.declare_file(ctx.label.name + ".raw.bc")
    base = [ctx.executable._zig.path] + _ZIG + ["--name", ctx.label.name]
    _drive(ctx, "zig", base + ["-femit-bin=" + native.path] + modules, inputs, [native], "ZigNative")
    _drive(ctx, "zig", base + ["-fno-emit-bin", "-femit-llvm-bc=" + raw.path] + modules, inputs, [raw], "ZigEmitBitcode")

    # Zig 0.14 writes plain bitcode; the same LLVM adds the ThinLTO summary.
    _clang(ctx, ["-flto=thin", "-x", "ir", raw.path], [raw], thin, "ZigBitcode")
    return [ModuleInfo(native = native, bitcode = thin)]

zig_module = rule(
    implementation = _zig_module,
    attrs = dict(
        _TOOLS,
        src = attr.label(mandatory = True, allow_single_file = [".zig"]),
        deps = attr.label_list(providers = [InterfaceInfo]),
    ),
)

def _thinlto(ctx, bitcode, link):
    """Thin link, then one backend action per module. Returns native objects."""
    name = ctx.label.name
    root = ctx.bin_dir.path + "/"
    shift = root + ctx.label.package + "/" + name + ".index/"
    indexes, imports = [], []
    for f in bitcode:
        rel = "%s.index/%s" % (name, f.path[len(root):])
        indexes.append(ctx.actions.declare_file(rel + ".thinlto.bc"))
        imports.append(ctx.actions.declare_file(rel + ".imports"))
    ctx.actions.run(
        executable = ctx.executable._zig,
        arguments = link + [
            "--thinlto-index-only",
            "--thinlto-emit-imports-files",
            "--thinlto-prefix-replace=%s;%s" % (root, shift),
            "-o",
            "/dev/null",
        ] + [f.path for f in bitcode],
        inputs = bitcode + [ctx.file.exports],
        outputs = indexes + imports,
        mnemonic = "ThinLink",
    )
    listing = ctx.actions.declare_file(name + ".modules")
    ctx.actions.write(listing, "".join([f.path + "\n" for f in bitcode]))
    objects = []
    for f, index, imported in zip(bitcode, indexes, imports):
        out = ctx.actions.declare_file("%s.opt/%s.o" % (name, f.basename))
        unused = ctx.actions.declare_file("%s.opt/%s.unused" % (name, f.basename))
        _drive(
            ctx,
            "backend",
            [index.path, imported.path, unused.path, listing.path, ctx.executable._zig.path] +
            _CLANG + ["-x", "ir", f.path, "-fthinlto-index=" + index.path, "-o", out.path],
            bitcode + [index, imported, listing],
            [out, unused],
            "ThinBackend",
            unused = unused,
        )
        objects.append(out)
    return objects

def _polyglot_library(ctx):
    out = ctx.actions.declare_file("lib%s.so" % ctx.label.name)
    link = ["ld.lld", "-m", "elf_x86_64", "-shared", "-O2", "--lto-O3", "--gc-sections", "-Bsymbolic", "--build-id=none", "-z", "defs", "--version-script=" + ctx.file.exports.path]
    if ctx.attr.lto == "thin":
        objects = _thinlto(ctx, [m[ModuleInfo].bitcode for m in ctx.attr.modules], link)
    else:
        objects = [m[ModuleInfo].native for m in ctx.attr.modules]
    ctx.actions.run(
        executable = ctx.executable._zig,
        arguments = link + ["-o", out.path] + [f.path for f in objects],
        inputs = objects + [ctx.file.exports],
        outputs = [out],
        mnemonic = "Link",
    )
    return [DefaultInfo(files = depset([out])), OutputGroupInfo(objects = depset(objects))]

polyglot_library = rule(
    implementation = _polyglot_library,
    attrs = dict(
        _TOOLS,
        modules = attr.label_list(mandatory = True, providers = [ModuleInfo]),
        exports = attr.label(mandatory = True, allow_single_file = True),
        lto = attr.string(mandatory = True, values = ["native", "thin"]),
    ),
)
