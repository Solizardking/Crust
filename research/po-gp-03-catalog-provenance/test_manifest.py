#!/usr/bin/env python3
"""Tests for the PO-GP-03 provenance manifest and its checker.

The fixtures here are synthetic. They exercise the reconciliation logic without
depending on the M8 files, which are not on main.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build_manifest.py")
CHECK = os.path.join(HERE, "check_manifest.py")
M8 = os.path.join("research", "percolator-oracle", "m8")

RAW_RESPONSE = b"fixture backpack raw response bytes\n"
USDC_CAPTURE = b"fixture usdc finalized capture bytes\n"
ISSUER_CAPTURE = b"fixture issuer mints capture bytes\n"
EARLIER_CAPTURE = b"fixture earlier cli capture bytes\n"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def write_json(path, document):
    write(path, json.dumps(document, indent=2) + "\n")


ITEMS = [
    {"symbol": "AAA_USDC", "baseSymbol": "AAA", "quoteSymbol": "USDC",
     "marketType": "SPOT", "rwaMarketType": "STOCK", "visible": True},
    {"symbol": "BBB_USDC", "baseSymbol": "BBB", "quoteSymbol": "USDC",
     "marketType": "SPOT", "rwaMarketType": None, "visible": True},
    {"symbol": "CCC_USDC_PERP", "baseSymbol": "CCC", "quoteSymbol": "USDC",
     "marketType": "PERP", "rwaMarketType": None, "visible": True},
    {"symbol": "DDD_USDC_PERP", "baseSymbol": "DDD", "quoteSymbol": "USDC",
     "marketType": "PERP", "rwaMarketType": None, "visible": False},
]

MINTS = [("AAA", "AAAfixtureMint1111111111111111111111111111"),
         ("BBB", "BBBfixtureMint2222222222222222222222222222"),
         ("CCC", "CCCfixtureMint3333333333333333333333333333")]


def build_fixture(root):
    m8 = os.path.join(root, M8)
    write_json(os.path.join(m8, "backpack-index.json"), {
        "schema": "fixture/venue-instrument-index/v1",
        "venue": "Fixture",
        "source": "https://example.invalid/markets",
        "observed_on": "2026-12-29",
        "scope": "metadata only",
        "count": len(ITEMS),
        "items": ITEMS,
    })
    write_json(os.path.join(m8, "receipt.json"), {
        "schema": "fixture/read-only-venue-discovery/v1",
        "observed_date": "2026-12-29",
        "scope": "public market metadata counts only",
        "backpack": {
            "endpoint": "https://example.invalid/api/v1/markets",
            "response_sha256": digest(RAW_RESPONSE),
            "rows": 4,
            "distinct_symbols": 4,
            "market_types": {"PERP": 2, "SPOT": 2},
            "rwa_market_types": {"unclassified": 3, "STOCK": 1},
            "visible": 3,
            "hidden": 1,
        },
        "raydium": {"status": "HTTP 403", "coverage": "not established"},
        "sunrise": {"status": "documentation retrieval unavailable",
                    "coverage": "not established"},
        "price_source_qualified": False,
        "market_activation": False,
    })
    write_json(os.path.join(m8, "independent-owner-capture-review.json"), {
        "schema": "fixture/m8-independent-capture-review/v1",
        "date": "2026-12-29",
        "captures": [
            {"file": "usdc-finalized.json", "sha256": digest(USDC_CAPTURE),
             "slot": 1, "mints": 1, "decimals": 6},
            {"file": "issuer-mints.json", "sha256": digest(ISSUER_CAPTURE),
             "slot": 2, "mints": 3, "decimals": 6,
             "symbols": [symbol for symbol, _ in MINTS]},
        ],
        "sha256_matches": 2,
        "mint_metadata_matches": 4,
        "all_non_executable": True,
        "raw_capture_requeried": False,
        "percolator_compatibility": False,
        "raydium_pool_verified": False,
        "sunrise_listing_verified": False,
        "authenticated_price_source": False,
        "live_market_qualified": False,
    })
    write_json(os.path.join(m8, "issuer-identity-seed.json"), {
        "schema": "fixture/m8-issuer-identity-seed/v1",
        "observed_on": "2026-12-29",
        "entries": [
            {"symbol": symbol, "mint": mint, "source": "https://example.invalid/" + symbol,
             "issuer_publication_reviewed": True, "rpc_corroborated": False}
            for symbol, mint in MINTS
        ],
        "complete": False,
    })
    write_json(os.path.join(m8, "owner-mac-issuer-mint-observation.json"), {
        "schema": "fixture/m8-owner-issuer-mints/v1",
        "date": "2026-12-29",
        "context_slot": 2,
        "response_sha256": digest(ISSUER_CAPTURE),
        "observed_mints": 3,
        "entries": [
            {"symbol": symbol, "mint": mint, "decimals": 6}
            for symbol, mint in MINTS
        ],
        "owner_rpc_observed": True,
        "independent_raw_replay": False,
        "complete_catalog": False,
        "oracle_price_authenticated": False,
        "market_qualified": False,
    })
    write_json(os.path.join(m8, "owner-mac-rpc-baseline.json"), {
        "schema": "fixture/m8-owner-rpc-identity/v1",
        "date": "2026-12-29",
        "context_slot": 1,
        "decimals": 6,
        "earlier_cli_capture_sha256": digest(EARLIER_CAPTURE),
        "finalized_rpc_response_sha256": digest(USDC_CAPTURE),
        "oracle_price_verified": False,
        "market_qualified": False,
    })
    write(os.path.join(m8, "INDEPENDENT-REVIEW.md"),
          "# Independent M8 review\n\n"
          "The saved public metadata response independently matched SHA-256 %s and the "
          "4 unique symbols, 2 PERP, 2 SPOT, 1 STOCK, 0 INDEX and 3 unclassified rows; "
          "3 visible, 1 hidden. This is a snapshot.\n" % digest(RAW_RESPONSE))
    write(os.path.join(m8, "MARKET-CATALOG.md"),
          "# Catalog\n\nIndependent M7 reproduction at head 10f45eec06d3044f90414815d76671c4b7d66e7d "
          "with SHA-256 db43e6279c413e10ccfb26a4512b6e3fe3b44004f469d6b6f4bcefa113afb5e1.\n")


def run(script, *args):
    completed = subprocess.run([sys.executable, script] + list(args),
                               capture_output=True, text=True)
    return completed.returncode, completed.stdout, completed.stderr


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="po-gp-03-")
        self.addCleanup(shutil.rmtree, self.root, True)
        build_fixture(self.root)
        self.manifest = os.path.join(self.root, "manifest.json")
        self.m8 = os.path.join(self.root, M8)

    def build(self, force=True, extra=None):
        args = ["--root", self.root, "--out", self.manifest]
        if force:
            args.append("--force")
        if extra:
            args.extend(extra)
        return run(BUILD, *args)

    def check(self, *extra):
        return run(CHECK, "--root", self.root, "--manifest", self.manifest, "--quiet", *extra)

    def results(self, *extra):
        path = os.path.join(self.root, "results.json")
        code, _, err = self.check("--write-results", path, *extra)
        with open(path, "r", encoding="utf-8") as handle:
            return code, json.load(handle), err

    def failing(self, results):
        return sorted(entry["id"] for entry in results["checks"] if entry["status"] == "fail")


class BuildAndCheck(FixtureCase):
    def test_fresh_build_and_check(self):
        code, out, err = self.build()
        self.assertEqual(code, 0, err)
        self.assertIn("wrote", out)
        code, results, err = self.results()
        self.assertEqual(code, 0, err)
        self.assertEqual(results["summary"]["fail"], 0)
        self.assertEqual(results["summary"]["unverified"], 4)
        names = {entry["id"] for entry in results["checks"]}
        self.assertIn("invariant.rows_sum_market_types.holds", names)
        self.assertIn("digest.sha256.backpack_raw_response", names)

    def test_build_is_deterministic(self):
        self.build()
        with open(self.manifest, "rb") as handle:
            first = handle.read()
        code, _, err = self.build()
        self.assertEqual(code, 0, err)
        with open(self.manifest, "rb") as handle:
            second = handle.read()
        self.assertEqual(first, second)

    def test_manifest_counts_are_derived(self):
        self.build()
        with open(self.manifest, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        counts = {entry["name"]: entry for entry in manifest["counts"]}
        self.assertEqual(counts["rows"]["declared"]["value"], 4)
        self.assertEqual(counts["rows"]["recomputed"]["value"], 4)
        self.assertEqual(counts["rwa:unclassified"]["recomputed"]["value"], 3)
        self.assertEqual(counts["review_sha256_matches"]["status"], "claim_only")

    def test_every_recorded_digest_is_marked_recorded_only(self):
        self.build()
        with open(self.manifest, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        self.assertEqual(len(manifest["digests"]), 4)
        for entry in manifest["digests"]:
            self.assertFalse(entry["bytes_in_repository"])
            self.assertEqual(entry["verification"], "recorded_only")
            self.assertTrue(entry["declared_in"])

    def test_missing_page_records_cover_the_gaps(self):
        self.build()
        with open(self.manifest, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        ids = {entry["id"] for entry in manifest["missing_pages"]}
        self.assertIn("raydium_catalog", ids)
        self.assertIn("sunrise_catalog", ids)
        self.assertIn("backpack_raw_response", ids)


class DriftDetection(FixtureCase):
    def setUp(self):
        super().setUp()
        self.build()

    def test_input_byte_change_is_caught(self):
        path = os.path.join(self.m8, "backpack-index.json")
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        write(path, text.replace('"metadata only"', '"metadata only "'))
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn("input.sha256.backpack_index", self.failing(results))

    def test_row_removal_is_caught(self):
        path = os.path.join(self.m8, "backpack-index.json")
        with open(path, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        document["items"] = document["items"][:3]
        write_json(path, document)
        code, _, _ = self.build()
        self.assertEqual(code, 1)
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        failing = self.failing(results)
        self.assertIn("count.consistency.rows", failing)
        self.assertIn("count.consistency.distinct_symbols", failing)
        # removing a row keeps the class sums equal to the row count, so the
        # declared against derived comparison is what catches it
        self.assertNotIn("invariant.rows_sum_market_types.holds", failing)

    def test_market_type_flip_is_caught(self):
        path = os.path.join(self.m8, "backpack-index.json")
        with open(path, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        document["items"][0]["marketType"] = "PERP"
        write_json(path, document)
        self.build()
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        failing = self.failing(results)
        self.assertIn("count.consistency.market_type:SPOT", failing)
        self.assertIn("count.consistency.market_type:PERP", failing)

    def test_prose_number_change_is_caught(self):
        path = os.path.join(self.m8, "INDEPENDENT-REVIEW.md")
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        write(path, text.replace("2 PERP", "3 PERP"))
        self.build()
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn("invariant.review_prose_counts.holds", self.failing(results))

    def test_missing_prose_sentence_fails_loudly(self):
        path = os.path.join(self.m8, "INDEPENDENT-REVIEW.md")
        write(path, "# Independent M8 review\n\nCounts moved to a table.\n")
        code, _, err = self.build()
        self.assertEqual(code, 1)
        self.assertIn("no longer contains the count sentence", err)

    def test_raised_scope_flag_is_caught(self):
        path = os.path.join(self.m8, "receipt.json")
        with open(path, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        document["price_source_qualified"] = True
        write_json(path, document)
        self.build()
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn("scope.money_facing.all_false", self.failing(results))

    def test_mint_mapping_change_is_caught(self):
        path = os.path.join(self.m8, "owner-mac-issuer-mint-observation.json")
        with open(path, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        document["entries"][0]["mint"] = "AAAfixtureMint9999999999999999999999999999"
        write_json(path, document)
        self.build()
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn("invariant.issuer_mints_agree.holds", self.failing(results))

    def test_digest_disagreement_between_files_is_caught(self):
        path = os.path.join(self.m8, "owner-mac-rpc-baseline.json")
        with open(path, "r", encoding="utf-8") as handle:
            document = json.load(handle)
        document["finalized_rpc_response_sha256"] = digest(b"different bytes")
        write_json(path, document)
        self.build()
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn("invariant.digest_agreement_usdc.holds", self.failing(results))

    def test_missing_input_is_unverified_not_pass(self):
        os.remove(os.path.join(self.m8, "receipt.json"))
        code, results, _ = self.results()
        self.assertEqual(code, 0)
        statuses = {entry["id"]: entry["status"] for entry in results["checks"]}
        self.assertEqual(statuses["input.present.receipt"], "unverified")
        self.assertEqual(statuses["inputs.all_present"], "unverified")
        self.assertEqual(statuses["count.declared.rows"], "unverified")
        self.assertEqual(statuses["count.recomputed.rows"], "pass")

    def test_strict_mode_fails_on_unverified(self):
        os.remove(os.path.join(self.m8, "receipt.json"))
        code, _, _ = self.check("--strict")
        self.assertEqual(code, 1)

    def test_supplied_capture_verifies_a_recorded_digest(self):
        capture_dir = os.path.join(self.root, "captures")
        os.makedirs(capture_dir, exist_ok=True)
        with open(os.path.join(capture_dir, "backpack_raw_response.bin"), "wb") as handle:
            handle.write(RAW_RESPONSE)
        code, results, _ = self.results("--capture-dir", capture_dir)
        self.assertEqual(code, 0)
        statuses = {entry["id"]: entry["status"] for entry in results["checks"]}
        self.assertEqual(statuses["digest.sha256.backpack_raw_response"], "pass")
        self.assertEqual(statuses["digest.sha256.capture_usdc_finalized"], "unverified")

    def test_wrong_supplied_capture_fails(self):
        capture_dir = os.path.join(self.root, "captures")
        os.makedirs(capture_dir, exist_ok=True)
        with open(os.path.join(capture_dir, "backpack_raw_response.bin"), "wb") as handle:
            handle.write(b"not the response")
        code, results, _ = self.results("--capture-dir", capture_dir)
        self.assertEqual(code, 1)
        self.assertIn("digest.sha256.backpack_raw_response", self.failing(results))


class GitPin(FixtureCase):
    def commit_fixture(self):
        subprocess.run(["git", "-C", self.root, "init", "-q"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True,
                       capture_output=True)
        subprocess.run(["git", "-C", self.root, "-c", "user.name=fixture",
                        "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture"],
                       check=True, capture_output=True)
        return subprocess.run(["git", "-C", self.root, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()

    def test_pin_blobs_verify_against_the_checkout(self):
        sha = self.commit_fixture()
        code, _, err = self.build(extra=["--pin-commit", sha, "--pin-ref", "fixture"])
        self.assertEqual(code, 0, err)
        code, results, err = self.results("--git-repo", self.root)
        self.assertEqual(code, 0, err)
        statuses = {entry["id"]: entry["status"] for entry in results["checks"]}
        self.assertEqual(statuses["pin.commit.reachable"], "pass")
        self.assertEqual(statuses["pin.blob.backpack_index"], "pass")

    def test_unknown_pin_commit_fails(self):
        self.commit_fixture()
        code, _, err = self.build(extra=["--pin-commit", "0" * 40])
        self.assertEqual(code, 0, err)
        code, results, _ = self.results("--git-repo", self.root)
        self.assertEqual(code, 1)
        self.assertIn("pin.commit.reachable", self.failing(results))

    def test_working_tree_drift_does_not_move_the_pin(self):
        sha = self.commit_fixture()
        self.build(extra=["--pin-commit", sha])
        path = os.path.join(self.m8, "receipt.json")
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        write(path, text + "\n")
        code, results, _ = self.results("--git-repo", self.root)
        self.assertEqual(code, 1)
        failing = self.failing(results)
        self.assertIn("input.sha256.receipt", failing)
        self.assertNotIn("pin.blob.receipt", failing)


class CoverageRegression(FixtureCase):
    """A manifest that drops or changes a record must fail, not pass quietly."""

    def setUp(self):
        super().setUp()
        self.build()

    def edit(self, mutator):
        with open(self.manifest, "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        mutator(manifest)
        write_json(self.manifest, manifest)

    def assert_fails(self, check_id):
        code, results, _ = self.results()
        self.assertEqual(code, 1)
        self.assertIn(check_id, self.failing(results))

    def test_omitted_count_record(self):
        self.edit(lambda m: m["counts"].pop(0))
        self.assert_fails("coverage.counts")

    def test_omitted_invariant_record(self):
        self.edit(lambda m: m["invariants"].pop(0))
        self.assert_fails("coverage.invariants")

    def test_omitted_input_record(self):
        self.edit(lambda m: m["inputs"].pop(0))
        self.assert_fails("coverage.inputs")

    def test_omitted_missing_page_record(self):
        self.edit(lambda m: m["missing_pages"].pop(0))
        self.assert_fails("coverage.missing_pages")

    def test_changed_digest_value(self):
        self.edit(lambda m: m["digests"][0].__setitem__("sha256", "0" * 64))
        self.assert_fails("coverage.digests")

    def test_changed_digest_declaration_path(self):
        self.edit(lambda m: m["digests"][0].__setitem__(
            "declared_in", ["research/percolator-oracle/m8/elsewhere.json#/x"]))
        self.assert_fails("coverage.digests")

    def test_omitted_scope_flag(self):
        self.edit(lambda m: m["scope"]["inventory"].pop(0))
        self.assert_fails("coverage.scope.inventory")

    def test_changed_scope_flag_value(self):
        def flip(manifest):
            for entry in manifest["scope"]["inventory"]:
                if entry["value"] is False:
                    entry["value"] = True
                    return
        self.edit(flip)
        self.assert_fails("coverage.scope.inventory")

    def test_duplicate_count_record(self):
        def duplicate(manifest):
            manifest["counts"].append(json.loads(json.dumps(manifest["counts"][0])))
        self.edit(duplicate)
        self.assert_fails("coverage.counts")

    def test_duplicate_scope_flag_record(self):
        def duplicate(manifest):
            manifest["scope"]["inventory"].append(
                json.loads(json.dumps(manifest["scope"]["inventory"][0])))
        self.edit(duplicate)
        self.assert_fails("coverage.scope.inventory")

    def test_duplicate_missing_page_record(self):
        def duplicate(manifest):
            manifest["missing_pages"].append(json.loads(json.dumps(manifest["missing_pages"][0])))
        self.edit(duplicate)
        self.assert_fails("coverage.missing_pages")

    def test_changed_limitation(self):
        self.edit(lambda m: m["limitations"].pop(0))
        self.assert_fails("coverage.limitations")

    def test_results_do_not_depend_on_the_checkout_path(self):
        second = tempfile.mkdtemp(prefix="po-gp-03-copy-")
        self.addCleanup(shutil.rmtree, second, True)
        shutil.copytree(os.path.join(self.root, M8), os.path.join(second, M8))
        first_results = os.path.join(self.root, "a.json")
        second_results = os.path.join(second, "b.json")
        run(CHECK, "--root", self.root, "--manifest", self.manifest,
            "--write-results", first_results, "--quiet")
        run(CHECK, "--root", second, "--manifest", self.manifest,
            "--write-results", second_results, "--quiet")
        with open(first_results, "rb") as handle:
            first = handle.read()
        with open(second_results, "rb") as handle:
            second_bytes = handle.read()
        self.assertEqual(first, second_bytes)


class BuildGuard(FixtureCase):
    def test_refuses_to_overwrite_on_input_drift(self):
        self.build()
        path = os.path.join(self.m8, "backpack-index.json")
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        write(path, text.replace('"metadata only"', '"metadata only "'))
        code, _, err = self.build(force=False)
        self.assertEqual(code, 3)
        self.assertIn("refusing to overwrite", err)

    def test_missing_input_fails_the_build(self):
        os.remove(os.path.join(self.m8, "receipt.json"))
        code, _, err = self.build()
        self.assertEqual(code, 2)
        self.assertIn("missing pinned input", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
