"""What Crust has on x402 payments, where it is, and what kind of evidence it is. Writes or checks `evidence.json`.

    python evidence.py --write
    python evidence.py            # exit 1 if a file changed, or if a number here is not what the file says

A hash says that a file is the same. It does not say that the file is right.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KINDS = {"model": "Lean checked theorems about a model that a person wrote. No program is meant.",
         "exact_bytes": "A solver checked these compiled bytes against written rules, with the listed assumptions.",
         "local_test": "It was run on the author's machine, with made-up accounts and no money.",
         "not_run": "Nobody has done this. Nothing may be concluded."}


def read(path):
    return json.loads((ROOT / path).read_text())


def rows():
    release, ours, gate = read("native/receipts/x402-release.json"), read("research/crust402/receipt.json"), read("research/crust402/settlement/receipt.json")
    bytes_proof, program = release["binary_proof"], {"sha256": release["binary"]["sha256"], "bytes": release["binary"]["bytes"]}
    yield dict(id="crust402-runs", kind="model", title="A whole run keeps to the permission", files=["research/crust402/Crust402.lean"], checker=ours["checker"],
               says=f"{len(ours['theorems'])} theorems: all money stays, never over the permission, one receipt for one quote, a delivery was paid, no step goes back.",
               assumes=["Names, assets and digests are numbers, and different things have different numbers", "One payer and one permission", "The time that the model is given is the right one"],
               not_covered=["Signatures", "Any program or chain", "Privacy"])
    yield dict(id="crust402-simulator", kind="local_test", title="The simulator answers like the Lean model", files=["research/crust402/crust402.py", "research/crust402/receipt.json", "research/crust402/Replay.lean"], checker=ours["checker"],
               says=f"{ours['events']:,} events in {ours['runs']} random runs, {ours['different']} different, every one of the 14 reasons to refuse seen.", assumes=["The random runs are a sample"], not_covered=["Real payments", "Real messages of a service"])
    yield dict(id="settlement-gate", kind="model", title="Hand over only what a final transfer paid", files=["research/crust402/settlement/Settlement.lean"], checker=gate["checker"],
               says=f"{len(gate['theorems'])} theorems: never over the permission, one transfer for one invoice, nothing handed over without a fitting final transfer, money not released while the transfer can still arrive.",
               assumes=["What is said about the network is true", "The ID of the one right transfer is known when the invoice is made"], not_covered=["Reading a real network", "Signatures", "What happens when the service crashes"])
    yield dict(id="settlement-gate-runs", kind="local_test", title="The gate in Python answers like Lean", files=["research/crust402/settlement/settlement.py", "research/crust402/settlement/receipt.json", "research/crust402/settlement/Replay.lean"], checker=gate["checker"],
               says=f"{gate['events']:,} events in {gate['runs']} random runs, {gate['different']} different, every one of the {len(gate['reasons']) - 1} reasons to refuse seen.", assumes=["The random runs are a sample"], not_covered=["A payment on any network"])
    yield dict(id="x402-settlement-model", kind="model", title="Escrow and exact payment, one step each", files=["native/X402Settlement.lean", "chains/demos/x402_settlement.crust", "chains/demos/receipts/x402_settlement.receipt.json"], checker="Lean 4.36.0",
               says="An escrow pays out exactly what it holds, a payment number works once, a refund only after the time limit.", assumes=["Names are numbers"], not_covered=["Signatures", "The token program", "The HTTP side"])
    yield dict(id="payment-policy-model", kind="model", title="One payment against an allowance", files=["native/PaymentPolicy.lean"], checker="Lean 4.36.0", says="A payment keeps the money and never raises the allowance, and a failed one changes nothing.", assumes=["Whoever asks says truly if it is allowed"], not_covered=["Who is paid, and for what"])
    yield dict(id="x402-release-bytes", kind="exact_bytes", title="The compiled escrow release", files=["native/receipts/x402-release.json", "chains/demos/x402_release.crust", "native/X402Release.lean"], checker=f"Lean 4.36.0 and {bytes_proof['solver']}", program=program,
               says=f"{release['rules_proof']['obligations']} rules proved, and the {program['bytes']:,} bytes follow them on all {bytes_proof['result']['paths']} paths.", assumes=bytes_proof["assumes"], not_covered=bytes_proof["not_covered"])
    runtimes = release["runtimes"]
    yield dict(id="x402-release-replay", kind="local_test", title="The same program, run", files=["native/receipts/x402-release.json"], checker=", ".join(r["runtime"] for r in runtimes), program=program,
               says=f"{sum(c['passed'] for c in runtimes[0]['cases'])} of {len(runtimes[0]['cases'])} cases in {runtimes[0]['runtime']}, with the real SPL Token program.", assumes=["The accounts were written directly, no program made them"], not_covered=release["not_implemented"])
    yield dict(id="x402-clients", kind="local_test", title="Rust and TypeScript pack the same bytes", files=["sdk/x402-settlement/abi.json", "sdk/x402-settlement/x402_settlement.idl.json"], checker="crustcli client-gen", says="The generated clients agree on the release instruction.", assumes=[], not_covered=["The other four instructions have no program"])
    for key, title, needs in (("deployed-program", "A program on Devnet or Mainnet", "The other four instructions, an outside review, and the owner's yes"), ("real-service", "A payment with a real x402 service", "A legal and security review, and the owner's yes"),
                              ("signatures", "Who signed a payment", "A reviewed signature check, joined to the model"), ("receipt-from-chain", "A receipt made from a real transfer", "Authenticated chain data, not an answer of one server"),
                              ("test-payment", "One genuine payment on a test network", "A payer's tool that signs the exact invoice, an outside review, and the owner's yes"),
                              ("privacy", "Hiding who paid whom, or how much", "A design with reviewed, standard cryptography. Nothing here hides anything"), ("arm64", "All of this on an ARM64 Mac", "One run on such a machine"), ("independent-review", "A review by somebody else", "A volunteer with time")):
        yield dict(id=key, kind="not_run", title=title, files=[], checker=None, says="NOT RUN", assumes=[], not_covered=[], needs=needs)


def index():
    out = []
    for row in rows():
        files = [{"path": path, "sha256": sha256((ROOT / path).read_bytes()).hexdigest()} for path in row.pop("files")]
        out.append({**row, "files": files, "status": "not_run" if row["kind"] == "not_run" else "author_run", "independent": False, "live": False})
    return {"schema": "crust/crust402-evidence/v1", "label": "test only", "kinds": KINDS, "evidence": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    text, path = json.dumps(index(), indent=1) + "\n", HERE / "evidence.json"
    if parser.parse_args().write:
        path.write_text(text)
    elif path.read_text() != text:
        sys.exit("evidence.json does not match the files. Look at what changed, then run: python evidence.py --write")
    print("evidence.json matches the files")


if __name__ == "__main__":
    main()
