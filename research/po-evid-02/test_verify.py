"""Run from the repository root with unittest discover (see README)."""
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify as v


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = v.read_pin()
        cls.manifest = json.loads((v.HERE / "manifest.json").read_bytes())

    def test_receipts(self):
        v.verify(self.files, self.manifest)
        result = v.review(self.files)
        self.assertEqual([x["profile"]["price_e6"] for x in result["captures"]],
                         [59615628, 59493092])
        self.assertIs(result["m14_record"]["rpc_verified"], False)

    def test_each_blob_bound(self):
        for key in v.FILES:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                v.verify({**self.files, key: self.files[key] + b" "}, self.manifest)

    def test_missing_git_objects(self):
        with patch.object(v.subprocess, "check_output", return_value=b"input missing\n"):
            with self.assertRaisesRegex(ValueError, "missing"):
                v.read_pin()

    def test_wrong_revision(self):
        with self.assertRaisesRegex(ValueError, "revision"):
            v.verify(self.files, dict(self.manifest, pin="main"))

    def test_report_change(self):
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            v.verify(self.files, dict(self.manifest, receipts={}), None)

    def test_semantics_independent_of_file_pins(self):
        for name, key, value, reason in [
            ("m14/market", "rpc_verified", True, "M14 status"),
            ("m14/market", "validator_version", "4.3.2", "M14 status"),
            ("m14/market", "genesis_market_profile", {}, "profile"),
            ("m14/market", "portfolio_address", "other", "fixture identifiers"),
            ("m14/market", "genesis_account_files", [], "account inventory"),
            ("m12/wrapper_receipt", "elf_bytes", 232, "wrapper identity"),
            ("m13/receipt", "wrapper_elf_sha256", "0" * 64, "wrapper identity"),
            ("m13/receipt", "runtime", "Agave", "runtime"),
            ("m12/receipt", "verified_payload_sha256", "", "vector hashes"),
            ("m12/sol_receiver_snapshot", "data_hex", "01", "capture 0"),
            ("m13/sol_receiver_update", "data_hex", "02", "capture 1"),
        ]:
            path = v.ROOT + name + ".json"
            changed = json.loads(self.files[path])
            changed[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, reason):
                v.review({**self.files, path: json.dumps(changed).encode()})

    def test_mint_mutation(self):
        path = v.ROOT + "m14/market.json"
        changed = json.loads(self.files[path])
        changed["genesis_data_sha256"][v.address(73)] = "0" * 64
        with self.assertRaisesRegex(ValueError, "mint data"):
            v.review({**self.files, path: json.dumps(changed).encode()})

    def test_archive_required_in_full_mode(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FileNotFoundError):
            v.verify(self.files, self.manifest, Path(tmp))

    def test_mixed_platforms(self):
        manifest = json.loads(json.dumps(self.manifest))
        mac, linux = sorted(manifest["archives"])
        manifest["archives"][mac] = manifest["archives"][linux]
        with self.assertRaisesRegex(ValueError, "release identity"):
            v.verify(self.files, manifest)

    def test_archive_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.tar.bz2"
            with tarfile.open(path, "w:bz2") as tar:
                entry = tarfile.TarInfo("solana-release/bin/solana-test-validator")
                entry.size = 20
                tar.addfile(entry, io.BytesIO(bytes(20)))
            with self.assertRaisesRegex(ValueError, "archive SHA"):
                v.archive_info(path, v.MAC, "0" * 64)
            for target in (v.MAC, v.LINUX):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "machine"):
                    v.archive_info(path, target, v.sha(path.read_bytes()))


if __name__ == "__main__":
    unittest.main()
