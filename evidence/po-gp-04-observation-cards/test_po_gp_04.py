#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit and planted negative-control tests for PO-GP-04 evidence cards."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from build_cards import BASE_DIR, build_all, canonical_json, sha256_file
from verify_cards import verify_directory


def _copy_deliverable(dst: Path) -> Path:
    for rel in (
        "fixtures/fictional_observations.json",
        "styles.css",
        "cards.js",
        "cards.html",
        "build_cards.py",
        "verify_cards.py",
        "test_po_gp_04.py",
        "SOURCES.md",
        "LIMITATIONS.md",
        "README.md",
        "manifest.json",
        "SHA256SUMS",
    ):
        src = BASE_DIR / rel
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)
    return dst


def _resign_manifest(d: Path) -> None:
    mpath = d / "manifest.json"
    m = json.loads(mpath.read_text(encoding="utf-8"))
    lines = []
    for rel in list(m["files"].keys()):
        fp = d / rel
        dg = sha256_file(fp)
        m["files"][rel] = {"sha256": dg, "bytes": fp.stat().st_size}
        lines.append(f"{dg}  {rel}")
    mpath.write_bytes(canonical_json(m).encode("utf-8"))
    (d / "SHA256SUMS").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


class TestPOGP04Positive(unittest.TestCase):
    def test_checked_in_deliverable_passes_all_audits(self) -> None:
        res = verify_directory(BASE_DIR, check_determinism=True)
        self.assertTrue(res["ok"], msg=f"Unexpected errors: {res['errors']}")
        self.assertEqual(res["cards_checked"], 6)
        self.assertTrue(res["determinism_two_run_match"])
        self.assertGreaterEqual(res["wcag_min_contrast"]["light"], 4.5)
        self.assertGreaterEqual(res["wcag_min_contrast"]["dark"], 4.5)
        self.assertGreaterEqual(res["cards_with_explicit_unknown"], 6)
        self.assertGreaterEqual(res["cards_with_explicit_not_run"], 6)

    def test_two_independent_builds_are_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            build_all(Path(d1), write_manifest=False)
            build_all(Path(d2), write_manifest=False)
            self.assertEqual(
                (Path(d1) / "cards.html").read_bytes(),
                (Path(d2) / "cards.html").read_bytes(),
            )


class TestPOGP04NegativeControls(unittest.TestCase):
    def test_rejects_merged_tiers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8")
            mutated = html.replace(
                '<section class="tier-panel" data-tier="unqualified-provider-status"',
                '<section class="tier-panel" data-tier="host-signature-demo"',
                1,
            )
            (d / "cards.html").write_text(mutated, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("3-tier separation" in e for e in res["errors"]))

    def test_rejects_merged_legend_tiers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8")
            mutated = html.replace(
                '<div class="legend-item" data-tier="unqualified-provider-status">',
                '<div class="legend-item" data-tier="host-signature-demo">',
                1,
            )
            (d / "cards.html").write_text(mutated, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Tier legend failed" in e for e in res["errors"]))

    def test_rejects_forbidden_trust_claim_in_html(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8").replace(
                "NO TRUST VERDICT",
                "APPROVED FOR TRADING",
                1,
            )
            (d / "cards.html").write_text(html, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Forbidden trust/live-provider claim" in e for e in res["errors"]))

    def test_rejects_overall_trust_verdict_in_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            fp = d / "fixtures" / "fictional_observations.json"
            data = json.loads(fp.read_text(encoding="utf-8"))
            data["cards"][0]["overall_trust_verdict"] = "PASS"
            fp.write_text(canonical_json(data), encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("overall_trust_verdict" in e for e in res["errors"]))

    def test_rejects_real_market_ticker_in_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            fp = d / "fixtures" / "fictional_observations.json"
            data = json.loads(fp.read_text(encoding="utf-8"))
            data["cards"][0]["instrument_label"] = "SOL/USD"
            fp.write_text(canonical_json(data), encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("real market ticker" in e for e in res["errors"]))

    def test_rejects_external_script_or_cdn_resource(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8")
            mutated = html.replace(
                '<link rel="stylesheet" href="styles.css">',
                '<link rel="stylesheet" href="https://cdn.example.invalid/font.css">',
            )
            (d / "cards.html").write_text(mutated, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("External loaded resources" in e for e in res["errors"]))

    def test_rejects_network_fetch_in_js(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            js = (d / "cards.js").read_text(encoding="utf-8") + "\nfetch('https://example.invalid');\n"
            (d / "cards.js").write_text(js, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Network/external pattern" in e for e in res["errors"]))

    def test_rejects_skipped_heading_level(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8")
            mutated = html.replace("<h2 id=\"tier-defs-heading\">", "<h4 id=\"tier-defs-heading\">", 1).replace(
                "Three Strictly Separated Evidence Tiers</h2>", "Three Strictly Separated Evidence Tiers</h4>", 1
            )
            (d / "cards.html").write_text(mutated, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("Skipped heading level" in e for e in res["errors"]))

    def test_rejects_low_contrast_css_token(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            css = (d / "styles.css").read_text(encoding="utf-8").replace("--fg-secondary: #374151;", "--fg-secondary: #cbd5e1;")
            (d / "styles.css").write_text(css, encoding="utf-8")
            _resign_manifest(d)
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("WCAG AA contrast fail" in e for e in res["errors"]))

    def test_rejects_unrecorded_file_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _copy_deliverable(Path(td))
            html = (d / "cards.html").read_text(encoding="utf-8") + "\n<!-- tamper -->\n"
            (d / "cards.html").write_text(html, encoding="utf-8")
            res = verify_directory(d, check_determinism=False)
            self.assertFalse(res["ok"])
            self.assertTrue(any("SHA-256 mismatch" in e for e in res["errors"]))


if __name__ == "__main__":
    unittest.main()
