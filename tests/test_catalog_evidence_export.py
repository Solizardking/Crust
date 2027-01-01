"""Tests for deterministic, offline fictional catalog-evidence exports."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from jsonschema import Draft202012Validator, FormatChecker, ValidationError
except ImportError:  # The core exporter remains standard-library-only.
    Draft202012Validator = None
    FormatChecker = None
    ValidationError = None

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
        manifest_source_schema = manifest_schema["properties"]["sources"]["items"]["properties"]
        self.assertEqual(citation_schema["locator"]["maxLength"], export.LOCATOR_MAX_LENGTH)
        self.assertEqual(manifest_source_schema["locator"]["maxLength"], export.LOCATOR_MAX_LENGTH)
        payload_locator_pattern = citation_schema["locator"]["pattern"]
        manifest_locator_pattern = manifest_source_schema["locator"]["pattern"]
        self.assertEqual(payload_locator_pattern, manifest_locator_pattern)
        for locator in ("line 42", "lines 42-43", "section Export format"):
            self.assertRegex(locator, payload_locator_pattern)
            self.assertRegex(locator, export.LOCATOR)
        self.assertRegex("lines 42-34", payload_locator_pattern)  # ordering is a semantic CLI check
        self.assertNotRegex("section  padded title", payload_locator_pattern)
        self.assertNotRegex("section  padded title", export.LOCATOR)
        self.assertLessEqual(len("section " + "x" * 132), citation_schema["locator"]["maxLength"])
        self.assertGreater(len("section " + "x" * 133), citation_schema["locator"]["maxLength"])
        self.assertLessEqual(len("section " + "x" * 132), manifest_source_schema["locator"]["maxLength"])
        self.assertGreater(len("section " + "x" * 133), manifest_source_schema["locator"]["maxLength"])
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

    @unittest.skipUnless(
        Draft202012Validator is not None,
        "install jsonschema==4.25.1 for full Draft 2020-12 validation",
    )
    def test_full_draft_2020_12_schemas_validate_golden_files_and_reject_bad_urls(self) -> None:
        payload_schema = json.loads(
            (ROOT / "evidence/catalog-export/catalog-evidence-v1.schema.json").read_text(encoding="utf-8")
        )
        manifest_schema = json.loads(
            (ROOT / "evidence/catalog-export/catalog-evidence-manifest-v1.schema.json").read_text(encoding="utf-8")
        )
        payload = json.loads(
            (ROOT / "evidence/catalog-export/expected/catalog-evidence.json").read_text(encoding="utf-8")
        )
        manifest = json.loads(
            (ROOT / "evidence/catalog-export/expected/manifest.json").read_text(encoding="utf-8")
        )

        payload_validator = Draft202012Validator(payload_schema, format_checker=FormatChecker())
        manifest_validator = Draft202012Validator(manifest_schema, format_checker=FormatChecker())
        Draft202012Validator.check_schema(payload_schema)
        Draft202012Validator.check_schema(manifest_schema)
        payload_validator.validate(payload)
        manifest_validator.validate(manifest)

        valid_url = payload["records"][0]["citations"][0]["url"]
        source_directory = valid_url.rsplit("/", 1)[0]
        malformed_urls = (
            valid_url.replace("github.com/", "github.com//", 1),
            valid_url.replace("/Solizardking/", "/Solizardking//", 1),
            valid_url.replace("/Crust/blob/", "/Crust//blob/", 1),
            valid_url.rsplit("/", 1)[0] + "//" + valid_url.rsplit("/", 1)[1],
            valid_url + "/",
            valid_url + "?query=1",
            valid_url + "#fragment",
            source_directory + "/bad path.md",
        )
        for malformed_url in malformed_urls:
            with self.subTest(url=malformed_url):
                bad_payload = copy.deepcopy(payload)
                bad_payload["records"][0]["citations"][0]["url"] = malformed_url
                with self.assertRaises(ValidationError):
                    payload_validator.validate(bad_payload)

                bad_manifest = copy.deepcopy(manifest)
                bad_manifest["sources"][0]["url"] = malformed_url
                with self.assertRaises(ValidationError):
                    manifest_validator.validate(bad_manifest)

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
        revision = self.input["records"][0]["citations"][0]["revision"]
        mutations = (
            ("revision", "main"),
            ("url", "https://github.com/Solizardking/Crust/blob/main/CONTRIBUTING.md"),
            ("url", "http://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://user:password@github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://github.com:8443/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust/blob/fb42a3107ad24c966e8c2e6989fc271030635550/my source.md"),
            ("url", "https://github.com/Solizardking?redirect=1/Crust/blob/" + revision + "/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking#fragment/Crust/blob/" + revision + "/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust/blob/" + revision + "/CONTRIBUTING.md?"),
            ("url", "https://github.com/Solizardking/Crust/blob/" + revision + "/CONTRIBUTING.md#"),
            ("url", "https://github.com/Solizardking/Crust/blob/" + revision + "/bad path.md"),
            ("url", "https://github.com//Solizardking/Crust/blob/" + revision + "/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking//Crust/blob/" + revision + "/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust//blob/" + revision + "/CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust/blob/" + revision + "//CONTRIBUTING.md"),
            ("url", "https://github.com/Solizardking/Crust/blob/" + revision + "/CONTRIBUTING.md/"),
            ("sha256", "1234"),
            ("locator", "somewhere in the file"),
            ("locator", "lines 42-34"),
        )
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                bad = copy.deepcopy(self.input)
                bad["records"][0]["citations"][0][key] = value
                with self.assertRaises(ValueError):
                    export.validate_document(bad)

    def test_semantic_revision_equality_and_unique_identifiers(self) -> None:
        bad = copy.deepcopy(self.input)
        citation = bad["records"][0]["citations"][0]
        citation["revision"] = "a" * 40
        with self.assertRaisesRegex(ValueError, "URL must pin the exact revision"):
            export.validate_document(bad)

        bad = copy.deepcopy(self.input)
        bad["records"][1]["label_id"] = bad["records"][0]["label_id"]
        with self.assertRaisesRegex(ValueError, "duplicate label identifier"):
            export.validate_document(bad)

        bad = copy.deepcopy(self.input)
        bad["records"][1]["citations"][0]["source_id"] = bad["records"][0]["citations"][0]["source_id"]
        with self.assertRaisesRegex(ValueError, "source identifiers must be unique"):
            export.validate_document(bad)

    def test_locator_length_limit_matches_schema_at_140_characters(self) -> None:
        bad = copy.deepcopy(self.input)
        citation = bad["records"][0]["citations"][0]
        citation["locator"] = "section " + "x" * 132
        self.assertEqual(len(citation["locator"]), export.LOCATOR_MAX_LENGTH)
        export.validate_document(bad)

        start = "1" + "0" * 65
        end = "1" + "0" * 66
        citation["locator"] = "lines " + start + "-" + end
        self.assertEqual(len(citation["locator"]), export.LOCATOR_MAX_LENGTH)
        export.validate_document(bad)

        citation["locator"] = "section " + "x" * 133
        with self.assertRaisesRegex(ValueError, "at most 140 characters"):
            export.validate_document(bad)

    def test_payload_and_manifest_schema_patterns_reject_empty_github_path_segments(self) -> None:
        payload_schema = json.loads((ROOT / "evidence/catalog-export/catalog-evidence-v1.schema.json").read_text(encoding="utf-8"))
        manifest_schema = json.loads((ROOT / "evidence/catalog-export/catalog-evidence-manifest-v1.schema.json").read_text(encoding="utf-8"))
        payload_pattern = payload_schema["$defs"]["citation"]["properties"]["url"]["pattern"]
        manifest_pattern = manifest_schema["properties"]["sources"]["items"]["properties"]["url"]["pattern"]
        valid_url = self.input["records"][0]["citations"][0]["url"]
        valid_tree_url = valid_url.replace("/blob/", "/tree/").rsplit("/", 1)[0]
        malformed_urls = (
            valid_url.replace("github.com/", "github.com//", 1),
            valid_url.replace("/Solizardking/", "/Solizardking?redirect=1/", 1),
            valid_url.replace("/Solizardking/", "/Solizardking#fragment/", 1),
            valid_url.replace("/Solizardking/", "/Solizardking with-space/", 1),
            valid_url + "?",
            valid_url + "#",
            valid_url.replace("/Crust/blob/", "/Crust//blob/", 1),
            valid_url.rsplit("/", 1)[0] + "//" + valid_url.rsplit("/", 1)[1],
            valid_url + "/",
        )
        for pattern in (payload_pattern, manifest_pattern):
            self.assertEqual(payload_pattern, manifest_pattern)
            self.assertRegex(valid_url, pattern)
            self.assertRegex(valid_tree_url, pattern)
            for malformed_url in malformed_urls:
                with self.subTest(pattern=pattern, url=malformed_url):
                    self.assertNotRegex(malformed_url, pattern)

    def test_line_range_order_is_checked_for_singular_and_plural_locators(self) -> None:
        for locator in ("line 42-34", "lines 42-34", "line 9-1", "lines 100-99"):
            with self.subTest(locator=locator):
                bad = copy.deepcopy(self.input)
                bad["records"][0]["citations"][0]["locator"] = locator
                with self.assertRaisesRegex(ValueError, "line-range end must not precede its start"):
                    export.validate_document(bad)

        for locator in ("line 42", "lines 42", "line 42-42", "lines 42-43", "section Export format"):
            with self.subTest(locator=locator):
                good = copy.deepcopy(self.input)
                good["records"][0]["citations"][0]["locator"] = locator
                export.validate_document(good)

        bad = copy.deepcopy(self.input)
        bad["records"][0]["citations"][0]["locator"] = "section  padded title"
        with self.assertRaisesRegex(ValueError, "precise"):
            export.validate_document(bad)

    def test_cli_refuses_each_reviewed_invalid_case_without_writing_an_export(self) -> None:
        cases = []

        bad = copy.deepcopy(self.input)
        bad["records"][0]["citations"][0]["locator"] = "lines 42-34"
        cases.append(("reversed-line-range", bad))

        bad = copy.deepcopy(self.input)
        citation = bad["records"][0]["citations"][0]
        citation["url"] = citation["url"].replace("/Crust/blob/", "/Crust//blob/", 1)
        cases.append(("empty-github-path-segment", bad))

        for suffix, name in (("?", "query"), ("#", "fragment")):
            bad = copy.deepcopy(self.input)
            bad["records"][0]["citations"][0]["url"] += suffix
            cases.append((f"empty-url-delimiter-{name}", bad))

        bad = copy.deepcopy(self.input)
        bad["records"][0]["citations"][0]["locator"] = "section  padded title"
        cases.append(("section-locator-leading-whitespace", bad))

        bad = copy.deepcopy(self.input)
        bad["records"][0]["citations"][0]["locator"] = "section " + "x" * 133
        cases.append(("locator-over-140-characters", bad))

        bad = copy.deepcopy(self.input)
        bad["records"][0]["citations"][0]["revision"] = "a" * 40
        cases.append(("revision-url-mismatch", bad))

        bad = copy.deepcopy(self.input)
        bad["records"][1]["label_id"] = bad["records"][0]["label_id"]
        cases.append(("duplicate-label-id", bad))

        bad = copy.deepcopy(self.input)
        bad["records"][1]["citations"][0]["source_id"] = bad["records"][0]["citations"][0]["source_id"]
        cases.append(("duplicate-source-id", bad))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, document in cases:
                with self.subTest(case=name):
                    input_path = root / f"{name}.json"
                    output_path = root / f"{name}-output"
                    input_path.write_bytes(export.canonical_json_bytes(document))
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "scripts/catalog_evidence_export.py"), "export",
                         "--input", str(input_path), "--out-dir", str(output_path)],
                        cwd=ROOT, capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertIn("error:", result.stderr)
                    self.assertFalse(output_path.exists())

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

    def test_export_and_verify_succeed_with_network_sockets_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            with patch.object(socket, "socket", side_effect=AssertionError("network socket use is forbidden")):
                payload, _ = export.export_document(self.input, out)
                result = export.verify_export(out / export.PAYLOAD_FILENAME, out / export.MANIFEST_FILENAME)
            self.assertEqual(result["payload_bytes"], len(payload))
            self.assertEqual(result["record_count"], 2)
            self.assertEqual(result["source_count"], 3)


if __name__ == "__main__":
    unittest.main()
