"""The checks themselves. They run inside ``studio.isolated``, on files of this repository only."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# The theorems whose axioms are asked for. A file that prints them itself is not asked again.
THEOREMS = {
    "lean-once": ("Crust.Once", ("at_least", "always_increasing", "never_twice", "counting_is_needed", "keeping_is_needed",
                                 "keeping_marks_is_needed")),
    "lean-exact-canary": ("Crust.ExactCanary", ("exact_decode", "decode_exec", "instruction_result", "natural_result")),
    "lean-agent-constitution": ("CrustAgent", ("refused_unchanged", "admitted_budget", "identity_immutable",
                                               "admitted_nonce", "replay_refused", "all_steps_budget")),
}
STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def tree(*folders) -> str:
    """One hash of all Python files in these folders, by name and content."""
    lines = [f"{_sha(p.read_bytes())} {p.relative_to(ROOT).as_posix()}\n"
             for folder in folders for p in sorted((ROOT / folder).rglob("*.py")) if "__pycache__" not in p.parts]
    return _sha("".join(lines).encode())


def check(target_id: str, kind: str, lean: str | None) -> dict:
    from studio.formal_verify_mcp import TARGETS
    target = TARGETS[target_id]
    out = {"source_path": target["source_path"], "source_sha256": _sha((ROOT / target["source_path"]).read_bytes()),
           "layers": ["source_identity"]}
    return _lean(target_id, target, lean, out) if kind == "lean_kernel" else _elf(target, kind, out)


def _emit(source: str, target: str) -> bytes:
    from importlib import import_module
    module, name = {"sbpf-hello": ("sbpf_hello", "compile_hello"), "sbpf-counter": ("sbpf_counter", "compile_counter"),
                    "sbpf-canary": ("sbpf_canary", "compile_sbpf"), "sbpf-finance": ("sbpf_finance", "compile_finance")}[target]
    return getattr(import_module("compiler." + module), name)(source)


def _elf(target: dict, kind: str, out: dict) -> dict:
    from studio.formal_verify_mcp import _lookup_recorded_elf
    source = (ROOT / target["source_path"]).read_text(encoding="utf-8")
    elf, again = (_emit(source, target["compile_target"]) for _ in range(2))
    recorded = _lookup_recorded_elf(target)["record"]
    out.update(elf_sha256=_sha(elf), elf_bytes=len(elf), recorded_elf_sha256=recorded["elf_sha256"],
               compiler_sha256=tree("compiler"))
    if elf != again or out["elf_sha256"] != recorded["elf_sha256"]:
        return dict(out, state="disproved", reason="The fresh build is not the recorded program.")
    out["layers"].append("elf_correspondence")
    if kind == "elf_abi_check":
        return dict(out, state="verified_scoped", reason="Two fresh builds gave the recorded bytes. No property was proved.")
    try:
        import z3
        from verify.programs import prove
    except ImportError:
        return dict(out, state="unavailable", reason="The Z3 solver is not installed here.")
    row = prove(target["program_name"], elf)
    row.pop("seconds", None)
    out.update(proof=row, solver=f"z3 {z3.get_version_string()}", checker_sha256=tree("verify"))
    if row["status"] != "proved":                           # the checker gives up for other reasons than a false claim
        return dict(out, state="unavailable", reason="The checker did not prove the claim. That does not disprove it.")
    out["layers"].append("elf_proof")
    return dict(out, state="verified_scoped", reason="The recorded bytes were built and proved again under the checker's model.")


def _lean(target_id: str, target: dict, lean: str | None, out: dict) -> dict:
    if not lean:
        return dict(out, state="unavailable", reason="Lean is not installed here.")
    space, names = THEOREMS[target_id]
    raw = (ROOT / target["source_path"]).read_bytes()
    asked = Path("/work/Asked.lean")
    asked.write_bytes(raw + "".join(f"\n#print axioms {space}.{n}" for n in names).encode() + b"\n")
    version = subprocess.run([lean + "/bin/lean", "--version"], capture_output=True, text=True).stdout.strip()
    done = subprocess.run([lean + "/bin/lean", "-j1", str(asked)], capture_output=True, text=True)
    out.update(lean=version, theorems=[f"{space}.{n}" for n in names])
    if done.returncode:
        return dict(out, state="unavailable", reason=f"Lean did not accept the file (exit {done.returncode}). That does not disprove it.")
    found = {}
    for name in out["theorems"]:
        said = re.search(re.escape(f"'{name}'") + r" (does not depend on any axioms|depends on axioms: \[(.*?)\])", done.stdout, re.S)
        if not said:
            return dict(out, state="refused", reason=f"Lean did not say which axioms {name} uses.")
        found[name] = sorted(a.strip() for a in (said[2] or "").split(",") if a.strip())
    out["axioms"] = found
    extra = sorted({a for used in found.values() for a in used} - STANDARD)
    if extra:
        return dict(out, state="refused", reason="Not only standard axioms: " + ", ".join(extra))
    out["layers"] += ["theorem_statement", "lean_kernel"]
    return dict(out, state="verified_scoped", reason="Lean accepted the named theorems. They are about the model, not about a compiled program.")
