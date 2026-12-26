"""CRUST.md is the public agent onboarding runbook."""
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
import subprocess
import threading
import unittest

from studio.__main__ import LocalHandler

ROOT = Path(__file__).resolve().parents[1]
ROOT_MD = ROOT / "CRUST.md"
SITE_MD = ROOT / "site" / "CRUST.md"
ROBOTS = ROOT / "site" / "robots.txt"
REQUIRED_HEADINGS = (
    "# Crust agent onboarding",
    "## One-shot pipeline",
    "## Where to work",
    "## Crust language & CLI quick reference",
    "## Operating rules for a Crust agent",
    "## Required final report",
)
REQUIRED_MARKERS = (
    "PIN=41ac10eaec24449a03c206cd5fa4c7205aeb2c7b",
    "ELF_SHA=3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793",
    "rustup run 1.97.1 cargo --version",
    "leanprover/lean4:v4.36.0",
    "Onboard as my Crust agent.",
)


class CrustMarkdownFileTests(unittest.TestCase):
    def test_root_and_site_copies_are_byte_identical(self):
        root = ROOT_MD.read_bytes()
        self.assertEqual(root, SITE_MD.read_bytes())
        text = root.decode("utf-8")
        for heading in REQUIRED_HEADINGS:
            self.assertIn(heading, text)
        for marker in REQUIRED_MARKERS:
            self.assertIn(marker, text)

    def test_no_tracked_paths_differ_only_by_case(self):
        # A second site/crust.md beside site/CRUST.md checked out as one file on
        # macOS and Windows, so the gateway lost /CRUST.md there. /crust.md is an alias.
        run = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True)
        if run.returncode:
            self.skipTest("not a git checkout")
        seen = {}
        for path in run.stdout.splitlines():
            other = seen.setdefault(path.lower(), path)
            self.assertEqual(other, path, f"{other} and {path} differ only by case")

    def test_robots_allows_onboarding_runbook(self):
        robots = ROBOTS.read_text(encoding="utf-8")
        self.assertIn("Allow: /CRUST.md", robots)
        self.assertIn("Allow: /crust.md", robots)
        self.assertIn("User-agent: GPTBot", robots)
        gpt = robots.split("User-agent: GPTBot", 1)[1].split("User-agent:", 1)[0]
        self.assertIn("Allow: /CRUST.md", gpt)
        self.assertIn("Allow: /crust.md", gpt)


class CrustMarkdownHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()

    def get(self, path):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    def test_crust_md_routes_serve_root_runbook(self):
        expected = ROOT_MD.read_bytes()
        for path in ("/CRUST.md", "/crust.md"):
            with self.subTest(path=path):
                status, body, headers = self.get(path)
                self.assertEqual(status, 200)
                self.assertEqual(headers.get("Content-Type"), "text/markdown; charset=utf-8")
                self.assertEqual(body, expected)
                text = body.decode("utf-8")
                for heading in REQUIRED_HEADINGS:
                    self.assertIn(heading, text)
                self.assertIn("## One-shot pipeline", text)
                self.assertIn("ctc1-preview --out-dir", text)


if __name__ == "__main__":
    unittest.main()
