"""Document/markup checks for the standalone, non-operational mockup."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

class TestPreview(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "base-usdc-preview.html").read_text()
        self.audit = Audit()
        self.audit.feed(self.html)
    def test_no_claim_submission(self):
        self.assertFalse(any(t in {"form", "button", "script", "iframe", "link"} for t, _ in self.audit.tags))
    def test_network_choices_only(self):
        inputs = [a for t, a in self.audit.tags if t == "input"]
        self.assertEqual(len(inputs), 3)
        self.assertTrue(all(x["type"] == "radio" for x in inputs))
        self.assertEqual(sum("disabled" in x for x in inputs), 1)
    def test_explicit_disabled(self):
        self.assertIn("Base · USDC equivalent — not available", self.html)
        self.assertIn("not a claim form", self.html)
    def test_no_address_collection(self):
        self.assertNotIn("type=\"text\"", self.html)
        self.assertNotIn("type=\"email\"", self.html)
    def test_no_external_assets(self):
        self.assertFalse(any(any(k in a for k in ("src", "href", "action")) for _, a in self.audit.tags))
    def test_privacy_existing_terms(self):
        self.assertIn("Never post payout addresses", self.html)
        self.assertIn("Existing accepted rewards and approved addresses remain unchanged", self.html)
    def test_accessible_document(self):
        self.assertIn(("html", {"lang":"en"}), self.audit.tags)
        self.assertEqual(sum(t=="h1" for t,_ in self.audit.tags),1)
        self.assertIn(":focus-visible", self.html)
if __name__ == "__main__":
    unittest.main()
