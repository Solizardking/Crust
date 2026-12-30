"""Recheck the previously proved Finance opcodes against the candidate bytes."""
import json

import z3
from compiler.sbpf_finance_full import full_image
from dispatch import candidate, sha
from verify.finance_spec import spec_for
from verify.sbpf import prove


def main():
    image, _ = candidate(full_image())
    results = []
    for opcode in (10, 14, None):
        result = prove(image, opcode, spec_for(opcode), timeout_ms=180000)
        result.pop("seconds", None)  # keep receipt deterministic across host speeds
        results.append(result)
    print(json.dumps({"schema": "crust/finance-dispatch-proof-recheck/v1",
                      "scope": "existing Finance sBPF model, canonical ABI; no timing or compiler soundness proof",
                      "elf_sha256": sha(image), "solver": z3.get_version_string(),
                      "timeout_ms_per_query": 180000, "results": results}, indent=2))
    return 0 if all(r["status"] == "proved" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
