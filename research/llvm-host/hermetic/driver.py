"""Build steps that need more than one command. Run only by defs.bzl."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent


def crust(src, ll, header, zig):
    sys.path[:0] = [str(HERE), os.environ["CRUST_ROOT"]]
    import lower_u64
    source = Path(src).read_text(encoding="utf-8")
    name = Path(src).stem
    for path, text in ((ll, lower_u64.lower(source, name)), (header, lower_u64.c_header(source)),
                       (zig, lower_u64.zig_interface(source))):
        Path(path).write_text(text, encoding="utf-8", newline="\n")


def zig(*command):
    # Zig insists on a cache folder. A throwaway one keeps Bazel the only cache.
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=cache, ZIG_LOCAL_CACHE_DIR=cache)
        subprocess.run(command, check=True, env=env)


def thinlto_backend(index, imports, unused, modules, *command):
    """Optimize one module, then tell Bazel which other modules it never read."""
    subprocess.run(command, check=True)
    read = set(Path(imports).read_text().split())
    others = Path(modules).read_text().split()
    own = command[command.index("ir") + 1]
    Path(unused).write_text("".join(f"{m}\n" for m in others if m not in read and m != own))


if __name__ == "__main__":
    {"crust": crust, "zig": zig, "backend": thinlto_backend}[sys.argv[1]](*sys.argv[2:])
