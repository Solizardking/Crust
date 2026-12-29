#!/usr/bin/env bash
# Offline; no wallet, RPC, deployment, or installation.
set -euo pipefail
if [ "$#" -ne 3 ]; then
    echo "usage: bash native/check_anton_certificate.sh SOURCE ELF NEW_OUTPUT_DIR" >&2
    exit 2
fi
lean_bin="${CRUST_LEAN:-$(command -v lean || true)}"
if [ -z "$lean_bin" ]; then
    echo "Lean unavailable; no kernel verdict produced." >&2
    exit 3
fi
umask 077
python3 -m native.certify_anton --source "$1" --elf "$2" --out "$3"
out="$(cd "$3" && pwd -P)"
cp native/AntonTrade.lean native/AntonByteModel.lean "$out/"
if [ -f lean-toolchain ]; then cp lean-toolchain "$out/"; fi
(
    cd "$out"
    "$lean_bin" --version | tee checker-version.txt
    if ! grep -Eq 'Lean \(version 4\.36\.0([, )]|$)' checker-version.txt; then
        echo "Expected pinned Lean 4.36.0" >&2
        exit 3
    fi
    export LEAN_PATH="$out"
    "$lean_bin" -o AntonTrade.olean AntonTrade.lean 2>&1 | tee transition.log
    "$lean_bin" -o AntonByteModel.olean AntonByteModel.lean 2>&1 | tee byte-model.log
    "$lean_bin" ConcreteAnton.lean 2>&1 | tee artifact.log
    python3 - <<'PY'
import hashlib, json, re
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

request = json.loads(Path("byte-request.json").read_text())
if digest("ConcreteAnton.lean") != request["lean_source_sha256"]:
    raise SystemExit("Generated theorem source changed")
names = ("transition.log", "byte-model.log", "artifact.log")
allowed = {"propext", "Classical.choice", "Quot.sound"}
expected = ("Crust.AntonTrade.transition",
            "Crust.AntonByteModel.execute_accepts_iff",
            "Crust.AntonByteModel.wrong_account_count",
            "Crust.AntonByteModel.wrong_payload_length",
            "Crust.ConcreteAnton.exact_bytes",
            "Crust.ConcreteAnton.artifact_accepts_iff")
seen = set()
for name in names:
    content = Path(name).read_text()
    if "sorryAx" in content or re.search(r"declaration uses .sorry.", content):
        raise SystemExit("Sorry dependency; refusing kernel evidence")
    for match in re.finditer(r"'([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", content):
        theorem, axioms = match.groups()
        seen.add(theorem)
        if axioms and not {x.strip() for x in axioms.split(",")} <= allowed:
            raise SystemExit(f"Unexpected axioms in {theorem}")
if not set(expected) <= seen:
    raise SystemExit("Expected axiom reports missing; refusing kernel evidence")
record = {
    "schema": "crust/anton-byte-model-check/v1",
    "status": "exact_elf_decoded_word_model_kernel_checked",
    "source_sha256": request["source_sha256"],
    "elf_sha256": request["elf_sha256"],
    "checker_version": Path("checker-version.txt").read_text().strip(),
    "request_sha256": digest("byte-request.json"),
    "artifact_sha256": {name: digest(name) for name in (
        "AntonTrade.lean", "AntonByteModel.lean", "ConcreteAnton.lean", *names)},
    "scope": "fixed-layout exact ELF and instruction semantics over accessible decoded words; not loader, memory, full compiler, vault or authorization correctness",
    "kernel_checked": True, "runtime_replayed_by_this_script": False,
    "deployed": False, "vault_implemented": False,
}
with open("kernel-evidence.json", "x", encoding="utf-8") as f:
    json.dump(record, f, indent=2, sort_keys=True)
    f.write("\n")
print(json.dumps(record, indent=2, sort_keys=True))
PY
)
