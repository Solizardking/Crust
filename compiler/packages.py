"""Crust package manifests (Crust.toml) and deterministic lockfiles (Crust.lock).

Pure Python 3.10+ standard library (no third-party TOML parser required).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re

from .errors import CompileError
from .lexer import KEYWORDS

MANIFEST_NAME = "Crust.toml"
LOCK_NAME = "Crust.lock"
LOCK_SCHEMA = "crust-lock/v1"
SUPPORTED_EDITIONS = ("2026", "v0.1")
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_KIND_ORDER = {"std": 0, "local": 1, "dep": 2}


def canonical_lf_sha256(raw: bytes) -> str:
    """SHA-256 over canonical LF bytes so hashes match across Linux, macOS and Windows."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def file_lf_sha256(path: Path) -> str:
    try:
        return canonical_lf_sha256(path.read_bytes())
    except OSError as exc:
        raise CompileError(f"cannot read {path}: {exc}") from None


@dataclass(frozen=True)
class PackageManifest:
    root: Path
    manifest_path: Path
    name: str
    version: str
    edition: str
    entry: Path
    entry_rel: str
    dependencies: dict[str, Path] = field(default_factory=dict)
    manifest_sha256: str = ""


def _strip_comment(line: str) -> str:
    in_quote: str | None = None
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote == '"':
            escaped = True
            continue
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
            continue
        if ch == "#" and in_quote is None:
            return line[:idx].strip()
    if in_quote is not None:
        raise ValueError("unterminated string literal")
    return line.strip()


def _parse_string(raw: str, filename: str, lineno: int) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
        inner = raw[1:-1]
        out: list[str] = []
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\":
                if i + 1 >= len(inner):
                    raise CompileError(f"{filename}: unterminated escape", lineno, 1)
                esc = inner[i + 1]
                mapping = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "r": "\r"}
                if esc not in mapping:
                    raise CompileError(f"{filename}: unsupported escape \\{esc}", lineno, 1)
                out.append(mapping[esc])
                i += 2
                continue
            out.append(ch)
            i += 1
        return "".join(out)
    if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
        return raw[1:-1]
    raise CompileError(f"{filename}: expected quoted string, found {raw!r}", lineno, 1)


def _split_top_commas(text: str, filename: str, lineno: int) -> list[str]:
    parts: list[str] = []
    start = 0
    in_quote: str | None = None
    escaped = False
    for idx, ch in enumerate(text):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote == '"':
            escaped = True
            continue
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
            continue
        if ch == "," and in_quote is None:
            part = text[start:idx].strip()
            if part:
                parts.append(part)
            start = idx + 1
    if in_quote is not None:
        raise CompileError(f"{filename}: unterminated string in inline table", lineno, 1)
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_value(raw: str, filename: str, lineno: int):
    raw = raw.strip()
    if raw.startswith("{") and raw.endswith("}"):
        inner = raw[1:-1].strip()
        table: dict[str, str] = {}
        if not inner:
            return table
        for entry in _split_top_commas(inner, filename, lineno):
            if "=" not in entry:
                raise CompileError(f"{filename}: expected key = value in inline table", lineno, 1)
            k, v = entry.split("=", 1)
            key = k.strip()
            if not _IDENT_RE.fullmatch(key):
                raise CompileError(f"{filename}: invalid key {key!r}", lineno, 1)
            if key in table:
                raise CompileError(f"{filename}: duplicate key {key!r}", lineno, 1)
            table[key] = _parse_string(v, filename, lineno)
        return table
    return _parse_string(raw, filename, lineno)


