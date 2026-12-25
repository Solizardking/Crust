"""Bazel rules: every language stops at LLVM bitcode, then ThinLTO.

  crust_bc      .crust -> crust_llvm.py (pinned Python) -> .ll -> ThinLTO .bc
                (+ C header and CcInfo so C++ can include it, + Zig externs)
  zig_bc        .zig   -> zig build-obj -femit-llvm-bc -> ThinLTO .bc
  cc_bitcode    cc_library compiled by hermetic_cc_toolchain (zig cc) with
                -flto=thin: its objects ARE ThinLTO bitcode; this rule lifts them
  thinlto_objs  distributed ThinLTO: one thin-link (index) action, then one
                -O3 backend action per module. Each backend declares the
                modules it did not import as unused inputs, so an edit only
                re-runs the backends whose own module or imports changed.
  full_lto_obj  baseline: llvm-link everything, internalize + lto<O3>, one codegen
  crust_exports_check
                post-O3 check that every exported Crust symbol is defined in
                the final binary with the signature its manifest declares.
                Host code is EXECUTABLE EVIDENCE ONLY: no proof claim.
"""

load("@rules_cc//cc/common:cc_common.bzl", "cc_common")
load("@rules_cc//cc/common:cc_info.bzl", "CcInfo")

# zig's target triple for aarch64-linux-gnu.2.28 (what hermetic_cc_toolchain
# targets on this host); every bitcode module and backend uses the same one.
TRIPLE = "aarch64-unknown-linux5.10.0-gnu2.28.0"
ZIG_TARGET = "aarch64-linux-gnu.2.28"

PolyBcInfo = provider(
    doc = "ThinLTO bitcode modules contributed to the polyglot link.",
    fields = {
        "bcs": "depset[File]: ThinLTO bitcode (with module summaries)",
        "crust_bcs": "depset[File]: the subset produced from Crust",
        "manifests": "depset[File]: crust/llvm-exports/v1 manifests",
    },
)

_LLVM_ATTRS = {
    "_clang": attr.label(default = "@llvm_toolchain//:bin/clang-20", allow_single_file = True, cfg = "exec", executable = True),
    "_lld": attr.label(default = "@llvm_toolchain//:bin/lld", allow_single_file = True, cfg = "exec", executable = True),
    "_opt": attr.label(default = "@llvm_toolchain//:bin/opt", allow_single_file = True, cfg = "exec", executable = True),
    "_llvm_link": attr.label(default = "@llvm_toolchain//:bin/llvm-link", allow_single_file = True, cfg = "exec", executable = True),
    "_llvm_nm": attr.label(default = "@llvm_toolchain//:bin/llvm-nm", allow_single_file = True, cfg = "exec", executable = True),
    "_llvm_dis": attr.label(default = "@llvm_toolchain//:bin/llvm-dis", allow_single_file = True, cfg = "exec", executable = True),
}

def _summarize(ctx, src_ll_or_bc, out, mnemonic, extra = []):
    """clang -x ir -O3 -flto=thin: ThinLTO pre-link pipeline + module summary."""
    ctx.actions.run(
        executable = ctx.executable._clang,
        arguments = ["--target=" + TRIPLE, "-O3", "-flto=thin", "-c", "-x", "ir",
                     "-Wno-override-module", src_ll_or_bc.path, "-o", out.path] + extra,
        inputs = [src_ll_or_bc],
        outputs = [out],
        mnemonic = mnemonic,
        progress_message = "%s %s" % (mnemonic, out.short_path),
    )

