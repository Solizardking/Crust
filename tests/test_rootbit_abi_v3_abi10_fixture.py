"""ABI 1.0 positive conformance fixture (Crust #305 Slot A, crust-305-1).

v3-abi10 holds the `transfer` and `vault` manifests emitted by Rootbit
4.0.0 (`--emit idl`, rootbit-tools 20ccc268) plus the Crust manifest,
Anchor IDL, Codama root and Rust/CPI/TypeScript clients generated from
them. Encoding only: no signing, RPC, deployment or runtime execution.
Rejection parity (Slot B) and LiteSVM runtime parity (Slot C) are
separate slots and are not covered here.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_rootbit_abi_fixture import CLIENT_FILES, _cargo_available, run_cli

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "fixtures" / "rootbit-abi-1" / "v2"
V3 = ROOT / "fixtures" / "rootbit-abi-1" / "v3-abi10"

# Rootbit protocols/rootbit-abi-1/vectors.json at 20ccc268 (SHA-256
# 113d7ad9cdc6d48c4af3ab46881c9e22ae6378773e32f5e4d88522467377ce58).
ROOTBIT_TRANSFER = {
    "quantity": "18364758544493064720",
    "nonce": 128,
    "recipient": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
    "wire": "1032547698badcfe80000102030405060708090a0b0c0d0e0f"
            "101112131415161718191a1b1c1d1e1f",
    "metas": [["payer", True, True], ["operator", True, False],
              ["ledger", False, True], ["asset", False, False]],
    "errors": {"MissingApproval": 16, "LimitExceeded": 17, "ZeroQuantity": 18},
}
PROGRAMS = {
    "transfer": {
        "u64": "quantity", "u8": "nonce", "pubkey": "recipient",
        "accounts": ["payer", "operator", "ledger", "asset"],
        "errors": ROOTBIT_TRANSFER["errors"],
    },
    "vault": {
        "u64": "amount", "u8": "bump", "pubkey": "owner",
        "accounts": ["authority", "delegate", "vault", "mint"],
        "errors": {"unauthorized": 16, "insufficient_funds": 17,
                   "invalid_amount": 18},
    },
}
PAIRS = [(True, True), (True, False), (False, True), (False, False)]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class RootbitAbiV3Abi10FixtureTests(unittest.TestCase):
    def test_manifests_are_abi10_and_vault_matches_v2(self):
        for prog, cfg in PROGRAMS.items():
            manifest = V3 / prog / "manifest.rootbit-abi-1.json"
            raw = load(manifest)
            self.assertEqual(raw["format"], "rootbit-abi-1", prog)
            self.assertEqual(raw["program"], prog)
            self.assertEqual(raw["instructionBytes"], 41, prog)
            self.assertEqual(raw["errors"], cfg["errors"], prog)
            self.assertEqual([a["name"] for a in raw["accounts"]],
                             cfg["accounts"], prog)
            self.assertEqual([(a["signer"], a["writable"])
                              for a in raw["accounts"]], PAIRS, prog)
            code, out, err = run_cli(["idl-import", str(manifest), "--check"])
            self.assertEqual(code, 0, err)
            self.assertIn("rootbit-abi-1, 1 instructions, 4 accounts, 3 errors", out)
        # Rootbit 4.0.0 vault emission is byte-identical to the v2 manifest.
        self.assertEqual(
            (V3 / "vault" / "manifest.rootbit-abi-1.json").read_bytes(),
            (V2 / "manifest.rootbit-abi-1.json").read_bytes())

    def test_transfer_matches_rootbit_vectors(self):
        vectors = load(V3 / "transfer" / "expected-vectors.json")
        spec = vectors["instructions"][0]
        self.assertEqual(spec["inputs"]["quantity"], ROOTBIT_TRANSFER["quantity"])
        self.assertEqual(spec["inputs"]["nonce"], ROOTBIT_TRANSFER["nonce"])
        self.assertEqual(spec["inputs"]["recipient"]["hex"],
                         ROOTBIT_TRANSFER["recipient"])
        self.assertEqual(spec["wire"]["hex"], ROOTBIT_TRANSFER["wire"])
        self.assertEqual(
            [[a["name"], a["is_signer"], a["is_writable"]]
             for a in spec["accounts"]],
            ROOTBIT_TRANSFER["metas"])
        self.assertEqual({e["name"]: e["code"] for e in vectors["errors"]},
                         ROOTBIT_TRANSFER["errors"])

    def test_vault_matches_v2_vectors(self):
        one = load(V2 / "expected-vectors.json")
        two = load(V3 / "vault" / "expected-vectors.json")
        self.assertEqual(one["programId"], two["programId"])
        self.assertEqual(one["instructions"], two["instructions"])
        self.assertEqual(one["errors"], two["errors"])

    def test_boundary_cases_pack_exactly(self):
        for prog, cfg in PROGRAMS.items():
            vectors = load(V3 / prog / "expected-vectors.json")
            cases = {c["name"]: c for c in vectors["cases"]}
            self.assertEqual(
                set(cases), {"canonical", "zero", "max", "above-2^53"}, prog)
            self.assertEqual(int(cases["zero"]["inputs"][cfg["u64"]]), 0)
            self.assertEqual(cases["zero"]["inputs"][cfg["u8"]], 0)
            self.assertEqual(int(cases["max"]["inputs"][cfg["u64"]]), 2**64 - 1)
            self.assertEqual(cases["max"]["inputs"][cfg["u8"]], 255)
            self.assertGreater(
                int(cases["above-2^53"]["inputs"][cfg["u64"]]), 2**53)
            for name, case in cases.items():
                amount = int(case["inputs"][cfg["u64"]])
                wire = (amount.to_bytes(8, "little")
                        + bytes([case["inputs"][cfg["u8"]]])
                        + bytes(case["inputs"][cfg["pubkey"]]["bytes"]))
                self.assertEqual(case["wire"]["hex"], wire.hex(),
                                 f"{prog}/{name}")
                self.assertEqual(case["wire"]["bytes"], list(wire),
                                 f"{prog}/{name}")
            spec = vectors["instructions"][0]
            disc = hashlib.sha256(f"global:{prog}".encode()).digest()[:8]
            self.assertEqual(bytes(spec["wire"]["discriminator"]["bytes"]), disc)
            self.assertFalse(spec["wire"]["discriminator"]["onWire"])
            self.assertNotEqual(bytes(spec["wire"]["bytes"][:8]), disc)

    def test_generated_files_match(self):
        for prog in PROGRAMS:
            base = V3 / prog
            manifest = base / "manifest.rootbit-abi-1.json"
            code, imported, err = run_cli(["idl-import", str(manifest), "--json"])
            self.assertEqual(code, 0, err)
            self.assertEqual(
                imported,
                (base / "clients" / "abi.json").read_text(encoding="utf-8"), prog)
            for fmt in ("anchor", "codama"):
                code, out, err = run_cli(
                    ["idl-export", str(manifest), "--format", fmt])
                self.assertEqual(code, 0, err)
                self.assertEqual(
                    out, (base / f"idl.{fmt}.json").read_text(encoding="utf-8"),
                    f"{prog}/{fmt}")
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "clients"
                code, _, err = run_cli(
                    ["client-gen", str(manifest), "--out-dir", str(out)])
                self.assertEqual(code, 0, err)
                for rel in CLIENT_FILES:
                    self.assertEqual(
                        (out / rel).read_text(encoding="utf-8"),
                        (base / "clients" / rel).read_text(encoding="utf-8"),
                        f"{prog}/{rel}")

    def test_receipt_hashes_match(self):
        receipt = load(V3 / "receipt.json")
        self.assertEqual(receipt["slot"], "crust-305-1")
        for rel, digest in receipt["artifacts"].items():
            data = (V3 / rel).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, rel)

    @unittest.skipUnless(os.environ.get("ROOTBIT"), "ROOTBIT checkout not set")
    def test_source_reemits_manifests(self):
        checkout = Path(os.environ["ROOTBIT"])
        for prog in PROGRAMS:
            source = checkout / "protocols" / "rootbit-abi-1" / f"{prog}.root"
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / f"{prog}.json"
                subprocess.run(
                    [sys.executable, str(checkout / "rootbit.py"), str(source),
                     "--emit", "idl", "-o", str(out)],
                    check=True, capture_output=True)
                self.assertEqual(
                    out.read_bytes(),
                    (V3 / prog / "manifest.rootbit-abi-1.json").read_bytes(),
                    prog)

    def test_typescript_clients(self):
        for prog in PROGRAMS:
            for rel in ("examples/ts/check.ts", "clients/ts/client.test.ts"):
                ran = subprocess.run(
                    ["node", "--experimental-strip-types",
                     str(V3 / prog / rel)],
                    cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(ran.returncode, 0,
                                 f"{prog}/{rel}: {ran.stderr}{ran.stdout}")

    @unittest.skipUnless(_cargo_available(), "cargo not installed")
    def test_rust_clients(self):
        for prog in PROGRAMS:
            for manifest, verb in (
                    (f"{prog}/examples/rust/Cargo.toml", "test"),
                    (f"{prog}/clients/rust/Cargo.toml", "test"),
                    (f"{prog}/clients/cpi/Cargo.toml", "check")):
                ran = subprocess.run(
                    ["cargo", verb, "--manifest-path", str(V3 / manifest)],
                    cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(ran.returncode, 0,
                                 f"{manifest}: {ran.stderr}{ran.stdout}")


if __name__ == "__main__":
    unittest.main()
