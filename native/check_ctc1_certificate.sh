#!/usr/bin/env bash
# CTC1 transfer exact-ELF refinement certificate. Offline; no wallet, RPC,
# deployment, or installation. Takes about 10 minutes (execute_raw dominates).
#   bash native/check_ctc1_certificate.sh stdlib/token.crust CTC1.so NEW_OUTPUT_DIR
set -euo pipefail
if [ "$#" -ne 3 ]; then
    echo "usage: bash native/check_ctc1_certificate.sh SOURCE ELF NEW_OUTPUT_DIR" >&2
    exit 2
fi
lean_bin="${CRUST_LEAN:-$(command -v lean || true)}"
if [ -z "$lean_bin" ]; then
    echo "Lean unavailable; no kernel verdict produced." >&2
    exit 3
fi
umask 077
python3 -m native.certify_ctc1 --source "$1" --elf "$2" --out "$3"
out="$(cd "$3" && pwd -P)"
cp CrustToken.lean native/Ctc1ByteModel.lean native/Ctc1Refine.lean "$out/"
if [ -f lean-toolchain ]; then cp lean-toolchain "$out/"; fi
(
    cd "$out"
    "$lean_bin" --version | tee checker-version.txt
    if ! grep -Eq 'Lean \(version 4\.36\.0([, )]|$)' checker-version.txt; then
        echo "Expected pinned Lean 4.36.0" >&2
        exit 3
    fi
    export LEAN_PATH="$out"
    "$lean_bin" -o CrustToken.olean CrustToken.lean 2>&1 | tee spec.log
    "$lean_bin" -o Ctc1ByteModel.olean Ctc1ByteModel.lean 2>&1 | tee byte-model.log
    "$lean_bin" -o Ctc1Refine.olean Ctc1Refine.lean 2>&1 | tee refine.log
    "$lean_bin" ConcreteCtc1.lean 2>&1 | tee artifact.log
    python3 - <<'PY'
import hashlib, json, re
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

request = json.loads(Path("byte-request.json").read_text())
if digest("ConcreteCtc1.lean") != request["lean_source_sha256"]:
    raise SystemExit("Generated theorem source changed")
names = ("spec.log", "byte-model.log", "refine.log", "artifact.log")
allowed = {"propext", "Classical.choice", "Quot.sound"}
expected = (
    "Crust.Ctc1ByteModel.execute_raw",
    "Crust.Ctc1Refine.accesses_in_bounds", "Crust.Ctc1Refine.loads_before_stores",
    "Crust.Ctc1Refine.r1_preserved", "Crust.Ctc1Refine.jumps_to_exit",
    "Crust.Ctc1Refine.guards_iff", "Crust.Ctc1Refine.execute_spec",
    "Crust.Ctc1Refine.reject_unchanged", "Crust.Ctc1Refine.frame",
    "Crust.Ctc1Refine.conserves_u64", "Crust.Ctc1Refine.nonce_step",
    "Crust.ConcreteCtc1.exact_bytes", "Crust.ConcreteCtc1.artifact_spec")
seen = set()
for name in names:
    content = Path(name).read_text()
    if "sorryAx" in content or re.search(r"declaration uses .sorry.", content) or re.search(r"\berror\b", content):
        raise SystemExit(f"{name}: sorry or error; refusing kernel evidence")
    for match in re.finditer(r"'([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", content):
        theorem, axioms = match.groups()
        seen.add(theorem)
        if axioms and not {x.strip() for x in axioms.split(",")} <= allowed:
            raise SystemExit(f"Unexpected axioms in {theorem}")
missing = set(expected) - seen
if missing:
    raise SystemExit(f"Expected axiom reports missing: {sorted(missing)}")
record = {
    "schema": "crust/ctc1-refinement-check/v1",
    "status": "exact_elf_decoded_model_refines_spec_kernel_checked",
    "evidence_level": "E3 (scoped artifact refinement)",
    "source_sha256": request["source_sha256"],
    "elf_sha256": request["elf_sha256"],
    "checker_version": Path("checker-version.txt").read_text().strip(),
    "request_sha256": digest("byte-request.json"),
    "artifact_sha256": {name: digest(name) for name in (
        "CrustToken.lean", "Ctc1ByteModel.lean", "Ctc1Refine.lean", "ConcreteCtc1.lean", *names)},
    "obligations": ["R1 exact_bytes", "R2 accesses_in_bounds/loads_before_stores/r1_preserved/jumps_to_exit",
                    "R3 guards_iff/execute_spec", "R4 conserves_u64", "R5 nonce_step",
                    "R6 reject_unchanged", "R7 frame", "R8 conserves_u64 (u64-bounded)"],
    "trusted": ["Lean 4.36.0 kernel", "sBPF semantics of the 12 opcodes used",
                "aligned input serialization for two non-duplicate accounts",
                "ELF loader acceptance", "inputs are u64 words (WordMem)"],
    "scope": "exact 880-byte CTC1 transfer ELF over a decoded fixed-layout input region; not loader, runtime fees, duplicate accounts, CPI, PQ, or deployment",
    "kernel_checked": True, "runtime_replayed_by_this_script": False, "deployed": False,
}
with open("kernel-evidence.json", "x", encoding="utf-8") as f:
    json.dump(record, f, indent=2, sort_keys=True)
    f.write("\n")
print(json.dumps(record, indent=2, sort_keys=True))
PY
)
