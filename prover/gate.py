"""The prover gate: the eval/report surface (rattle-prover gate-run
pattern, Crust artifacts).

    python3 -m prover.gate

Runs the whole frozen corpus through compile -> prove -> verify with
the local Lean kernel only, checks every artifact against the frozen
manifest, and prints the scoreboard: per chain, per obligation,
proved / failed / not_attempted. Exit 0 only when the corpus is
undrifted and every obligation proved and re-verified.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from compiler.codegen_lean import canonical_json, obligations_manifest
from compiler.spec import check_spec, parse_spec_source
from prover import corpus as corpus_mod
from prover.engine import prove_spec, verify_receipt

_LOCAL_ONLY_ENV = {k: v for k, v in os.environ.items()
                   if k not in ("CRUST_PROVER_URL", "CRUST_PROVER_API_KEY",
                                "CRUST_ARISTOTLE_LIVE")}


def run_gate(corpus_dir=corpus_mod.CORPUS_DIR, out=None) -> int:
    out = out or sys.stdout
    corpus_dir = Path(corpus_dir)
    problems = corpus_mod.check_corpus(corpus_dir)
    for problem in problems:
        print(f"DRIFT: {problem}", file=out)
    manifest = corpus_mod.load_manifest(corpus_dir)
    total = proved = 0
    ok = not problems
    for entry in manifest["entries"]:
        chain = entry["chain"]
        spec_path = corpus_dir / entry["spec_path"]
        source_text = spec_path.read_text(encoding="utf-8")
        spec = check_spec(parse_spec_source(source_text))
        fresh = canonical_json(obligations_manifest(spec, source_text)) + b"\n"
        if fresh != (corpus_dir / entry["obligations_path"]).read_bytes():
            print(f"DRIFT: {chain}: recompiled obligations manifest "
                  "differs from the pinned one", file=out)
            ok = False
        receipt = prove_spec(spec_path, environ=_LOCAL_ONLY_ENV)
        pinned = (corpus_dir / entry["receipt_path"]).read_bytes()
        if canonical_json(receipt) + b"\n" != pinned:
            print(f"DRIFT: {chain}: fresh receipt differs from the "
                  "pinned expected receipt", file=out)
            ok = False
        code, _ = verify_receipt(receipt, environ=_LOCAL_ONLY_ENV)
        if code != 0:
            print(f"VERIFY: {chain}: fresh receipt failed verify "
                  f"(exit {code})", file=out)
            ok = False
        for record in receipt["obligations"]:
            total += 1
            proved += record["status"] == "proved"
            print(f"{chain:9s} {record['name']:38s} {record['status']}",
                  file=out)
        summary = receipt["summary"]
        print(f"{chain}: {summary['proved']}/{summary['total']} proved",
              file=out)
    print(f"TOTAL: {proved}/{total} proved "
          f"({'PASS' if ok and proved == total else 'FAIL'} — model-level, "
          "local kernel only)", file=out)
    return 0 if ok and proved == total else 1


def main():
    return run_gate()


if __name__ == "__main__":
    raise SystemExit(main())
