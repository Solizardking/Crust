import re
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import site_routes  # noqa: E402
from studio import gateway  # noqa: E402
from studio.__main__ import LocalHandler  # noqa: E402

SITE = ROOT / "site"
OURS = {"crust.trade", "amm.crust.trade", "benchmarks.crust.trade"}      # hosts this repository serves


class RegistryTests(unittest.TestCase):
    data = site_routes.load()

    def test_pages_and_sitemap_match_the_registry(self):
        for name, text in site_routes.wanted(self.data).items():
            with self.subTest(file=name):
                self.assertEqual((SITE / name).read_text(encoding="utf-8"), text)

    def test_every_page_is_listed(self):
        listed = {r.get("file") for r in site_routes.routes(self.data)}
        self.assertEqual({p.name for p in SITE.glob("*.html")} - listed, {"404.html"})

    def test_bad_registries_are_refused(self):
        good = (SITE / "routes.json").read_text(encoding="utf-8")
        for old, new in (('"status": "down"', '"status": "fine"'), ('"title": "Perps"', '"titel": "Perps"'),
                         ('https://launch.crust.trade/', 'https://crust.trade.evil.example/'),
                         ('"title": "Swap"', '"title": "Perps"'), ('"title": "Swap"', '"title": "Swap", "title": "x"'),
                         (', "why_no_bar": "fills the whole screen"', ''), ("site-routes/v1", "site-routes/v2")):
            with self.subTest(new=new), tempfile.TemporaryDirectory() as tmp:
                self.assertIn(old, good)
                path = Path(tmp) / "routes.json"
                path.write_text(good.replace(old, new, 1), encoding="utf-8")
                self.assertRaises(ValueError, site_routes.load, path)

    def test_previews_and_dead_sites_are_not_offered(self):
        xml = (SITE / "sitemap.xml").read_text(encoding="utf-8")
        for r in site_routes.routes(self.data):
            self.assertEqual(f"<loc>{r['url']}</loc>" in xml,
                             r["status"] in ("live", "devnet") and "crust.trade" in r["url"], r["title"])
            if r["status"] == "preview":
                self.assertIn('<meta name="robots" content="noindex">', (SITE / r["file"]).read_text(encoding="utf-8"))
            if r["status"] == "down":
                for page in SITE.glob("*.html"):
                    self.assertNotIn(f'href="{r["url"].rstrip("/")}', page.read_text(encoding="utf-8"), page.name)

    def test_fragments_point_at_something(self):
        ids = {p.name: set(re.findall(r'\bid="([^"]+)"', p.read_text(encoding="utf-8"))) for p in SITE.glob("*.html")}
        for page in SITE.glob("*.html"):
            for target, frag in re.findall(r'href="(?:https://crust\.trade)?(/?[\w-]*(?:\.html)?)#([\w-]+)"',
                                           page.read_text(encoding="utf-8")):
                name = page.name if not target else "index.html" if target == "/" else target.lstrip("/")
                name = name if name.endswith(".html") else name + ".html"
                with self.subTest(page=page.name, link=f"{target}#{frag}"):
                    self.assertIn(frag, ids[name])


class InlineScriptTests(unittest.TestCase):
    def test_no_inline_script_that_the_policy_blocks(self):
        """The Devnet programs page once had one: the page opened, and its search did nothing."""
        for page in SITE.glob("*.html"):
            if "/" + page.name not in gateway.INLINE_SCRIPT_PAGES:
                self.assertNotRegex(page.read_text(encoding="utf-8"), r"<script(?![^>]*(?:src=|application/))[^>]*>", page.name)


class ServedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.server.public_mode = True
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, host, path):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            conn.request("GET", path, headers={"Host": host})
            res = conn.getresponse()
            return res.status, res.read(), res.headers
        finally:
            conn.close()

    def test_every_listed_page_opens_with_the_menu_style(self):
        for r in site_routes.routes(site_routes.load()):
            url = urlsplit(r["url"])
            if url.netloc not in OURS or r["status"] == "down":
                continue
            with self.subTest(url=r["url"]):
                status, body, _ = self.get(url.netloc, url.path)
                self.assertEqual((status, body), (200, (SITE / r["file"]).read_bytes()))
                if b"/routes.css" in body:
                    status, _, headers = self.get(url.netloc, "/routes.css")
                    self.assertEqual((status, headers["Content-Type"]), (200, "text/css; charset=utf-8"))

    def test_unknown_pages_are_real_404s(self):
        for path in ("/quantum", "/docs", "/nope", "/start/x", "/routes", "/index.html/x"):
            with self.subTest(path=path):
                self.assertEqual(self.get("crust.trade", path)[0], 404)


if __name__ == "__main__":
    unittest.main()
