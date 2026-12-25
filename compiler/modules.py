"""Deterministic module resolver and static linker for Crust v0.1 (`use`).

Resolves `use std::...`, local multi-file modules (`src/<mod>.crust` or sibling
`<mod>.crust`), and declared package `[dependencies]` from `Crust.toml`, with:
  * isolated per-module type checking,
  * cycle detection with full import chains,
  * strict directory confinement (no `..` escape, no filesystem reads in memory mode),
  * qualified calls (`math::clamp(...)`) and direct/aliased/glob item imports,
  * collision-free internal symbol linking + dead-function tree-shaking,
  * SHA-256 provenance records for proof receipts and `Crust.lock`.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
import sys

from . import ast_nodes as A
from .errors import CompileError
from .lexer import KEYWORDS
from .packages import (
    PackageManifest,
    canonical_lf_sha256,
    find_package_manifest,
    load_manifest,
    sort_module_records,
    verify_lockfile,
)
from .parser import parse_source
from .typecheck import BUILTIN_FNS, _FnChecker


def stdlib_dir() -> Path:
    """Locate bundled Crust stdlib in source checkouts and PyInstaller builds."""
    here = Path(__file__).resolve().parent.parent / "stdlib"
    if here.is_dir():
        return here
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen and (Path(frozen) / "stdlib").is_dir():
        return Path(frozen) / "stdlib"
    return here


def _mangle(module_id: str, fn_name: str) -> str:
    safe_mod = module_id.replace("::", "__")
    return f"__mod__{safe_mod}__{fn_name}"


@dataclass
class LoadedModule:
    module_id: str               # canonical ID, e.g. "std::math", "risk", "shared_fees::tiers"
    kind: str                    # "std" | "local" | "dep"
    package: str                 # "std", root package name, or dependency name
    file_path: Path
    display_path: str            # stable portable path for receipts & Crust.lock
    sha256: str
    exports: dict[str, str]      # public_fn_name -> canonical mangled name
    functions: dict[str, A.FnDecl]  # canonical mangled name -> linked FnDecl (including transitive)


@dataclass(frozen=True)
class ModuleTarget:
    module_id: str
    kind: str
    package: str
    file_path: Path
    display_path: str
    pkg_context: PackageManifest | None


class _Resolver:
    def __init__(self, source_path: Path | None, manifest: PackageManifest | None):
        self.root_source = source_path.resolve() if source_path is not None and source_path.is_file() else None
        self.root_dir = (
            source_path.resolve()
            if source_path is not None and source_path.is_dir()
            else (self.root_source.parent if self.root_source is not None else None)
        )
        self.root_manifest = manifest
        self.std_dir = stdlib_dir().resolve()
        self.cache: dict[str, LoadedModule] = {}
        self.visiting: list[str] = []

    def _locate(
        self,
        segments: tuple[str, ...],
        cur_pkg: PackageManifest | None,
        cur_dir: Path | None,
        is_dep_context: bool = False,
    ) -> ModuleTarget | None:
        if not segments:
            return None
        if segments[0] == "std":
            if len(segments) < 2:
                return None
            candidate = self.std_dir.joinpath(*segments[1:]).with_suffix(".crust").resolve()
            try:
                rel = candidate.relative_to(self.std_dir).as_posix()
            except ValueError:
                return None
            if not candidate.is_file():
                return None
            return ModuleTarget(
                module_id="::".join(segments),
                kind="std",
                package="std",
                file_path=candidate,
                display_path=f"stdlib/{rel}",
                pkg_context=None,
            )

        # Dependency import declared in the active package's Crust.toml.
        if cur_pkg is not None and segments[0] in cur_pkg.dependencies:
            dep_name = segments[0]
            dep_root = cur_pkg.dependencies[dep_name].resolve()
            dep_manifest_path = dep_root / "Crust.toml"
            dep_pkg = load_manifest(dep_manifest_path) if dep_manifest_path.is_file() else None
            if len(segments) == 1:
                if dep_pkg is not None:
                    candidate = dep_pkg.entry
                else:
                    candidate = (dep_root / "src" / "lib.crust").resolve()
            else:
                src_base = (dep_root / "src") if (dep_root / "src").is_dir() else dep_root
                candidate = src_base.joinpath(*segments[1:]).with_suffix(".crust").resolve()
            try:
                candidate.relative_to(dep_root)
            except ValueError:
                return None
            if not candidate.is_file():
                return None
            if self.root_manifest is not None:
                try:
                    disp = candidate.relative_to(self.root_manifest.root).as_posix()
                except ValueError:
                    disp = f"{dep_name}/" + candidate.relative_to(dep_root).as_posix()
            else:
                disp = f"{dep_name}/" + candidate.relative_to(dep_root).as_posix()
            return ModuleTarget(
                module_id="::".join(segments),
                kind="dep",
                package=dep_name,
                file_path=candidate,
                display_path=disp,
                pkg_context=dep_pkg,
            )

        # Explicit crate:: imports use the package-local namespace.
        if segments[0] == "crate":
            segments = segments[1:]
            if not segments:
                return None
        # Local module import within current package or standalone directory.
        if cur_dir is None and cur_pkg is None:
            return None
        if cur_pkg is not None:
            confine = cur_pkg.root
            base = (cur_pkg.root / "src") if (cur_pkg.root / "src").is_dir() else cur_pkg.root
            candidate = base.joinpath(*segments).with_suffix(".crust").resolve()
            if not candidate.is_file() and cur_dir is not None:
                alt = cur_dir.joinpath(*segments).with_suffix(".crust").resolve()
                if alt.is_file():
                    candidate = alt
            pkg_name = cur_pkg.name
            kind = "dep" if is_dep_context else "local"
            mod_id = f"{pkg_name}::{'::'.join(segments)}" if is_dep_context else "::".join(segments)
        else:
            confine = self.root_dir
            candidate = cur_dir.joinpath(*segments).with_suffix(".crust").resolve()
            pkg_name = "local"
            kind = "local"
            mod_id = "::".join(segments)
        try:
            rel = candidate.relative_to(confine).as_posix()
        except ValueError:
            return None
        if not candidate.is_file():
            return None
        if self.root_source is not None and candidate == self.root_source:
            raise CompileError(f"module {'::'.join(segments)!r} cannot import the entry file itself")
        disp = f"{pkg_name}/{rel}" if is_dep_context else rel
        return ModuleTarget(
            module_id=mod_id,
            kind=kind,
            package=pkg_name,
            file_path=candidate,
            display_path=disp,
            pkg_context=cur_pkg,
        )

    def load_target(self, target: ModuleTarget, ref_node: A.Node | None = None) -> LoadedModule:
        if target.module_id in self.visiting:
            cycle = " -> ".join([*self.visiting, target.module_id])
            raise CompileError(
                f"circular module import: {cycle}",
                getattr(ref_node, "line", None),
                getattr(ref_node, "col", None),
            )
        if target.module_id in self.cache:
            return self.cache[target.module_id]

        self.visiting.append(target.module_id)
        try:
            try:
                raw = target.file_path.read_bytes()
                text = raw.decode("utf-8")
            except (OSError, UnicodeError) as exc:
                raise CompileError(f"cannot read module {target.module_id!r}: {exc}") from None

            try:
                ast_mod = parse_source(text)
            except CompileError as exc:
                raise CompileError(
                    f"in module {target.module_id!r}: {exc.message}",
                    exc.line,
                    exc.col,
                ) from None

            uses: list[A.UseDecl] = []
            local_fns: dict[str, A.FnDecl] = {}
            for item in ast_mod.items:
                if isinstance(item, A.UseDecl):
                    uses.append(item)
                elif isinstance(item, A.FnDecl):
                    if item.name in local_fns or item.name in BUILTIN_FNS:
                        raise CompileError(
                            f"in module {target.module_id!r}: duplicate function {item.name!r}",
                            item.line,
                            item.col,
                        )
                    local_fns[item.name] = item
                else:
                    raise CompileError(
                        f"in module {target.module_id!r}: imported modules may only contain 'use' and 'fn' declarations",
                        item.line,
                        item.col,
                    )

            is_dep = target.kind == "dep"
            direct_map, ns_map, pool_fns = self._bind_uses(
                uses,
                local_names=set(local_fns),
                cur_pkg=target.pkg_context,
                cur_dir=target.file_path.parent,
                is_dep_context=is_dep,
                where=f"in module {target.module_id!r}: ",
            )

            exports = {fname: _mangle(target.module_id, fname) for fname in local_fns}
            call_table = {**direct_map, **exports}

            # First typecheck the module cleanly in its own scope, then mangle for global linking.
            signatures: dict[str, tuple[list[str], str]] = {}
            for alias, mangled in direct_map.items():
                f = pool_fns[mangled]
                signatures[alias] = ([t for _, t in f.params], f.ret_type)
            for fname, f in local_fns.items():
                signatures[fname] = ([t for _, t in f.params], f.ret_type)

            # Rewrite qualified calls to temporary unambiguous names for type-checking & linking.
            linked_local_fns: dict[str, A.FnDecl] = {}
            for fname, fn_decl in local_fns.items():
                fn_copy = copy.deepcopy(fn_decl)
                self._rewrite_node_calls(
                    fn_copy.body,
                    call_table=call_table,
                    ns_map=ns_map,
                    where=f"in module {target.module_id!r}: ",
                )
                linked_local_fns[exports[fname]] = A.FnDecl(
                    name=exports[fname],
                    params=list(fn_copy.params),
                    ret_type=fn_copy.ret_type,
                    body=fn_copy.body,
                    line=fn_copy.line,
                    col=fn_copy.col,
                )

            all_fns = {**pool_fns, **linked_local_fns}
            mangled_sigs = {
                mname: ([t for _, t in f.params], f.ret_type)
                for mname, f in all_fns.items()
            }
            checker = _FnChecker(mangled_sigs)
            for mname, fn_linked in linked_local_fns.items():
                try:
                    checker.check_fn(fn_linked)
                except CompileError as exc:
                    raise CompileError(
                        f"in module {target.module_id!r}: {exc.message}",
                        exc.line,
                        exc.col,
                    ) from None

            loaded = LoadedModule(
                module_id=target.module_id,
                kind=target.kind,
                package=target.package,
                file_path=target.file_path,
                display_path=target.display_path,
                sha256=canonical_lf_sha256(raw),
                exports=exports,
                functions=all_fns,
            )
            self.cache[target.module_id] = loaded
            return loaded
        finally:
            self.visiting.pop()

    def _bind_uses(
        self,
        uses: list[A.UseDecl],
        *,
        local_names: set[str],
        cur_pkg: PackageManifest | None,
        cur_dir: Path | None,
        is_dep_context: bool = False,
        where: str = "",
        reserved_names: set[str] | None = None,
    ) -> tuple[dict[str, str], dict[str, LoadedModule], dict[str, A.FnDecl]]:
        reserved = (reserved_names or set()) | KEYWORDS | set(BUILTIN_FNS)
        direct_map: dict[str, str] = {}
        ns_map: dict[str, LoadedModule] = {}
        full_ns_map: dict[str, LoadedModule] = {}
        pool_fns: dict[str, A.FnDecl] = {}

        def bind_fn(alias: str, mangled: str, line: int, col: int):
            if alias in reserved:
                raise CompileError(f"{where}imported name {alias!r} is a reserved word", line, col)
            if alias in local_names or alias in direct_map:
                raise CompileError(f"{where}{alias!r} is already declared or imported", line, col)
            direct_map[alias] = mangled

        def bind_ns(ns_alias: str, mod: LoadedModule, line: int, col: int, full_path: str | None = None):
            if ns_alias in reserved and ns_alias != "std":
                raise CompileError(f"{where}module alias {ns_alias!r} is a reserved word", line, col)
            if ns_alias in ns_map and ns_map[ns_alias].module_id != mod.module_id:
                raise CompileError(f"{where}module namespace {ns_alias!r} is imported twice", line, col)
            ns_map[ns_alias] = mod
            if full_path:
                full_ns_map[full_path] = mod

        def require_local_allowed(segments: tuple[str, ...], decl: A.UseDecl):
            if segments[0] != "std" and cur_dir is None and cur_pkg is None:
                raise CompileError(
                    f"{where}cannot import local module {'::'.join(segments)!r} without a file or package path "
                    "(only 'std::*' modules are available in memory)",
                    decl.line,
                    decl.col,
                )

        for decl in uses:
            if decl.kind in ("items", "glob"):
                require_local_allowed(decl.path, decl)
                target = self._locate(decl.path, cur_pkg, cur_dir, is_dep_context)
                if target is None:
                    raise CompileError(
                        f"{where}module {'::'.join(decl.path)!r} not found",
                        decl.line,
                        decl.col,
                    )
                mod = self.load_target(target, decl)
                pool_fns.update(mod.functions)
                if decl.kind == "glob":
                    raise CompileError("import functions by name; wildcard imports are not supported", decl.line, decl.col)
                else:
                    for item_name, alias, ln, cl in decl.items:
                        if item_name not in mod.exports:
                            raise CompileError(
                                f"{where}module {'::'.join(decl.path)!r} has no function {item_name!r}",
                                ln,
                                cl,
                            )
                        bind_fn(alias, mod.exports[item_name], ln, cl)
            else:
                require_local_allowed(decl.path, decl)
                as_mod = self._locate(decl.path, cur_pkg, cur_dir, is_dep_context)
                parent_target = (
                    self._locate(decl.path[:-1], cur_pkg, cur_dir, is_dep_context)
                    if len(decl.path) >= 2
                    else None
                )
                parent_mod = self.load_target(parent_target, decl) if parent_target is not None else None
                item_exists = parent_mod is not None and decl.path[-1] in parent_mod.exports

                if as_mod is not None and item_exists:
                    raise CompileError(
                        f"{where}ambiguous import {'::'.join(decl.path)!r}: both module and function exist; "
                        f"write 'use {'::'.join(decl.path[:-1])}::{{{decl.path[-1]}}};' for the function",
                        decl.line,
                        decl.col,
                    )
                if as_mod is not None:
                    mod = self.load_target(as_mod, decl)
                    pool_fns.update(mod.functions)
                    ns_alias = decl.alias or decl.path[-1]
                    bind_ns(
                        ns_alias,
                        mod,
                        decl.line,
                        decl.col,
                        full_path=None if decl.alias else "::".join(decl.path),
                    )
                elif parent_mod is not None:
                    item_name = decl.path[-1]
                    if item_name not in parent_mod.exports:
                        raise CompileError(
                            f"{where}module {'::'.join(decl.path[:-1])!r} has no function {item_name!r}",
                            decl.line,
                            decl.col,
                        )
                    pool_fns.update(parent_mod.functions)
                    bind_fn(decl.alias or item_name, parent_mod.exports[item_name], decl.line, decl.col)
                else:
                    raise CompileError(
                        f"{where}module {'::'.join(decl.path)!r} not found",
                        decl.line,
                        decl.col,
                    )

        for full_key, mod in full_ns_map.items():
            ns_map.setdefault(full_key, mod)
        return direct_map, ns_map, pool_fns

    def _rewrite_node_calls(
        self,
        node,
        *,
        call_table: dict[str, str],
        ns_map: dict[str, LoadedModule],
        where: str = "",
    ) -> None:
        if isinstance(node, A.Call):
            for arg in node.args:
                self._rewrite_node_calls(arg, call_table=call_table, ns_map=ns_map, where=where)
            if "::" in node.name:
                ns_part, fn_part = node.name.rsplit("::", 1)
                if ns_part not in ns_map:
                    raise CompileError(
                        f"{where}module {ns_part!r} is not imported; add 'use ...;'",
                        node.line,
                        node.col,
                    )
                mod = ns_map[ns_part]
                if fn_part not in mod.exports:
                    raise CompileError(
                        f"{where}module {mod.module_id!r} has no function {fn_part!r}",
                        node.line,
                        node.col,
                    )
                node.name = mod.exports[fn_part]
            elif node.name in call_table:
                node.name = call_table[node.name]
            return
        if isinstance(node, A.Node):
            for val in vars(node).values():
                self._rewrite_node_calls(val, call_table=call_table, ns_map=ns_map, where=where)
        elif isinstance(node, (list, tuple)):
            for item in node:
                self._rewrite_node_calls(item, call_table=call_table, ns_map=ns_map, where=where)

    def module_records(self) -> list[dict]:
        return sort_module_records([
            {
                "module": mod.module_id,
                "kind": mod.kind,
                "package": mod.package,
                "path": mod.display_path,
                "sha256": mod.sha256,
            }
            for mod in self.cache.values()
        ])


def _collect_called(node, out: set[str]) -> None:
    if isinstance(node, A.Call):
        out.add(node.name)
        for arg in node.args:
            _collect_called(arg, out)
        return
    if isinstance(node, A.Node):
        for val in vars(node).values():
            _collect_called(val, out)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _collect_called(item, out)


def _tree_shake(roots: list, pool_fns: dict[str, A.FnDecl]) -> list[A.FnDecl]:
    seeds: set[str] = set()
    for root in roots:
        _collect_called(root, seeds)
    queue = sorted(s for s in seeds if s in pool_fns)
    visited: set[str] = set()
    ordered: list[str] = []

    def dfs(name: str):
        if name in visited or name not in pool_fns:
            return
        visited.add(name)
        deps: set[str] = set()
        _collect_called(pool_fns[name].body, deps)
        for dep in sorted(d for d in deps if d in pool_fns):
            dfs(dep)
        ordered.append(name)

    for item in queue:
        dfs(item)
    return [copy.deepcopy(pool_fns[name]) for name in ordered]


def resolve_program_imports(
    program,
    source_path: Path | str | None = None,
    reserved_names: set[str] | None = None,
    *,
    verify_lock: bool = True,
) -> None:
    """Resolve `use` imports on a `Program`, link reachable functions, and verify `Crust.lock`."""
    path_obj = Path(source_path).resolve() if source_path is not None else None
    manifest = find_package_manifest(path_obj)
    resolver = _Resolver(path_obj, manifest)

    uses = list(getattr(program, "uses", ()))
    cur_dir = (
        path_obj
        if path_obj is not None and path_obj.is_dir()
        else (path_obj.parent if path_obj is not None else None)
    )
    direct_map, ns_map, pool_fns = resolver._bind_uses(
        uses,
        local_names=set(program.functions),
        cur_pkg=manifest,
        cur_dir=cur_dir,
        reserved_names=reserved_names,
    )

    roots = [
        *program.functions.values(),
        *(rule.expr for acc in program.accounts.values() for rule in acc.rules),
        *(ins.body for ins in program.instructions),
        *(rule.expr for ins in program.instructions for rule in ins.ensures),
    ]
    for root in roots:
        resolver._rewrite_node_calls(root, call_table=direct_map, ns_map=ns_map)

    for fn_decl in _tree_shake(roots, pool_fns):
        program.functions[fn_decl.name] = fn_decl

    records = resolver.module_records()
    program.modules = tuple(records)
    if manifest is not None:
        lock_sha = verify_lockfile(manifest, records) if verify_lock else None
        pkg_meta = {
            "name": manifest.name,
            "version": manifest.version,
            "edition": manifest.edition,
            "manifest_sha256": manifest.manifest_sha256,
        }
        if lock_sha is not None:
            pkg_meta["lock_sha256"] = lock_sha
        program.package = pkg_meta


def resolve_module_imports(
    module: A.Module,
    source_path: Path | str | None = None,
    *,
    verify_lock: bool = True,
) -> list[dict]:
    """Resolve `use` imports on a standalone `A.Module` (for `compiler check|compile` and `interp`)."""
    uses = [item for item in module.items if isinstance(item, A.UseDecl)]
    other_items = [item for item in module.items if not isinstance(item, A.UseDecl)]
    local_fns = {item.name for item in other_items if isinstance(item, A.FnDecl)}

    path_obj = Path(source_path).resolve() if source_path is not None else None
    manifest = find_package_manifest(path_obj)
    if not uses and manifest is None:
        # Still reject unimported qualified `a::b(...)` calls cleanly.
        resolver = _Resolver(path_obj, None)
        for item in other_items:
            resolver._rewrite_node_calls(item, call_table={}, ns_map={})
        return []

    resolver = _Resolver(path_obj, manifest)
    cur_dir = (
        path_obj
        if path_obj is not None and path_obj.is_dir()
        else (path_obj.parent if path_obj is not None else None)
    )
    direct_map, ns_map, pool_fns = resolver._bind_uses(
        uses,
        local_names=local_fns,
        cur_pkg=manifest,
        cur_dir=cur_dir,
    )
    for item in other_items:
        resolver._rewrite_node_calls(item, call_table=direct_map, ns_map=ns_map)

    linked_helpers = _tree_shake(other_items, pool_fns)
    module.items = [*linked_helpers, *other_items]
    records = resolver.module_records()
    if manifest is not None and verify_lock:
        verify_lockfile(manifest, records)
    return records
