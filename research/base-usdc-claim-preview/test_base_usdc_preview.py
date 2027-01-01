"""Document/markup checks for the standalone, non-operational mockup."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.labels = []
        self.current_label = None
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "label":
            self.current_label = {"text": "", "inputs": []}
        elif tag == "input" and self.current_label is not None:
            self.current_label["inputs"].append(dict(attrs))
    def handle_data(self, data):
        if self.current_label is not None:
            self.current_label["text"] += data
    def handle_endtag(self, tag):
        if tag == "label" and self.current_label is not None:
            self.labels.append(self.current_label)
            self.current_label = None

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
        self.assertEqual(len(self.audit.labels), 3)
        labeled = {x["text"].strip(): x["inputs"] for x in self.audit.labels}
        self.assertEqual(set(labeled), {"Solana · SOL", "Solana · USDC equivalent", "Base · USDC equivalent (unavailable)"})
        self.assertTrue(all(len(x)==1 for x in labeled.values()))
        base = labeled["Base · USDC equivalent (unavailable)"][0]
        solana = [labeled[k][0] for k in labeled if k.startswith("Solana")]
        self.assertIn("disabled", base)
        self.assertNotIn("checked", base)
        self.assertTrue(all("disabled" not in x for x in solana))
        self.assertEqual(sum("checked" in x for x in solana), 1)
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
    def test_reflow_and_disabled_cursor_styles(self):
        self.assertIn("overflow-wrap:anywhere", self.html)
        self.assertIn("fieldset{min-inline-size:0}", self.html)
        self.assertIn("label:has(input:disabled){cursor:default}", self.html)
    def test_accessible_document(self):
        self.assertIn(("html", {"lang":"en"}), self.audit.tags)
        self.assertEqual(sum(t=="h1" for t,_ in self.audit.tags),1)
        self.assertIn(":focus-visible", self.html)
if __name__ == "__main__":
    unittest.main()
