"""Run the pinned local Lean checker on built-in models and generated obligations."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from crust import emit

ROOT = Path(__file__).resolve().parent
MODELS = ("Receipt", "Protection", "Transition", "Targets")
PIN = "leanprover/lean4:v4.36.0"
VERSION = "4.36.0"
TARGETS = {
    "solana.edgenet": ("solana", "solanaFinalized"),
    "bitcoin.fixture": ("bitcoin", "bitcoinDepth"),
    "ethereum.fixture": ("ethereum", "ethereumFinalized"),
    "zcash.fixture": ("zcash", "zcashTransparentDepth"),
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def checked_source(path):
    with path.open("rb") as stream:
        data = stream.read(4097)
    if not 1 <= len(data) <= 4096:
        raise ValueError("Expected 1–4096 source bytes.")
    return data.decode("utf-8")

def prove(source, target, lean="lean"):
    if target not in TARGETS:
        raise ValueError("Unsupported target.")
    # Validate the actual Crust policy first; never evaluate arbitrary Lean from a caller.
    policy = emit(source)
    chain, evidence = TARGETS[target]
    generated = (
        "import Targets\n" + (policy if chain == "solana" else "") +
        f"\nexample : Crust.TargetModel.shapeOK .{chain} .{evidence} := by decide\n"
    ).encode("utf-8")
    binary = shutil.which(lean)
    if binary is None:
        raise ValueError(f"Lean {VERSION} not found. Install {PIN} or pass --lean.")
    # Preserve the elan proxy name: resolving its symlink changes its behavior.
    binary = os.path.abspath(binary)
    with TemporaryDirectory(prefix="crust-lean-") as folder:
        directory = Path(folder)
        (directory/"lean-toolchain").write_text(PIN+"\n")
        env = dict(os.environ)
        for key in tuple(env):
            if key.startswith(("LEAN_", "ELAN_TOOLCHAIN")):
                env.pop(key)
        env["LEAN_PATH"] = folder
        def invoke(*args):
            proc = subprocess.run([binary,*args], cwd=directory, env=env,
                                  text=True, capture_output=True, timeout=30, check=False)
            output = proc.stdout + proc.stderr
            if proc.returncode or "declaration uses 'sorry'" in output:
                raise ValueError("Lean did not accept the model: " + output[-1500:])
            return output
        version = invoke("--version").strip()
        if not re.search(r"^Lean \(version 4\.36\.0,",version):
            raise ValueError(f"Expected Lean {VERSION}; got {version}.")
        model_hashes = {}
        for model in MODELS:
            filename = model+".lean"
            exact = (ROOT/filename).read_bytes()
            (directory/filename).write_bytes(exact)
            model_hashes[filename] = digest(exact)
            invoke("-o",model+".olean",filename)
        (directory/"Generated.lean").write_bytes(generated)
        invoke("Generated.lean")
    return {"schema":"crust/local-model-check/v1","status":"kernel_checked",
            "target":target,"scope":("solana_policy_model_and_target_shape" if chain=="solana"
                                      else "target_evidence_shape_model_only"),
            "source_bound_to_policy_obligation":chain=="solana",
            "source_sha256":digest(source.encode("utf-8")),
            "generated_lean_sha256":digest(generated),"models_sha256":model_hashes,
            "checker":version,"chain_execution_verified":False,
            "deployed_bytecode_verified":False,"chain_anchor":"none"}

def main(argv=None):
    import argparse
    import json

    parser = argparse.ArgumentParser(prog="crust-prover", description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--target", choices=tuple(TARGETS), default="solana.edgenet")
    parser.add_argument("--lean", default="lean")
    args = parser.parse_args(argv)
    try:
        report = prove(checked_source(args.source), args.target, args.lean)
    except (OSError, ValueError, NotImplementedError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"crust-prover: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