# ------------------------------------------------------- zig_target_attrs
def _zig_target_attrs_impl(ctx):
    """Probe the target-cpu/target-features the pinned Zig gives functions for
    ZIG_TARGET (zig c++ for the same target gives the same feature set). Crust
    functions are stamped with them: LLVM will not inline across functions
    whose target attributes conflict, which blocked Crust inlining entirely."""
    probe = ctx.actions.declare_file(ctx.label.name + ".probe.zig")
    bc = ctx.actions.declare_file(ctx.label.name + ".probe.bc")
    out = ctx.actions.declare_file(ctx.label.name + ".txt")
    ctx.actions.write(probe, "export fn crust_target_probe(x: u64) u64 {\n    return x +% 1;\n}\n")
    ctx.actions.run_shell(
        command = """set -euo pipefail
t=$(mktemp -d)
"$1" build-obj "$2" -OReleaseFast -target {target} -fno-emit-bin -femit-llvm-bc="$3" \
  -fsingle-threaded -fno-stack-check -fstrip --name probe --cache-dir "$t/l" --global-cache-dir "$t/g"
rm -rf "$t"
"$4" "$3" -o - | grep -oE '"target-(cpu|features)"="[^"]*"' | sort -u | tr '\\n' ' ' > "$5"
grep -q target-features "$5"
""".format(target = ZIG_TARGET),
        arguments = [ctx.executable._zig.path, probe.path, bc.path, ctx.executable._llvm_dis.path, out.path],
        inputs = [probe],
        tools = ctx.files._zig_files + [ctx.executable._llvm_dis],
        outputs = [bc, out],
        mnemonic = "ZigTargetAttrs",
    )
    return [DefaultInfo(files = depset([out]))]

zig_target_attrs = rule(
    implementation = _zig_target_attrs_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "_zig": attr.label(default = "@zig_config//:zig", allow_single_file = True, cfg = "exec", executable = True),
        "_zig_files": attr.label(default = "@zig_config//:all", cfg = "exec"),
    }),
)

# ---------------------------------------------------------------- crust_bc
def _crust_bc_impl(ctx):
    n = ctx.label.name
    ll = ctx.actions.declare_file(n + ".ll")
    hdr = ctx.actions.declare_file(n + ".h")
    zx = ctx.actions.declare_file(n + ".externs.zig")
    man = ctx.actions.declare_file(n + ".exports.json")
    bc = ctx.actions.declare_file(n + ".bc")
    ctx.actions.run(
        executable = ctx.executable._emit,
        arguments = [ctx.file.src.path, "--out", ll.path, "--module-name", n,
                     "--prefix", ctx.attr.prefix, "--triple", TRIPLE,
                     "--header", hdr.path, "--zig-externs", zx.path,
                     "--manifest", man.path, "--fn-attrs-file", ctx.file._fn_attrs.path],
        inputs = [ctx.file.src, ctx.file._fn_attrs],
        outputs = [ll, hdr, zx, man],
        mnemonic = "CrustEmitLlvm",
        progress_message = "crust_llvm %s" % ctx.file.src.short_path,
    )
    _summarize(ctx, ll, bc, "CrustBitcode")
    cc = CcInfo(compilation_context = cc_common.create_compilation_context(
        headers = depset([hdr]),
        includes = depset([hdr.dirname]),
    ))
    return [
        DefaultInfo(files = depset([bc, hdr, man])),
        PolyBcInfo(bcs = depset([bc]), crust_bcs = depset([bc]), manifests = depset([man])),
        cc,
        OutputGroupInfo(ll = depset([ll]), zig_externs = depset([zx])),
    ]

crust_bc = rule(
    implementation = _crust_bc_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "src": attr.label(allow_single_file = [".crust"], mandatory = True),
        "prefix": attr.string(default = "crust_"),
        "_emit": attr.label(default = "//tools:crust_emit_llvm", cfg = "exec", executable = True),
        "_fn_attrs": attr.label(default = "//tools:host_fn_attrs", allow_single_file = True),
    }),
)

# ------------------------------------------------------------------ zig_bc
def _zig_bc_impl(ctx):
    n = ctx.label.name
    raw = ctx.actions.declare_file(n + ".zig.raw.bc")
    bc = ctx.actions.declare_file(n + ".bc")
    zig = ctx.executable._zig
    ctx.actions.run_shell(
        command = """set -eu
t=$(mktemp -d)
"$1" build-obj "$2" -OReleaseFast -target {target} -fno-emit-bin -femit-llvm-bc="$3" \
  -fsingle-threaded -fno-stack-check -fstrip --name "$4" \
  --cache-dir "$t/local" --global-cache-dir "$t/global"
rm -rf "$t"
""".format(target = ZIG_TARGET),
        arguments = [zig.path, ctx.file.src.path, raw.path, n],
        inputs = [ctx.file.src],
        tools = ctx.files._zig_files,
        outputs = [raw],
        mnemonic = "ZigBitcode",
        progress_message = "zig build-obj -femit-llvm-bc %s" % ctx.file.src.short_path,
    )
    _summarize(ctx, raw, bc, "ZigThinSummary")
    return [
        DefaultInfo(files = depset([bc])),
        PolyBcInfo(bcs = depset([bc]), crust_bcs = depset(), manifests = depset()),
    ]