def parse_toml_subset(text: str, filename: str = MANIFEST_NAME) -> dict:
    """Parse the strict deterministic TOML subset used by Crust.toml and Crust.lock."""
    root: dict = {}
    current: dict = root
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        try:
            line = _strip_comment(raw_line)
        except ValueError as exc:
            raise CompileError(f"{filename}: {exc}", lineno, 1) from None
        if not line:
            continue
        if line.startswith("[[") and line.endswith("]]"):
            sec = line[2:-2].strip()
            if not _IDENT_RE.fullmatch(sec):
                raise CompileError(f"{filename}: invalid array table {sec!r}", lineno, 1)
            existing = root.get(sec)
            if existing is None:
                arr: list[dict] = []
                root[sec] = arr
            elif isinstance(existing, list):
                arr = existing
            else:
                raise CompileError(f"{filename}: {sec!r} conflicts with existing key", lineno, 1)
            current = {}
            arr.append(current)
            continue
        if line.startswith("[") and line.endswith("]"):
            sec = line[1:-1].strip()
            if not _IDENT_RE.fullmatch(sec):
                raise CompileError(f"{filename}: invalid section {sec!r}", lineno, 1)
            if sec in root:
                raise CompileError(f"{filename}: duplicate section [{sec}]", lineno, 1)
            current = {}
            root[sec] = current
            continue
        if "=" not in line:
            raise CompileError(f"{filename}: expected key = value, found {line!r}", lineno, 1)
        k, v = line.split("=", 1)
        key = k.strip()
        if not _IDENT_RE.fullmatch(key):
            raise CompileError(f"{filename}: invalid key {key!r}", lineno, 1)
        if key in current:
            raise CompileError(f"{filename}: duplicate key {key!r}", lineno, 1)
        current[key] = _parse_value(v, filename, lineno)
    return root


def _validate_pkg_name(name: str, where: str) -> None:
    if not isinstance(name, str) or not _IDENT_RE.fullmatch(name) or name in KEYWORDS or name in ("std", "self"):
        raise CompileError(f"{where}: invalid package name {name!r}")
    if name.startswith("__mod__"):
        raise CompileError(f"{where}: package names starting with '__mod__' are reserved")


def load_manifest(manifest_path: Path) -> PackageManifest:
    """Load and validate a Crust.toml file."""
    manifest_path = manifest_path.resolve()
    if not manifest_path.is_file():
        raise CompileError(f"package manifest not found: {manifest_path}")
    try:
        raw = manifest_path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise CompileError(f"cannot read {manifest_path}: {exc}") from None
    label = str(manifest_path.name)
    data = parse_toml_subset(text, label)
    extra_top = set(data) - {"package", "dependencies"}
    if extra_top:
        raise CompileError(f"{label}: unknown section(s): {', '.join(sorted(extra_top))}")
    pkg = data.get("package")
    if not isinstance(pkg, dict):
        raise CompileError(f"{label}: missing required [package] section")
    extra_pkg = set(pkg) - {"name", "version", "edition", "entry"}
    if extra_pkg:
        raise CompileError(f"{label}: unknown [package] key(s): {', '.join(sorted(extra_pkg))}")
    name = pkg.get("name")
    version = pkg.get("version")
    edition = pkg.get("edition", "2026")
    _validate_pkg_name(name, label)
    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        raise CompileError(f"{label}: invalid package version {version!r} (expected MAJOR.MINOR.PATCH)")
    if edition not in SUPPORTED_EDITIONS:
        raise CompileError(f"{label}: unsupported edition {edition!r} (expected one of {SUPPORTED_EDITIONS})")

    pkg_root = manifest_path.parent.resolve()
    entry_rel = pkg.get("entry")
    if entry_rel is None:
        if (pkg_root / "src" / "main.crust").is_file():
            entry_rel = "src/main.crust"
        elif (pkg_root / "src" / "lib.crust").is_file():
            entry_rel = "src/lib.crust"
        else:
            raise CompileError(f"{label}: set entry = \"src/main.crust\" or create src/main.crust")
    if not isinstance(entry_rel, str) or not entry_rel.endswith(".crust"):
        raise CompileError(f"{label}: entry must be a relative .crust path, found {entry_rel!r}")
    entry_path = (pkg_root / entry_rel).resolve()
    try:
        norm_rel = entry_path.relative_to(pkg_root).as_posix()
    except ValueError:
        raise CompileError(f"{label}: entry {entry_rel!r} escapes package root") from None
    if not entry_path.is_file():
        raise CompileError(f"{label}: entry file {norm_rel!r} does not exist")

    deps_raw = data.get("dependencies", {})
    if not isinstance(deps_raw, dict):
        raise CompileError(f"{label}: [dependencies] must be a table")
    deps: dict[str, Path] = {}
    for dep_name, spec in sorted(deps_raw.items()):
        _validate_pkg_name(dep_name, f"{label} [dependencies]")
        if dep_name == name:
            raise CompileError(f"{label}: package {name!r} cannot depend on itself")
        if isinstance(spec, str):
            rel_dep = spec
        elif isinstance(spec, dict):
            extra_dep = set(spec) - {"path"}
            if extra_dep or "path" not in spec:
                raise CompileError(f"{label}: dependency {dep_name!r} must specify {{ path = \"...\" }}")
            rel_dep = spec["path"]
        else:
            raise CompileError(f"{label}: invalid dependency specification for {dep_name!r}")
        if not rel_dep or Path(rel_dep).is_absolute():
            raise CompileError(f"{label}: dependency {dep_name!r} path must be relative")
        dep_dir = (pkg_root / rel_dep).resolve()
        if not dep_dir.is_dir():
            raise CompileError(f"{label}: dependency {dep_name!r} directory not found: {rel_dep}")
        deps[dep_name] = dep_dir

    return PackageManifest(
        root=pkg_root,
        manifest_path=manifest_path,
        name=name,
        version=version,
        edition=edition,
        entry=entry_path,
        entry_rel=norm_rel,
        dependencies=deps,
        manifest_sha256=canonical_lf_sha256(raw),
    )


