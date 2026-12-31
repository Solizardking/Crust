"""Explicitly scoped wrapper around the existing isolated reference capture.

Only for an instrumented Agave build in an authorized private lab.
No official archive is represented as the modified binary's provenance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from direct_clock import PIN, BANK_BLOB, extract

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--release",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--validator-sha256",required=True)
    p.add_argument("--ledger-tool-sha256",required=True)
    p.add_argument("--instrumented-bank",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        raise SystemExit("output must be new")
    from research.cv_state_01 import capture
    wanted={"solana-test-validator":a.validator_sha256,
            "agave-ledger-tool":a.ledger_tool_sha256}
    if any(len(h)!=64 or digest(a.release/"bin"/name)!=h for name,h in wanted.items()):
        raise SystemExit("binary identity mismatch")
    if PIN not in (a.release/"version.yml").read_text():
        raise SystemExit("reference commit mismatch")
    if "CRUST_DIRECT_FOOTER_CLOCK" not in a.instrumented_bank.read_text():
        raise SystemExit("instrumentation marker missing")
    if wanted["solana-test-validator"] == capture.BINARIES["solana-test-validator"]:
        raise SystemExit("unmodified release cannot establish direct clock")
    capture.BINARIES = wanted
    sys.argv=[sys.argv[0],"--release",str(a.release),"--output",str(a.output)]
    capture.main()
    m=a.output/"manifest.json"
    data=json.loads(m.read_text())
    ref=data["reference"]
    ref.pop("archive",None)
    ref.pop("archive_sha256",None)
    ref["release"]="Agave 4.5.2 instrumented local build (not official binary)"
    ref["instrumentation"]={"base_commit":PIN,"base_bank_git_blob":BANK_BLOB,
                            "instrumented_bank_sha256":digest(a.instrumented_bank),
                            "build_provenance_attested":False}
    m.write_text(json.dumps(data,indent=1)+"\n")
    # Fail explicitly if the runtime did not emit every required timestamp.
    extract((a.output/"validator.log").read_text(),data["chain"]["first_slot"],data["chain"]["last_slot"])

if __name__ == "__main__": main()
