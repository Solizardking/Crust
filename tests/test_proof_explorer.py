"""The proof passports: states are worked out, bad evidence stops the build, and the page gets only listed bytes."""
import copy
import hashlib
import json
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import proof_explorer as px  # noqa: E402

from studio import gateway, proof_passports  # noqa: E402
from studio.__main__ import LocalHandler  # noqa: E402

DATA = json.loads((ROOT / "site/proofs.json").read_bytes())
ROWS = {p["key"]: p for p in DATA["passports"]}
BOOK = json.loads((ROOT / px.RUNS).read_bytes())
SHALLOW = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT, capture_output=True, text=True).stdout.strip() != "false"


def state(key, check):
    return ROWS[key]["status"][check]["state"]


class Passports(unittest.TestCase):
    @unittest.skipIf(SHALLOW, "the pinned commits need the full history")
    def test_the_file_is_the_one_the_script_builds(self):
        self.assertEqual((ROOT / "site/proofs.json").read_text(encoding="utf-8"), px.encoded())

    def test_shape(self):
        self.assertEqual((DATA["schema"], DATA["count"]), (px.SCHEMA, len(DATA["passports"])))
        self.assertEqual(len({p["id"] for p in DATA["passports"]}), DATA["count"])
        for p in DATA["passports"]:
            with self.subTest(p["key"]):
                self.assertEqual(list(p["status"]), list(px.CHECKS))
                self.assertTrue(all(s["state"] in px.STATES and s["why"] for s in p["status"].values()))
                self.assertEqual(p["not_shown"][-2:], px.ALWAYS)
                self.assertGreater(len(p["not_shown"]), 2)
                self.assertNotIn("verified", p)

    def test_only_the_bytes_or_someone_else_make_a_check_green(self):
        for p in DATA["passports"]:
            for name, s in p["status"].items():
                with self.subTest(p["key"], check=name):
                    if s["state"] == "checked":
                        self.assertIn(name, ("schema_valid", "hash_match"))
                    if s["state"] == "repeated":
                        self.assertEqual(p["adapter"], "catalog")
                        self.assertTrue(any(c["outcome"] == "same_result" and c["by"].lower() != p["author"].lower() for c in p["checks"]))
            self.assertIn(p["status"]["authenticated_state"]["state"], ("not_run", "not_applicable"))

    def test_the_catalog_classes_come_from_its_own_words(self):
        catalog = {r["id"]: r for r in json.loads((ROOT / "site/evidence-catalog.json").read_bytes())["records"]}
        text = {k: " ".join((r["title"], r["claim"], r["result"], r["limit"])) for k, r in catalog.items()}
        for key in px.LEAN:
            self.assertRegex(text[key], "Lean|theorems", key)
        for key in px.BYTES:
            self.assertIn("proved on the compiled program", text[key])
        for key in px.VM:
            self.assertRegex(text[key], "local (Solana )?VM")
        refuted = json.loads((ROOT / "fixtures/crust-c/receipts/v1/quote-refuted.json").read_bytes())
        self.assertEqual(refuted["checker"]["name"], "lean")
        self.assertEqual(state("EV-0002", "kernel_checked_model"), "refuted")
        self.assertEqual(state("EV-0040", "executable_checked"), "unknown")

    def test_one_hash_finds_the_solver_proof_the_lean_proof_and_the_devnet_reading(self):
        a, b = ROWS["checked-debit"], ROWS["exact-canary-lean"]
        self.assertEqual(a["artifact"]["sha256"], b["artifact"]["sha256"])
        self.assertEqual((a["artifact"]["bytes"], b["artifact"]["bytes"]), (232, 232))
        for key in ("checked-debit", "exact-canary-lean"):
            self.assertEqual((state(key, "executable_checked"), state(key, "deployment_bytes_match"), state(key, "independently_replayed")),
                             ("recorded", "observed", "not_run"))

    def test_a_rerun_dies_with_its_evidence(self):
        run = BOOK["runs"][0]
        self.assertTrue(px.runs_for(BOOK, run["evidence_sha256"], run["key"]))
        self.assertEqual(px.runs_for(BOOK, "0" * 64, run["key"]), [])
        self.assertEqual(px.runs_for(BOOK, run["evidence_sha256"], "another"), [])
        with mock.patch.object(px, "ARTIFACTS", px.ARTIFACTS):
            rows = {p["key"]: p for p in px.from_files({**BOOK, "runs": []})}
        self.assertEqual(rows["once-lean"]["status"]["kernel_checked_model"]["state"], "unknown")

    def test_network_bytes(self):
        row = BOOK["deployments"][0]
        self.assertEqual(px.reading(BOOK, row["program"], row["elf_sha256"])[1][0], "observed")
        self.assertEqual(px.reading(BOOK, row["program"], "0" * 64)[1][0], "not_run")
        changed = {"deployments": [{**row, "status": "different"}]}
        self.assertEqual(px.reading(changed, row["program"], row["elf_sha256"])[1][0], "refuted")

    def test_the_id_holds_the_evidence_and_nothing_else(self):
        def make(**changes):
            args = dict(adapter="file", key="k", title="t", kind="model", track="x", claim="c", result="r", author="a", revision="1" * 40,
                        files=[px.evidence("a.lean", "2" * 64, "1" * 40)], state=px.status(), limits=["l"])
            return px.passport(**{**args, **changes})["id"]
        self.assertEqual(make(), make(title="other", runs=[{"at": "later"}]))
        for change in ({"revision": "3" * 40}, {"files": [px.evidence("a.lean", "4" * 64, "1" * 40)]}, {"artifact": {"sha256": "5" * 64}}, {"key": "z"}):
            self.assertNotEqual(make(), make(**change))
        with self.assertRaises(ValueError):
            make(files=[])

    def test_bad_evidence_stops_the_build(self):
        for text in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
            with self.assertRaises(ValueError):
                px.read_json(text)
        for known in ({"schema_valid": ("verified", "yes")}, {"trusted": ("checked", "yes")}, {"hash_match": ("checked", "")}):
            with self.assertRaises(ValueError):
                px.status(**known)
        with self.assertRaises(OSError):
            px.pinned("site/no-such-file.json")
        raw = (ROOT / "verify/receipts/program-proofs.json").read_bytes()
        good = json.loads(raw)
        dropped = copy.deepcopy(good)
        dropped["programs"] = []
        boasted = copy.deepcopy(good)
        boasted["programs"][0]["status"] = "verified"
        for bad in ({**good, "schema": "crust/program-proofs/v2"}, {**good, "limits": []}, dropped, boasted):
            with mock.patch.object(px, "pinned", return_value=(json.dumps(bad).encode(), "1" * 40)), self.assertRaises(ValueError):
                list(px.from_programs(BOOK))
        refuted = copy.deepcopy(good)
        refuted["programs"][0]["status"] = "refuted"
        with mock.patch.object(px, "pinned", return_value=(json.dumps(refuted).encode(), "1" * 40)):
            self.assertEqual(next(px.from_programs(BOOK))["status"]["executable_checked"]["state"], "refuted")
        with mock.patch.object(px, "pinned", return_value=(raw.replace(b"proved", b"proved ", 1), "1" * 40)), self.assertRaises(ValueError):
            list(px.from_sets(BOOK))

    def test_drafts_have_no_status(self):
        for w in DATA["waiting"]:
            self.assertEqual(set(w), {"title", "url", "note"})
            self.assertIn("A draft.", w["note"])

    def test_the_page_never_writes_html(self):
        script, page = ((ROOT / "site" / n).read_text(encoding="utf-8") for n in ("proofs.js", "proofs.html"))
        for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "wallet", "signTransaction", "localStorage"):
            self.assertNotIn(word, script)
        self.assertNotRegex(page, r"<script(?![^>]*src=)|\son\w+=")
        self.assertNotIn("/proofs.html", gateway.INLINE_SCRIPT_PAGES)
        for words in ("Proofs ≠ audits", "It does not say that a program is safe."):
            self.assertIn(words, page)


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.server.public_mode = True
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, host="crust.trade"):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", headers={"Host": host})
        try:
            with urllib.request.urlopen(request) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read(), e.headers

    def test_page_and_data(self):
        status, body, headers = self.get("/proofs")
        self.assertEqual((status, b"proofs.js" in body), (200, True))
        self.assertIn("script-src 'self';", headers["Content-Security-Policy"])
        self.assertEqual(self.get("/proofs.json")[1], (ROOT / "site/proofs.json").read_bytes())

    def test_only_listed_bytes_are_sent(self):
        for key in ("agent_budget", "checked-debit", "exact-canary-lean"):
            e = ROWS[key]["evidence"][0]
            status, body, headers = self.get("/api/proofs/receipt/" + e["sha256"])
            self.assertEqual((status, hashlib.sha256(body).hexdigest(), len(body)), (200, e["sha256"], e["bytes"]))
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        good = ROWS["checked-debit"]["evidence"][0]["sha256"]
        for bad in ("0" * 64, good.upper(), good + "/", good + "?path=/etc/passwd", "../../../etc/passwd", "%2e%2e/README.md", "https://example.com", ""):
            self.assertEqual(self.get("/api/proofs/receipt/" + bad)[0], 404, bad)
        self.assertEqual(self.get("/api/proofs/receipt/" + good, host="amm.crust.trade")[0], 404)

    def test_changed_bytes_are_not_sent(self):
        good = ROWS["checked-debit"]["evidence"][0]["sha256"]
        self.assertIsNotNone(proof_passports.receipt(good))
        for path in ("README.md", "no/such/file", "../outside"):
            with mock.patch.object(proof_passports, "listed", return_value={good: path}):
                self.assertIsNone(proof_passports.receipt(good))
        for bad in (None, 7, good.encode()):
            self.assertIsNone(proof_passports.receipt(bad))


if __name__ == "__main__":
    unittest.main()