zig_bc = rule(
    implementation = _zig_bc_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "src": attr.label(allow_single_file = [".zig"], mandatory = True),
        "deps": attr.label_list(doc = "crust_bc targets whose exports this module calls (documentation + ordering)"),
        "_zig": attr.label(default = "@zig_config//:zig", allow_single_file = True, cfg = "exec", executable = True),
        "_zig_files": attr.label(default = "@zig_config//:all", cfg = "exec"),
    }),
)

# -------------------------------------------------------------- cc_bitcode
def _cc_bitcode_impl(ctx):
    objs = []
    for dep in ctx.attr.deps:
        for li in dep[CcInfo].linking_context.linker_inputs.to_list():
            if li.owner != dep.label:
                continue
            for lib in li.libraries:
                objs.extend(lib.pic_objects or lib.objects)
    return [
        DefaultInfo(files = depset(objs)),
        PolyBcInfo(bcs = depset(objs), crust_bcs = depset(), manifests = depset()),
    ]

cc_bitcode = rule(
    implementation = _cc_bitcode_impl,
    attrs = {"deps": attr.label_list(providers = [CcInfo])},
    doc = "Lift the -flto=thin objects (ThinLTO bitcode) out of cc_library targets.",
)

def _collect(srcs):
    bcs = depset(transitive = [s[PolyBcInfo].bcs for s in srcs]).to_list()
    crust = depset(transitive = [s[PolyBcInfo].crust_bcs for s in srcs]).to_list()
    mans = depset(transitive = [s[PolyBcInfo].manifests for s in srcs]).to_list()
    return sorted(bcs, key = lambda f: f.path), crust, sorted(mans, key = lambda f: f.path)

# ------------------------------------------------------------ thinlto_objs
def _thinlto_objs_impl(ctx):
    bcs, crust, _ = _collect(ctx.attr.srcs)
    crust_paths = {f.path: True for f in crust}
    bin_prefix = ctx.bin_dir.path + "/"
    idx_root = "%s.idx/" % ctx.label.name
    out_prefix = "%s/%s/%s" % (ctx.bin_dir.path, ctx.label.package, idx_root) if ctx.label.package else "%s/%s" % (ctx.bin_dir.path, idx_root)
    all_list = ctx.actions.declare_file(ctx.label.name + ".modules.txt")
    ctx.actions.write(all_list, "".join([b.path + "\n" for b in bcs]))

    idx_outs, per_mod = [], []
    for b in bcs:
        if not b.path.startswith(bin_prefix):
            fail("bitcode outside bin dir: " + b.path)
        rel = b.path[len(bin_prefix):]
        idx = ctx.actions.declare_file(idx_root + rel + ".thinlto.bc")
        imp = ctx.actions.declare_file(idx_root + rel + ".imports")
        idx_outs += [idx, imp]
        per_mod.append((b, idx, imp, rel))

    args = ctx.actions.args()
    args.add("-flavor", "gnu")
    args.add("-m", "aarch64linux")
    args.add("-pie")
    args.add("--thinlto-index-only")
    args.add("--thinlto-emit-imports-files")
    args.add("--thinlto-prefix-replace=%s;%s" % (bin_prefix, out_prefix))
    args.add("--unresolved-symbols=ignore-all")
    args.add("--export-dynamic-symbol=main")
    args.add("--export-dynamic-symbol=" + ctx.attr.export_glob)
    args.add("-o", out_prefix + "thinlink.unused")
    args.add_all(bcs)
    ctx.actions.run(
        executable = ctx.executable._lld,
        arguments = [args],
        inputs = bcs,
        outputs = idx_outs,
        mnemonic = "ThinLink",
        progress_message = "ThinLTO thin-link index over %d modules" % len(bcs),
    )

    objs, post = [], []
    for b, idx, imp, rel in per_mod:
        obj = ctx.actions.declare_file(idx_root + rel + ".o")
        unused = ctx.actions.declare_file(idx_root + rel + ".unused")
        emit_ir = b.path in crust_paths
        outs = [obj, unused]
        ir = None
        if emit_ir:
            ir = ctx.actions.declare_file(idx_root + rel + ".post_o3.ll")
            outs.append(ir)
        ctx.actions.run(
            executable = ctx.executable._backend,
            arguments = [ctx.executable._clang.path, TRIPLE, b.path, idx.path, imp.path,
                         all_list.path, unused.path, obj.path, ir.path if ir else ""],
            inputs = depset([b, idx, imp, all_list], transitive = [depset(bcs)]),
            tools = [ctx.executable._clang],
            outputs = outs,
            unused_inputs_list = unused,
            mnemonic = "ThinBackend",
            progress_message = "ThinLTO -O3 backend %s" % rel,
        )
        objs.append(obj)
        if ir:
            post.append(ir)
    return [
        DefaultInfo(files = depset(objs)),
        OutputGroupInfo(post_o3_ir = depset(post), index = depset(idx_outs)),
    ]

