"""Tests for deterministic, offline fictional catalog-evidence exports."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import catalog_evidence_export as export  # noqa: E402

FIXTURE = ROOT / "evidence/catalog-export/fixtures/input.json"


class CatalogEvidenceExportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.input = export.load_json_bytes(FIXTURE.read_bytes(), str(FIXTURE))

    def test_export_is_stable_when_input_arrays_are_reordered(self) -> None:
        shuffled = copy.deepcopy(self.input)
        shuffled["records"].reverse()
        for record in shuffled["records"]:
            record["citations"].reverse()

        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            export.export_document(self.input, Path(first))
            export.export_document(shuffled, Path(second))
            for filename in (export.PAYLOAD_FILENAME, export.MANIFEST_FILENAME):
                first_bytes = (Path(first) / filename).read_bytes()
                self.assertEqual(first_bytes, (Path(second) / filename).read_bytes())
                self.assertEqual(
                    first_bytes,
                    (ROOT / "evidence/catalog-export/expected" / filename).read_bytes(),
                )

    def test_fixture_has_exact_revision_links_and_source_digests(self) -> None:
        export.validate_document(self.input)
        for record in self.input["records"]:
            for citation in record["citations"]:
                self.assertIn("/blob/" + citation["revision"] + "/", citation["url"])
                self.assertRegex(citation["sha256"], r"^[0-9a-f]{64}$")

    def test_versioned_schemas_are_valid_json_and_match_the_export_envelopes(self) -> None:
        payload_schema = json.loads((ROOT / "evidence/catalog-export/catalog-evidence-v1.schema.json").read_text(encoding="utf-8"))
        manifest_schema = json.loads((ROOT / "evidence/catalog-export/catalog-evidence-manifest-v1.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(payload_schema["properties"]["format"]["const"], export.FORMAT)
        self.assertEqual(manifest_schema["properties"]["format"]["const"], export.MANIFEST_FORMAT)
        self.assertEqual(set(payload_schema["required"]), {"format", "records"})
        self.assertEqual(set(manifest_schema["required"]), {"format", "payload", "record_count", "source_count", "sources"})
        for pattern in (
            payload_schema["properties"]["records"]["items"]["properties"]["label"]["pattern"],
            payload_schema["properties"]["records"]["items"]["properties"]["summary"]["pattern"],
            payload_schema["properties"]["records"]["items"]["properties"]["notes"]["items"]["pattern"],
            payload_schema["$defs"]["citation"]["properties"]["url"]["pattern"],
            payload_schema["$defs"]["citation"]["properties"]["locator"]["pattern"],
            manifest_schema["properties"]["sources"]["items"]["properties"]["title"]["pattern"],
            manifest_schema["properties"]["sources"]["items"]["properties"]["url"]["pattern"],
            manifest_schema["properties"]["sources"]["items"]["properties"]["locator"]["pattern"],
        ):
            re.compile(pattern)
        record_schema = payload_schema["properties"]["records"]["items"]["properties"]
        citation_schema = payload_schema["$defs"]["citation"]["properties"]
        for record in self.input["records"]:
            self.assertRegex(record["label_id"], record_schema["label_id"]["pattern"])
            self.assertRegex(record["label"], record_schema["label"]["pattern"])
            self.assertRegex(record["summary"], record_schema["summary"]["pattern"])
            for note in record["notes"]:
                self.assertRegex(note, record_schema["notes"]["items"]["pattern"])
            for citation in record["citations"]:
                self.assertRegex(citation["source_id"], citation_schema["source_id"]["pattern"])
                self.assertRegex(citation["title"], citation_schema["title"]["pattern"])
                self.assertRegex(citation["url"], citation_schema["url"]["pattern"])
                self.assertRegex(citation["revision"], citation_schema["revision"]["pattern"])
                self.assertRegex(citation["sha256"], citation_schema["sha256"]["pattern"])
                self.assertRegex(citation["locator"], citation_schema["locator"]["pattern"])

    def test_unknown_fields_and_duplicate_ids_are_rejected(self) -> None:
        bad = copy.deepcopy(self.input)
        bad["records"][0]["live_status"] = "verified"
        with self.assertRaisesRegex(ValueError, "unexpected live_status"):
            export.validate_document(bad)

        bad = copy.deepcopy(self.input)
        bad["records"][1]["label_id"] = bad["records"][0]["label_id"]
        with self.assertRaisesRegex(ValueError, "duplicate label identifier"):
            export.validate_document(bad)

        bad = copy.deepcopy(self.input)
        bad["records"][0]["category"] = []
        with self.assertRaisesRegex(ValueError, "category: expected one of"):
            export.validate_document(bad)

        bad = copy.deepcopy(self.input)
        bad["records"][1]["citations"].append(copy.deepcopy(bad["records"][0]["citations"][0]))
        with self.assertRaisesRegex(ValueError, "source identifiers must be unique"):
            export.validate_document(bad)

    def test_unpinned_or_invalid_citations_are_rejected(self) -> None:
        mutations = (
            ("revision", "main"),
            ("url", "https://github.com/Solizardking/Crust/blob/main/CONTRIBUTING.md"),
            ("url", "http://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://user:password@github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://github.com:8443/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/my source.md"),
            ("sha256", "1234"),
            ("locator", "somewhere in the file"),
        )
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                bad = copy.deepcopy(self.input)
                bad["records"][0]["citations"][0][key] = value
                with self.assertRaises(ValueError):
                    export.validate_document(bad)

    def test_duplicate_json_keys_bom_and_non_utf8_are_rejected(self) -> None:
        for raw in (b'{"format":"a","format":"b"}', b"\xef\xbb\xbf{}", b"\xff"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                export.load_json_bytes(raw, "fixture")

    def test_manifest_checksum_is_exact_and_tampering_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            payload, manifest = export.export_document(self.input, out)
            summary = export.verify_export(out / export.PAYLOAD_FILENAME, out / export.MANIFEST_FILENAME)
            self.assertEqual(summary["payload_sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(summary["payload_bytes"], len(payload))
            self.assertEqual(json.loads(manifest)["record_count"], 2)

            (out / export.PAYLOAD_FILENAME).write_bytes(payload + b" ")
            with self.assertRaises(ValueError):
                export.verify_export(out / export.PAYLOAD_FILENAME, out / export.MANIFEST_FILENAME)

    def test_cli_export_and_verify_work_without_network_access(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            export_run = subprocess.run(
                [sys.executable, str(ROOT / "scripts/catalog_evidence_export.py"), "export",
                 "--input", str(FIXTURE), "--out-dir", str(out)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(export_run.returncode, 0, export_run.stderr)
            self.assertIn("exported 2 records and 3 sources", export_run.stdout)

            verify_run = subprocess.run(
                [sys.executable, str(ROOT / "scripts/catalog_evidence_export.py"), "verify",
                 "--payload", str(out / export.PAYLOAD_FILENAME), "--manifest", str(out / export.MANIFEST_FILENAME)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(verify_run.returncode, 0, verify_run.stderr)
            self.assertIn("verified 2 records and 3 sources", verify_run.stdout)


if __name__ == "__main__":
    unittest.main()
