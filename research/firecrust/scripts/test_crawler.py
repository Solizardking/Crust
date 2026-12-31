import json
import sqlite3
import unittest

import crawler as c


class FakeEngine:
    identity = "a" * 64
    def __init__(self, links=None):
        self.links = links or {}
        self.calls = []
    def extract(self, url, raw, max_input, max_output, remaining):
        self.calls.append(url)
        markdown = raw
        links = [{"href": href} for href in self.links.get(url, [])]
        return markdown, {
            "schema": "crust/firecrust/receipt/v1", "mode": "offline_fixture", "status": "verified",
            "source": {"raw_bytes": len(raw), "raw_sha256": c.digest(raw), "final_url": url},
            "artifact": {"binary_sha256": self.identity}, "policy": {"network": "off"},
            "output": {"content_sha256": c.digest(markdown), "content_bytes": len(markdown),
                       "links_sha256": c.digest(c.canonical(links))}, "links": links,
        }


ROOT = "https://docs.example.org"
SEED = ROOT + "/"
DATA = c.canonical({"pages": {SEED: "seed", ROOT + "/a": "alpha", ROOT + "/b": "beta"},
                    "robots": {ROOT: [["disallow", "/b"]]}})
LINKS = {SEED: [ROOT + "/a#one", ROOT + "/a#two", ROOT + "/b", "https://other.example.org/",
                ROOT + "/secret?token=redacted", "http://127.0.0.1/"], ROOT + "/a": [SEED]}


def cfg(pages=20, depth=2, size=100):
    return c.config(SEED, None, pages, depth, size, 64, 64, 60)


class CrawlTests(unittest.TestCase):
    def test_resume_same_as_uninterrupted(self):
        db = sqlite3.connect(":memory:")
        engine = FakeEngine(LINKS)
        part = c.run(db, DATA, cfg(), engine, steps=1)
        self.assertEqual(len(part["journal"]), 1)
        result = c.run(db, DATA, cfg(), engine)
        all_at_once = c.run(sqlite3.connect(":memory:"), DATA, cfg(), FakeEngine(LINKS))
        self.assertEqual(result, all_at_once)
        self.assertEqual([e["reason"] for e in result["journal"]], ["verified", "verified", "robots_refused_or_missing"])
        self.assertEqual(result["bytes"], 9)
        self.assertNotIn(ROOT + "/b", engine.calls)
        self.assertEqual({r["reason"] for r in result["journal"][0]["refused_links"]},
                         {"duplicate", "origin_refused", "query_refused", "non_dns_host"})

    def test_tamper_even_with_new_hash(self):
        db = sqlite3.connect(":memory:")
        engine = FakeEngine(LINKS)
        part = c.run(db, DATA, cfg(), engine, steps=1)
        event = part["journal"][0]
        event["markdown"] = "forged"
        event["markdown_sha256"] = c.digest(b"forged")
        event.pop("event_sha256")
        event["event_sha256"] = c.digest(c.canonical(event))
        db.execute("UPDATE crawler SET state=?", (c.canonical(part),))
        db.commit()
        with self.assertRaisesRegex(ValueError, "replay mismatch"):
            c.run(db, DATA, cfg(), engine)

    def test_changed_policy_or_fixture(self):
        db = sqlite3.connect(":memory:")
        engine = FakeEngine(LINKS)
        c.run(db, DATA, cfg(), engine, steps=1)
        for data, config in [(DATA, cfg(depth=1)), (DATA + b" ", cfg())]:
            with self.assertRaisesRegex(ValueError, "mismatch"):
                c.run(db, data, config, engine)

    def test_page_depth_and_bytes(self):
        for config, count, total in [(cfg(pages=1), 1, 4), (cfg(depth=0), 1, 4), (cfg(size=4), 3, 4)]:
            out = c.run(sqlite3.connect(":memory:"), DATA, config, FakeEngine(LINKS))
            self.assertEqual(len(out["journal"]), count)
            self.assertEqual(out["bytes"], total)

    def test_missing_fixture_robots(self):
        out = c.run(sqlite3.connect(":memory:"), c.canonical({"pages": {SEED: "seed"}, "robots": {}}),
                    cfg(), FakeEngine())
        self.assertEqual(out["journal"][0]["reason"], "robots_refused_or_missing")

    def test_invalid_url_scope(self):
        for u in ("file:///tmp/secret", "https://user:pass@docs.example.org",
                  "https://docs.example.org:8443/", "https://docs.example.org/%2e%2e/",
                  "http://127.1/", "http://2130706433/", "https://[::1]/",
                  "https://internal.local/", "https://docs.example.org/?x=y",
                  "https://docs.example.org/a/../b", "https://docs.example.org\\@other.example.org/"):
            with self.subTest(u=u), self.assertRaises(ValueError):
                c.normalize(u)
        self.assertEqual(c.normalize("HTTPS://DOCS.EXAMPLE.ORG:443/a#x"), ROOT + "/a")

    def test_failed_transition_rolls_back(self):
        db = sqlite3.connect(":memory:")
        engine = FakeEngine(LINKS)
        original = engine.extract
        engine.extract = lambda *a: (_ for _ in ()).throw(RuntimeError("interrupted"))
        with self.assertRaises(RuntimeError):
            c.run(db, DATA, cfg(), engine)
        engine.extract = original
        state = c.run(db, DATA, cfg(), engine)
        self.assertEqual(len(state["journal"]), 3)

    def test_fake_receipt_hash_refused(self):
        engine = FakeEngine(LINKS)
        original = engine.extract
        def tamper(*a):
            md, receipt = original(*a)
            receipt["source"]["raw_sha256"] = "wrong"
            return md, receipt
        engine.extract = tamper
        with self.assertRaisesRegex(ValueError, "unverified"):
            c.run(sqlite3.connect(":memory:"), DATA, cfg(), engine)

    def test_deadline_persists(self):
        db = sqlite3.connect(":memory:")
        engine = FakeEngine(LINKS)
        c.run(db, DATA, cfg(), engine, steps=1, wall=lambda: 100)
        with self.assertRaisesRegex(ValueError, "bounds"):
            c.run(db, DATA, cfg(), engine, wall=lambda: 161)


if __name__ == "__main__":
    unittest.main()