def find_package_manifest(source_path: Path | str | None) -> PackageManifest | None:
    """Locate Crust.toml for a package directory or a source file inside a package."""
    if source_path is None:
        return None
    p = Path(source_path).resolve()
    if p.is_dir():
        candidate = p / MANIFEST_NAME
        return load_manifest(candidate) if candidate.is_file() else None
    parent = p.parent
    for folder in (parent, parent.parent):
        candidate = folder / MANIFEST_NAME
        if candidate.is_file():
            manifest = load_manifest(candidate)
            try:
                p.relative_to(manifest.root)
                return manifest
            except ValueError:
                return None
    return None


def _escape_toml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def sort_module_records(modules: list[dict]) -> list[dict]:
    return sorted(modules, key=lambda m: (_KIND_ORDER.get(m["kind"], 9), m["module"]))


def format_lockfile(manifest: PackageManifest, modules: list[dict]) -> str:
    """Render deterministic Crust.lock contents for a package and its resolved modules."""
    lines = [
        "# Generated by `crust lock`. Commit this file for reproducible multi-module builds.",
        f'schema = "{LOCK_SCHEMA}"',
        "",
        "[package]",
        f'name = "{_escape_toml(manifest.name)}"',
        f'version = "{_escape_toml(manifest.version)}"',
        f'edition = "{_escape_toml(manifest.edition)}"',
        f'entry = "{_escape_toml(manifest.entry_rel)}"',
        f'entry_sha256 = "{file_lf_sha256(manifest.entry)}"',
        f'manifest_sha256 = "{manifest.manifest_sha256}"',
    ]
    for mod in sort_module_records(modules):
        lines.extend([
            "",
            "[[module]]",
            f'module = "{_escape_toml(mod["module"])}"',
            f'kind = "{_escape_toml(mod["kind"])}"',
            f'package = "{_escape_toml(mod["package"])}"',
            f'path = "{_escape_toml(mod["path"])}"',
            f'sha256 = "{_escape_toml(mod["sha256"])}"',
        ])
    return "\n".join(lines) + "\n"


