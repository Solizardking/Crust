"""Rootbit ABI 1.0 strict rejection parity: corpus, differential, controls."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from compiler.abi_manifest import load_manifest
from compiler.anchor_idl import AnchorIdlError
from compiler.rootbit_abi import rootbit_abi_to_manifest
from tests.test_rootbit_abi_fixture import run_cli

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "rootbit-abi-1"
V1 = FIXTURES / "v1" / "manifest.rootbit-abi-1.json"
V2 = FIXTURES / "v2" / "manifest.rootbit-abi-1.json"
V2_VECTORS = FIXTURES / "v2" / "expected-vectors.json"
CORPUS = FIXTURES / "negative-abi10"
INDEX = CORPUS / "index.json"

# Rootbit protocols/rootbit-abi-1 files used by the differential test.
ROOTBIT_CHECK_SHA256 = "e6549b3d99f002708e51ae5056f5ca53035d2b26e45124a6ac0dc3f7d918aad7"
ROOTBIT_SCHEMA_SHA256 = "2b671725a62a65aca23557288bf3c02361dadca3fa7f6fd02da20f3bd378ad8f"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def strict_check(path: Path):
    """Run `crust idl-import --check --profile abi-1.0` through the CLI."""
    return run_cli(["idl-import", str(path), "--check", "--profile", "abi-1.0"])


def default_check(path: Path):
    return run_cli(["idl-import", str(path), "--check"])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode_manifest(manifest: dict, inputs: dict) -> bytes:
    """Independent packed encoder over the manifest's declared input layout."""
    data = bytearray(manifest["instructionBytes"])
    for field in manifest["inputs"]:
        value = inputs[field["name"]]
        if field["type"] == "u64":
            raw = int(value).to_bytes(8, "little")
        elif field["type"] == "u8":
            raw = int(value).to_bytes(1, "little")
        elif field["type"] == "pubkey":
            raw = bytes.fromhex(value["hex"]) if isinstance(value, dict) else bytes.fromhex(value)
        else:
            raise AssertionError(field["type"])
        data[field["offset"]:field["offset"] + len(raw)] = raw
    return bytes(data)


def compare_manifest_to_vectors(manifest: dict, vectors: dict) -> list[str]:
    """Compare a positive fixture against expected-vectors.json; return problems."""
    issues: list[str] = []
    spec = vectors["instructions"][0]
    if encode_manifest(manifest, spec["inputs"]) != bytes(spec["wire"]["bytes"]):
        issues.append("wire bytes")
    expected_names = [account["name"] for account in manifest["accounts"]]
    if [account["name"] for account in spec["accounts"]] != expected_names:
        issues.append("account meta order")
    for index, (declared, observed) in enumerate(zip(manifest["accounts"], spec["accounts"])):
        if (declared["signer"], declared["writable"]) != (
                observed["is_signer"], observed["is_writable"]):
            issues.append(f"account {index} flags")
    manifest_errors = manifest.get("errors", {})
    vector_errors = {row["name"]: row["code"] for row in vectors["errors"]}
    if manifest_errors != vector_errors:
        issues.append("error codes")
    return issues


