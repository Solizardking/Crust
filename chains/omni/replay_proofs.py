"""Kernel-check the bundled fixture only; never send source to a prover."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from compiler.omnichain import compile_omni
from prover.engine import prove_spec, verify_receipt

ALLOWED_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
FIXTURE = Path(__file__).with_name("message.crust")


def replay(lean):
    # Explicit whitelist, not a copy of the host environment. No v2 or
    # Aristotle fallback is configured by this command.
    env = {"CRUST_LEAN": str(Path(lean).resolve()), "PATH": os.defpath}
    result = {}
    with TemporaryDirectory(prefix="crust-omni-proof-") as folder:
        dest = Path(folder)/"out"
        report = compile_omni(FIXTURE.read_text(encoding="utf-8"), dest)
        for chain in report["targets"]:
            receipt = prove_spec(dest/chain/"message.crust", environ=env)
            if "4.36.0" not in (receipt["checker"]["version"] or ""):
                raise RuntimeError("pinned Lean 4.36.0 required")
            rows = receipt["obligations"]
            for row in rows:
                if (row["status"] != "proved" or row["backend"] != "lean-local"
                        or row["axioms_source"] != "local #print axioms"
                        or not set(row["axioms"]).issubset(ALLOWED_AXIOMS)):
                    raise RuntimeError(f"{chain}/{row['name']}: no admissible kernel result")
            code, detail = verify_receipt(receipt, environ=env)
            if code:
                raise RuntimeError(f"{chain}: {detail}")
            result[chain] = [{"name": row["name"], "statement_sha256":row["statement_sha256"],
                              "axioms":row["axioms"]} for row in rows]
    return {"fidelity":"model-level", "prover":"lean-local", "network_used":False,
            "source_sha256":report["source_sha256"], "targets":report["targets"],
            "checker_version":receipt["checker"]["version"], "obligations":result}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", required=True)
    print(json.dumps(replay(p.parse_args().lean), indent=2))
