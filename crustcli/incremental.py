"""Opt-in local scalar Python build cache; not a proof cache or security boundary."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from compiler import ast_nodes as A
from compiler.codegen_py import generate_python
from compiler.errors import CompileError
from compiler.parser import parse_source
from compiler.typecheck import check_module
from compiler.version import compiler_sha256

SCHEMA = "crust/scalar-build-cache/v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(source, cache_dir):
    # Always parse and type-check, even on a cache hit.
    module = parse_source(source)
    protections = check_module(module)
    if not module.items or any(not isinstance(i, A.FnDecl) for i in module.items):
        raise CompileError("incremental preview requires a scalar function-only module")
    compiler = compiler_sha256()
    if not compiler:
        raise CompileError("incremental preview requires a source compiler checkout")
    key_data = {"schema": SCHEMA, "target": "python", "compiler": compiler,
                "source": digest(source.encode("utf-8"))}
    key = digest(json.dumps(key_data, sort_keys=True).encode())
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    entry = cache_dir / (key + ".json")
    try:
        previous = json.loads(entry.read_text(encoding="utf-8"))
        if isinstance(previous, dict) and previous.get("key") == key_data:
            artifact = previous.get("artifact")
            if isinstance(artifact, str) and digest(artifact.encode()) == previous.get("artifact_sha256"):
                return artifact, True
    except (OSError, ValueError, UnicodeError):
        pass
    artifact = generate_python(module, protections)
    record = {"key": key_data, "artifact": artifact, "artifact_sha256": digest(artifact.encode())}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache_dir, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(record, handle, sort_keys=True)
            handle.flush()
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, entry)
    finally:
        temporary.unlink(missing_ok=True)
    return artifact, False


def run(args):
    import sys
    try:
        source = args.source.read_text(encoding="utf-8")
        if args.source.resolve() == args.out.resolve() or args.out.exists():
            raise CompileError("refusing to overwrite source or existing output")
        artifact, hit = build(source, args.cache_dir)
        with args.out.open("x", encoding="utf-8", newline="\n") as out:
            out.write(artifact)
    except CompileError as exc:
        print(exc.format(str(args.source)), file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as exc:
        print(f"crust: {exc}", file=sys.stderr)
        return 3
    print(json.dumps({"cache_hit": hit, "artifact_sha256": digest(artifact.encode()),
                      "scope": "local scalar Python build; no proof reuse"}, sort_keys=True))
    return 0
