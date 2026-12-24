"""Rootbit 4.0.0 rootbit-abi-1 ABI 1.0 fixture: manifests, clients, vectors."""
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
PROGRAMS = ("transfer", "vault")

# Pinned Rootbit 4.0.0 outputs and reference data.
MANIFEST_SHA256 = {
    "transfer": "75a57af1ed655f42a750ac0766779a666e7172c3f1e17d83c8bffc02255d5a99",
    "vault": "5e0403671df2250ee5ce96f05740bb9e0979e336c6e620519879ed81519c522b",
}
ROOTBIT_VECTORS_SHA256 = "113d7ad9cdc6d48c4af3ab46881c9e22ae6378773e32f5e4d88522467377ce58"
# Rootbit protocols/rootbit-abi-1/vectors.json at rootbit-tools 20ccc268.
ROOTBIT_TRANSFER = {
    "args": {
        "quantity": "18364758544493064720",
        "nonce": 128,
        "recipient": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
    },
    "wire": "1032547698badcfe80000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
    "metas": [["payer", True, True], ["operator", True, False], ["ledger", False, True], ["asset", False, False]],
    "errors": {"MissingApproval": 16, "LimitExceeded": 17, "ZeroQuantity": 18},
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RootbitAbiV3Abi10FixtureTests(unittest.TestCase):
    def test_manifests_are_rootbit_4_0_0_exports(self):
        for program in PROGRAMS:
            path = V3 / program / "manifest.rootbit-abi-1.json"
            self.assertEqual(sha256(path), MANIFEST_SHA256[program], program)
            raw = load(path)
            self.assertEqual(raw["format"], "rootbit-abi-1")
            self.assertEqual(raw["program"], program)
            self.assertEqual(raw["instructionBytes"], 41)
            self.assertEqual(raw["pdas"], [])
        transfer = load(V3 / "transfer" / "manifest.rootbit-abi-1.json")
        self.assertEqual(transfer["errors"], ROOTBIT_TRANSFER["errors"])
        self.assertEqual(
            [(item["name"], item["type"], item["offset"]) for item in transfer["inputs"]],
            [("quantity", "u64", 0), ("nonce", "u8", 8), ("recipient", "pubkey", 9)],
        )
        self.assertEqual(
            [(a["name"], a["signer"], a["writable"]) for a in transfer["accounts"]],
            [(name, signer, writable) for name, signer, writable in ROOTBIT_TRANSFER["metas"]],
        )
        # Rootbit 4.0.0 emits the same vault manifest as the v2 fixture.
        self.assertEqual(
            (V3 / "vault" / "manifest.rootbit-abi-1.json").read_bytes(),
            (V2 / "manifest.rootbit-abi-1.json").read_bytes(),
        )

    def test_generated_files_match_cli_and_v2_for_vault(self):
        for program in PROGRAMS:
            base = V3 / program
            manifest = base / "manifest.rootbit-abi-1.json"
            for fmt in ("anchor", "codama"):
                code, out, err = run_cli(["idl-export", str(manifest), "--format", fmt])
                self.assertEqual(code, 0, err)
                self.assertEqual(out, (base / f"idl.{fmt}.json").read_text(encoding="utf-8"))
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "clients"
                code, _, err = run_cli(["client-gen", str(manifest), "--out-dir", str(out)])
                self.assertEqual(code, 0, err)
                for rel in CLIENT_FILES:
                    self.assertEqual(
                        (out / rel).read_text(encoding="utf-8"),
                        (base / "clients" / rel).read_text(encoding="utf-8"),
                        f"{program}/{rel}",
                    )
        for name in ("manifest.rootbit-abi-1.json", "idl.anchor.json", "idl.codama.json"):
            self.assertEqual((V3 / "vault" / name).read_bytes(), (V2 / name).read_bytes(), name)
        for rel in CLIENT_FILES:
            self.assertEqual(
                (V3 / "vault" / "clients" / rel).read_bytes(),
                (V2 / "clients" / rel).read_bytes(),
                f"vault/{rel}",
            )

    def test_vectors_match_rootbit_and_v2(self):
        transfer = load(V3 / "transfer" / "expected-vectors.json")
        spec = transfer["instructions"][0]
        self.assertEqual(spec["name"], "transfer")
        self.assertEqual(spec["inputs"]["quantity"], ROOTBIT_TRANSFER["args"]["quantity"])
        self.assertEqual(spec["inputs"]["nonce"], ROOTBIT_TRANSFER["args"]["nonce"])
        self.assertEqual(spec["inputs"]["recipient"]["hex"], ROOTBIT_TRANSFER["args"]["recipient"])
        self.assertEqual(spec["wire"]["hex"], ROOTBIT_TRANSFER["wire"])
        self.assertEqual(spec["wire"]["length"], 41)
        wire = bytes(spec["wire"]["bytes"])
        self.assertEqual(wire.hex(), ROOTBIT_TRANSFER["wire"])
        quantity = int(ROOTBIT_TRANSFER["args"]["quantity"])
        self.assertEqual(wire[:8], quantity.to_bytes(8, "little"))
        self.assertEqual(wire[8], ROOTBIT_TRANSFER["args"]["nonce"])
        self.assertEqual(wire[9:].hex(), ROOTBIT_TRANSFER["args"]["recipient"])
        self.assertEqual(
            [(a["name"], a["is_signer"], a["is_writable"]) for a in spec["accounts"]],
            [(name, signer, writable) for name, signer, writable in ROOTBIT_TRANSFER["metas"]],
        )
        self.assertEqual(
            {row["name"]: row["code"] for row in transfer["errors"]},
            ROOTBIT_TRANSFER["errors"],
        )
        self.assertFalse(spec["wire"]["discriminator"]["onWire"])
        self.assertEqual(spec["wire"]["discriminator"]["preimage"], "global:transfer")
        self.assertEqual(
            bytes(spec["wire"]["discriminator"]["bytes"]),
            hashlib.sha256(b"global:transfer").digest()[:8],
        )
        # Vault checks the v2 vectors, whose manifest and clients are unchanged.
        vault = load(V2 / "expected-vectors.json")
        self.assertEqual({row["name"]: row["code"] for row in vault["errors"]},
                         {"unauthorized": 16, "insufficient_funds": 17, "invalid_amount": 18})
        for errors in (load(V3 / "vault" / "idl.anchor.json")["errors"],
                       load(V3 / "vault" / "clients" / "abi.json")["errors"]):
            self.assertEqual({row["name"]: row["code"] for row in errors},
                             {"unauthorized": 16, "insufficient_funds": 17, "invalid_amount": 18})

    @unittest.skipUnless(os.environ.get("ROOTBIT"), "ROOTBIT checkout not set")
    def test_source_exports_manifests(self):
        rootbit = Path(os.environ["ROOTBIT"])
        vectors_path = rootbit / "protocols" / "rootbit-abi-1" / "vectors.json"
        self.assertEqual(sha256(vectors_path), ROOTBIT_VECTORS_SHA256)
        vectors = load(vectors_path)
        spec = load(V3 / "transfer" / "expected-vectors.json")["instructions"][0]
        self.assertEqual(spec["inputs"]["quantity"], vectors["args"]["quantity"])
        self.assertEqual(spec["inputs"]["nonce"], vectors["args"]["nonce"])
        self.assertEqual(spec["inputs"]["recipient"]["hex"], vectors["args"]["recipient"])
        self.assertEqual(spec["wire"]["hex"], vectors["wire"])
        self.assertEqual(
            [(row["name"], row["is_signer"], row["is_writable"]) for row in spec["accounts"]],
            [(name, signer, writable) for name, signer, writable in vectors["metas"]],
        )
        self.assertEqual(
            {row["name"]: row["code"] for row in load(V3 / "transfer" / "expected-vectors.json")["errors"]},
            vectors["errors"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            for program in PROGRAMS:
                out = Path(tmp) / f"{program}.json"
                subprocess.run(
                    [sys.executable, str(rootbit / "rootbit.py"),
                     str(rootbit / "protocols" / "rootbit-abi-1" / f"{program}.root"),
                     "--emit", "idl", "-o", str(out)],
                    check=True, capture_output=True,
                )
                expected = V3 / program / "manifest.rootbit-abi-1.json"
                self.assertEqual(out.read_bytes(), expected.read_bytes(), program)

    def test_typescript_clients(self):
        for rel in (
            "fixtures/rootbit-abi-1/v3-abi10/examples/ts/check.ts",
            "fixtures/rootbit-abi-1/v3-abi10/transfer/clients/ts/client.test.ts",
            "fixtures/rootbit-abi-1/v3-abi10/vault/clients/ts/client.test.ts",
        ):
            ran = subprocess.run(
                ["node", "--experimental-strip-types", rel],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0, ran.stderr + ran.stdout)

    @unittest.skipUnless(_cargo_available(), "cargo not installed")
    def test_rust_clients(self):
        manifest = V3 / "examples" / "rust" / "Cargo.toml"
        tested = subprocess.run(
            ["cargo", "test", "--quiet", "--locked", "--manifest-path", str(manifest)],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(tested.returncode, 0, tested.stderr + tested.stdout)
        ran = subprocess.run(
            ["cargo", "run", "--quiet", "--locked", "--manifest-path", str(manifest)],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(ran.returncode, 0, ran.stderr + ran.stdout)
        self.assertIn("rootbit-abi-1 v3-abi10 transfer + vault vectors and boundaries match",
                      ran.stdout)
        for program in PROGRAMS:
            base = V3 / program / "clients"
            for sub, command in (("rust", "test"), ("cpi", "check")):
                result = subprocess.run(
                    ["cargo", command, "--quiet", "--manifest-path",
                     str(base / sub / "Cargo.toml")],
                    cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