def read_lockfile(lock_path: Path) -> dict:
    try:
        raw = lock_path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise CompileError(f"cannot read {lock_path}: {exc}") from None
    data = parse_toml_subset(text, LOCK_NAME)
    if data.get("schema") != LOCK_SCHEMA:
        raise CompileError(f"{LOCK_NAME}: expected schema = {LOCK_SCHEMA!r}")
    extra = set(data) - {"schema", "package", "module"}
    if extra:
        raise CompileError(f"{LOCK_NAME}: unknown top-level key(s): {', '.join(sorted(extra))}")
    pkg = data.get("package")
    if not isinstance(pkg, dict):
        raise CompileError(f"{LOCK_NAME}: missing [package] section")
    mods = data.get("module", [])
    if not isinstance(mods, list):
        raise CompileError(f"{LOCK_NAME}: [[module]] must be an array of tables")
    for row in mods:
        if not isinstance(row, dict) or set(row) != {"module", "kind", "package", "path", "sha256"}:
            raise CompileError(f"{LOCK_NAME}: malformed [[module]] entry")
        if not _SHA256_RE.fullmatch(row["sha256"]):
            raise CompileError(f"{LOCK_NAME}: invalid sha256 for module {row['module']!r}")
    return {"data": data, "sha256": canonical_lf_sha256(raw)}


def verify_lockfile(
    manifest: PackageManifest,
    modules: list[dict],
    *,
    require_present: bool = False,
    check_entry_sha: bool = False,
) -> str | None:
    """Verify Crust.lock against resolved modules if present (or always if require_present).

    Note: ``check_entry_sha`` is enforced by ``crust lock --check``. During interactive
    editing of the root entry file (or negative-variant runs sharing a package's module
    graph), imported module digests and Crust.toml are strictly enforced while entry edits
    stay ergonomic; ``crust lock`` refreshes ``entry_sha256``.
    """
    lock_path = manifest.root / LOCK_NAME
    if not lock_path.is_file():
        if require_present:
            raise CompileError(f"{LOCK_NAME} is missing in {manifest.root}; run 'crust lock'")
        return None
    parsed = read_lockfile(lock_path)
    data = parsed["data"]
    pkg = data["package"]
    for key, actual in (
        ("name", manifest.name),
        ("version", manifest.version),
        ("edition", manifest.edition),
        ("entry", manifest.entry_rel),
        ("manifest_sha256", manifest.manifest_sha256),
    ):
        if pkg.get(key) != actual:
            raise CompileError(
                f"{LOCK_NAME} out of date for [package].{key} "
                f"(locked {pkg.get(key)!r}, current {actual!r}); run 'crust lock'"
            )
    if check_entry_sha:
        entry_sha = file_lf_sha256(manifest.entry)
        if pkg.get("entry_sha256") != entry_sha:
            raise CompileError(
                f"{LOCK_NAME} out of date for entry {manifest.entry_rel!r} "
                f"(locked {pkg.get('entry_sha256')}, current {entry_sha}); run 'crust lock'"
            )
    locked = {(m["module"], m["kind"]): m for m in data.get("module", [])}
    current = {(m["module"], m["kind"]): m for m in sort_module_records(modules)}
    for key, mod in current.items():
        if key not in locked:
            raise CompileError(
                f"{LOCK_NAME} does not record imported module {mod['module']!r}; run 'crust lock'"
            )
        row = locked[key]
        if row["sha256"] != mod["sha256"] or row["package"] != mod["package"] or row["path"] != mod["path"]:
            raise CompileError(
                f"{LOCK_NAME} hash mismatch for module {mod['module']!r} "
                f"(locked {row['sha256'][:12]}…, current {mod['sha256'][:12]}…); run 'crust lock'"
            )
    extra = sorted(m["module"] for k, m in locked.items() if k not in current)
    if extra and check_entry_sha:
        raise CompileError(
            f"{LOCK_NAME} lists unused module(s): {', '.join(extra)}; run 'crust lock'"
        )
    return parsed["sha256"]


def write_lockfile(manifest: PackageManifest, modules: list[dict]) -> tuple[Path, str]:
    content = format_lockfile(manifest, modules)
    lock_path = manifest.root / LOCK_NAME
    lock_path.write_bytes(content.encode("utf-8"))
    return lock_path, canonical_lf_sha256(content.encode("utf-8"))
