"""Generator tests for the Creator Spotlight evidence file. Run: python3 -m unittest tests/test_spotlight_generator.py"""
import importlib.util
import io
import json
import tempfile
from unittest.mock import patch
import unittest
from pathlib import Path
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_spotlight", ROOT / "scripts" / "build_spotlight.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


class FakeResp(io.BytesIO):
    def __init__(self, body, status=200, headers=None):
        super().__init__(body)
        self.status = status
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((ROOT / "bounties/ledger.json").read_bytes())
        cls.directory = json.loads((ROOT / "site/contributors.json").read_bytes())
        cls.cache = json.loads((ROOT / "contributors/spotlight-github-cache.json").read_bytes())

    def test_committed_output_is_current_offline(self):
        data = bs.build(self.ledger, self.directory, self.cache)
        self.assertEqual((ROOT / "site/spotlight.json").read_text(encoding="utf-8"), bs.dumps(data))

    def test_public_version_tracks_receipt_changes_without_private_fields(self):
        version = bs.public_ledger_version(self.ledger)
        self.assertEqual(self.directory["ledger_version"], version)
        altered = json.loads(json.dumps(self.ledger))
        slot = next(s for s in altered["slots"] if s.get("contributor") and s["status"] == "accepted")
        slot["note"] = "private-field mutation"
        self.assertEqual(bs.public_ledger_version(altered), version)
        slot["pr_url"] = "https://github.com/Solizardking/Crust/pull/9999"
        self.assertNotEqual(bs.public_ledger_version(altered), version)

    def test_deterministic(self):
        a = bs.dumps(bs.build(self.ledger, self.directory, self.cache))
        b = bs.dumps(bs.build(self.ledger, self.directory, self.cache))
        self.assertEqual(a, b)

    def test_only_public_fields(self):
        data = bs.build(self.ledger, self.directory, self.cache)
        text = json.dumps(data)
        for key in ("contributor_x", "tx_signature", "paid_at", "paid_asset", "paid_amount", "stage", "note", "wallet"):
            self.assertNotIn('"%s"' % key, text)
        for c in data["contributors"]:
            self.assertLessEqual(set(c), {"github", "github_id", "slots", "community_entries"})

    def test_duplicate_slot_ids_counted_once(self):
        ledger = json.loads(json.dumps(self.ledger))
        slot = next(s for s in ledger["slots"] if s.get("contributor") and s["status"] == "accepted")
        ledger["slots"].append(dict(slot))
        data = bs.build(ledger, self.directory, self.cache)
        ids = [s["slot_id"] for c in data["contributors"] for s in c["slots"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_url_allowlist(self):
        self.assertEqual(bs.public_pr("https://github.com/Solizardking/Crust/pull/5"), "https://github.com/Solizardking/Crust/pull/5")
        for bad in ("javascript:alert(1)", "https://github.com/evil/Crust/pull/5", "https://github.com/Solizardking/secret/pull/5",
                    "http://github.com/Solizardking/Crust/pull/5", "https://github.com/Solizardking/Crust/pull/5?a=b"):
            self.assertIsNone(bs.public_pr(bad), bad)
        self.assertIsNone(bs.public_link("https://github.com/Solizardking/Crust/issues/1#evil"))

    def test_github_429_backs_off_then_marks_partial(self):
        calls = []
        sleeps = []

        def opener(req, timeout=0):
            calls.append(req.full_url)
            self.assertIsNone(req.get_header("Authorization"))
            raise HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "1"}, None)

        f = bs.Fetcher(opener=opener, sleep=sleeps.append)
        cache = bs.refresh_cache({"Crust"}, f)
        self.assertFalse(cache["complete"])
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [1.0, 1.0])
        data = bs.build(self.ledger, self.directory, cache)
        self.assertEqual(data["sources"]["github"]["status"], "partial")
        states = {s["pr"]["github"] for c in data["contributors"] for s in c["slots"] if "pr" in s}
        self.assertEqual(states, {"unknown"})

    def test_request_budget_is_bounded(self):
        def opener(req, timeout=0):
            return FakeResp(json.dumps([{"number": i + 1, "state": "closed", "merged_at": "2026-12-01T00:00:00Z", "user": {"login": "a"}} for i in range(100)]).encode())

        f = bs.Fetcher(max_requests=2, opener=opener, sleep=lambda s: None)
        cache = bs.refresh_cache({"Crust"}, f)
        self.assertLessEqual(f.requests, 2)
        self.assertFalse(cache["complete"])

    def test_sync_refresh_keeps_offline_check_deterministic_and_marks_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.json"
            stale = dict(self.cache, fetched_at="2020-01-01T00:00:00Z")
            path.write_text(bs.dumps(stale), encoding="utf-8")
            failed = {"schema": "crust/spotlight-github-cache/v1",
                      "fetched_at": bs.now_iso(), "authenticated": False,
                      "requests": 3, "complete": False, "errors": ["Crust: HTTPError"], "pulls": {}}
            with patch.object(bs, "CACHE_PATH", path), patch.object(bs, "refresh_cache", return_value=failed) as refresh:
                self.assertEqual(bs.cached_evidence(self.ledger), stale)
                refresh.assert_not_called()
                cache = bs.cached_evidence(self.ledger, refresh=True)
                self.assertEqual(cache, failed)
                self.assertEqual(json.loads(path.read_bytes()), failed)
                self.assertEqual(bs.cached_evidence(self.ledger, refresh=True), failed)
                refresh.assert_called_once()
                self.assertEqual(bs.build(self.ledger, self.directory, cache)["sources"]["github"]["status"], "partial")

    def test_no_cache_means_unknown_merge_state(self):
        data = bs.build(self.ledger, self.directory, None)
        self.assertEqual(data["sources"]["github"]["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