thinlto_objs = rule(
    implementation = _thinlto_objs_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "srcs": attr.label_list(providers = [PolyBcInfo]),
        "export_glob": attr.string(default = "crust_*"),
        "_backend": attr.label(default = "//tools:thin_backend.sh", allow_single_file = True, cfg = "exec", executable = True),
    }),
)

# ------------------------------------------------------------ full_lto_obj
def _full_lto_obj_impl(ctx):
    bcs, _, mans = _collect(ctx.attr.srcs)
    n = ctx.label.name
    merged = ctx.actions.declare_file(n + ".merged.bc")
    opt_bc = ctx.actions.declare_file(n + ".opt.bc")
    keep = ctx.actions.declare_file(n + ".public_api.txt")
    obj = ctx.actions.declare_file(n + ".o")
    ctx.actions.run(
        executable = ctx.executable._llvm_link,
        arguments = ["-o", merged.path] + [b.path for b in bcs],
        inputs = bcs,
        outputs = [merged],
        mnemonic = "FullLtoMerge",
    )
    ctx.actions.run(
        executable = ctx.executable._check,
        arguments = ["public-api", keep.path] + [m.path for m in mans],
        inputs = mans,
        outputs = [keep],
        mnemonic = "CrustPublicApi",
    )
    ctx.actions.run(
        executable = ctx.executable._opt,
        arguments = ["-passes=internalize,lto<O3>", "-internalize-public-api-file=" + keep.path,
                     merged.path, "-o", opt_bc.path],
        inputs = [merged, keep],
        outputs = [opt_bc],
        mnemonic = "FullLtoOpt",
    )
    ctx.actions.run(
        executable = ctx.executable._clang,
        arguments = ["--target=" + TRIPLE, "-O3", "-fPIC", "-c", "-x", "ir", "-Wno-override-module",
                     opt_bc.path, "-o", obj.path],
        inputs = [opt_bc],
        outputs = [obj],
        mnemonic = "FullLtoCodegen",
    )
    return [DefaultInfo(files = depset([obj])), OutputGroupInfo(post_o3_bc = depset([opt_bc]))]

full_lto_obj = rule(
    implementation = _full_lto_obj_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "srcs": attr.label_list(providers = [PolyBcInfo]),
        "_check": attr.label(default = "//tools:check_exports", cfg = "exec", executable = True),
    }),
)

# ----------------------------------------------------- crust_exports_check
def _crust_exports_check_impl(ctx):
    _, _, mans = _collect(ctx.attr.srcs)
    irs = ctx.attr.thin[OutputGroupInfo].post_o3_ir.to_list()
    report = ctx.actions.declare_file(ctx.label.name + ".json")
    args = ["check", "--report", report.path, "--nm", ctx.executable._llvm_nm.path,
            "--binary", ctx.file.binary.path]
    for m in mans:
        args += ["--manifest", m.path]
    for i in irs:
        args += ["--post-o3-ir", i.path]
    ctx.actions.run(
        executable = ctx.executable._check,
        arguments = args,
        inputs = mans + irs + [ctx.file.binary],
        tools = [ctx.executable._llvm_nm],
        outputs = [report],
        mnemonic = "CrustExportsCheck",
    )
    return [DefaultInfo(files = depset([report]))]

crust_exports_check = rule(
    implementation = _crust_exports_check_impl,
    attrs = dict(_LLVM_ATTRS, **{
        "srcs": attr.label_list(providers = [PolyBcInfo]),
        "thin": attr.label(mandatory = True),
        "binary": attr.label(allow_single_file = True, mandatory = True),
        "_check": attr.label(default = "//tools:check_exports", cfg = "exec", executable = True),
    }),
)
