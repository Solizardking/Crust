load("@rules_python//python:py_library.bzl", "py_library")

package(default_visibility = ["//visibility:public"])

# Only the fn-layer front end (read-only) plus the research lowering;
# nothing from the sBPF path.
py_library(
    name = "compiler",
    srcs = [
        "research/llvm-host/bazel-thinlto/crust_llvm.py",
        "compiler/__init__.py",
        "compiler/ast_nodes.py",
        "compiler/errors.py",
        "compiler/ir.py",
        "compiler/lexer.py",
        "compiler/parser.py",
        "compiler/typecheck.py",
    ],
    imports = [".", "research/llvm-host/bazel-thinlto"],
)