class RootbitAbi10RejectionTests(unittest.TestCase):
    def test_corpus_is_large_and_well_formed(self):
        index = load(INDEX)
        self.assertGreaterEqual(len(index["cases"]), 20)
        self.assertEqual({entry["expected"] for entry in index["cases"]}, {"reject"})
        listed = sorted(entry["file"] for entry in index["cases"])
        on_disk = sorted(path.name for path in CORPUS.glob("*.json") if path.name != "index.json")
        self.assertEqual(listed, on_disk)
        for entry in index["cases"]:
            self.assertTrue(entry["rule"], entry["file"])

    def test_negative_corpus_rejected_by_strict_profile(self):
        for entry in load(INDEX)["cases"]:
            with self.subTest(case=entry["file"]):
                code, out, err = strict_check(CORPUS / entry["file"])
                self.assertEqual(code, 2, out + err)
                self.assertTrue((out + err).strip(), entry["file"])
                self.assertNotIn("Traceback", err)

    def test_strict_accepts_positive_v2_and_code_16_boundary(self):
        code, out, err = strict_check(V2)
        self.assertEqual(code, 0, out + err)
        self.assertIn("rootbit-abi-1", out)
        manifest = load(V2)
        self.assertEqual(manifest["errors"]["unauthorized"], 16)
        # Code 15 is rejected by the corpus while 16 is accepted by the positive.
        code_low, _, _ = strict_check(CORPUS / "01_error_code_below_16.json")
        self.assertEqual(code_low, 2)
        strict = load_manifest(V2, profile="abi-1.0")
        adapter = load_manifest(V2)
        self.assertEqual(strict["errors"], adapter["errors"])
        self.assertEqual(strict["program"], "vault")

    def test_default_adapter_behaviour_is_unchanged(self):
        # v1 adapter coverage (message-bearing error list, codes 1-3) still imports.
        code, out, err = default_check(V1)
        self.assertEqual(code, 0, out + err)
        self.assertIn("rootbit-abi-1", out)
        # Strict mode follows ABI 1.0 and rejects v1, matching Rootbit's check.py.
        code_strict, _, _ = strict_check(V1)
        self.assertEqual(code_strict, 2)
        # The baseline mutation (error code below 16) is still accepted by the
        # default adapter profile; strict ABI 1.0 is opt-in.
        code_default, _, _ = default_check(CORPUS / "01_error_code_below_16.json")
        self.assertEqual(code_default, 0)
        # Duplicate JSON keys are rejected only when strict mode asks for them.
        duplicate = CORPUS / "45_duplicate_json_key.json"
        self.assertEqual(default_check(duplicate)[0], 0)
        self.assertEqual(strict_check(duplicate)[0], 2)

    def test_profile_errors_are_clean(self):
        with self.assertRaises(AnchorIdlError):
            load_manifest(V2, profile="not-a-profile")
        # A non-rootbit document is not accepted under the ABI 1.0 profile.
        with self.assertRaises(AnchorIdlError):
            load_manifest(FIXTURES / "v2" / "idl.anchor.json", profile="abi-1.0")
        # The strict converter accepts the positive manifest directly.
        self.assertEqual(rootbit_abi_to_manifest(load(V2), profile="abi-1.0")["origin"],
                         "rootbit-abi-1")

    @unittest.skipUnless(os.environ.get("ROOTBIT") or os.environ.get("ROOTBIT_TOOLS"),
                         "ROOTBIT checkout not set")
    def test_differential_against_rootbit_check_py(self):
        rootbit = Path(os.environ.get("ROOTBIT") or os.environ.get("ROOTBIT_TOOLS"))
        profile_dir = rootbit / "protocols" / "rootbit-abi-1"
        check = profile_dir / "check.py"
        schema = profile_dir / "schema.json"
        if not check.is_file() or not schema.is_file():
            self.skipTest("ROOTBIT does not contain protocols/rootbit-abi-1")
        self.assertEqual(sha256(check), ROOTBIT_CHECK_SHA256)
        self.assertEqual(sha256(schema), ROOTBIT_SCHEMA_SHA256)
        paths = [CORPUS / entry["file"] for entry in load(INDEX)["cases"]]
        paths += [V2, V1]
        for path in paths:
            expected_accept = path == V2
            with self.subTest(manifest=path.name):
                ran = subprocess.run(
                    [sys.executable, str(check), "--manifest", str(path)],
                    capture_output=True, text=True)
                if ran.returncode != 0 and "jsonschema" in (ran.stderr + ran.stdout):
                    self.skipTest("jsonschema is not installed for Rootbit check.py")
                rootbit_accept = ran.returncode == 0
                strict_code, _, strict_err = strict_check(path)
                strictly_accept = strict_code == 0
                self.assertEqual(rootbit_accept, expected_accept,
                                 ran.stderr + ran.stdout)
                self.assertEqual(strictly_accept, rootbit_accept,
                                 f"{path.name}: crust={strictly_accept} ({strict_err}) "
                                 f"rootbit={rootbit_accept}")
                if rootbit_accept:
                    self.assertEqual(strictly_accept, True)
                else:
                    self.assertEqual(strict_code, 2)

    def test_negative_controls_on_positive_v2_vectors(self):
        manifest = load(V2)
        vectors = load(V2_VECTORS)
        self.assertEqual(compare_manifest_to_vectors(manifest, vectors), [])

        flipped = copy.deepcopy(vectors)
        flipped["instructions"][0]["wire"]["bytes"][0] ^= 0x01
        self.assertIn("wire bytes", compare_manifest_to_vectors(manifest, flipped))

        swapped = copy.deepcopy(vectors)
        accounts = swapped["instructions"][0]["accounts"]
        accounts[0], accounts[1] = accounts[1], accounts[0]
        self.assertIn("account meta order",
                      compare_manifest_to_vectors(manifest, swapped))

        renumbered = copy.deepcopy(vectors)
        renumbered["errors"][0]["code"] = 17
        self.assertIn("error codes",
                      compare_manifest_to_vectors(manifest, renumbered))


if __name__ == "__main__":
    unittest.main()
