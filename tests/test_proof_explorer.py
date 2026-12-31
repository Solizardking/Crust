"""The proof passports: states are worked out, bad evidence stops the build, and the page gets only listed bytes."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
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
REPLAYS = json.loads((ROOT / px.REPLAYS).read_bytes())
BOOK = {**json.loads((ROOT / px.RUNS).read_bytes()), "replays": REPLAYS}
RECORDS = {r["id"]: r for r in json.loads((ROOT / "site/evidence-catalog.json").read_bytes())["records"]}
# Records that say someone repeated them and pin no receipt at all. An earlier version of the page made them green.
CLAIMS = ("EV-0004", "EV-0009", "EV-0012", "EV-0018", "EV-0019", "EV-0020", "EV-0021", "EV-0022", "EV-0023", "EV-0025", "EV-0026",
          "EV-0040", "EV-0042", "EV-0043")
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
                        self.assertEqual((p["adapter"], name), ("catalog", "independently_replayed"))
                        self.assertIsNone(p["replay"]["withdrawn"])
            self.assertIn(p["status"]["authenticated_state"]["state"], ("not_run", "not_applicable"))

    def test_a_claim_alone_is_never_green(self):
        for key in CLAIMS:
            self.assertEqual(RECORDS[key]["receipts"], [])
            self.assertTrue(any(c["outcome"] == "same_result" for c in RECORDS[key]["checks"]))
            self.assertEqual(state(key, "independently_replayed"), "unknown", key)
            self.assertNotIn("repeated", [s["state"] for s in ROWS[key]["status"].values()], key)
        self.assertEqual([p["key"] for p in DATA["passports"] if p["replay"]], ["EV-0017"])

    def replay(self, record=None, **changes):
        entry = {**REPLAYS["replays"][0], **changes}
        return px.replay_for({"replays": [entry]}, {**RECORDS["EV-0017"], **(record or {})})

    def test_a_replay_must_fit_its_record(self):
        self.assertEqual(self.replay()["by"], "TANGJIE-0212")
        good = REPLAYS["replays"][0]
        for change in ({"revision": "1" * 40}, {"revision": good["revision"][:7]}, {"receipts": []}, {"receipts": ["0" * 64]}, {"artifact_sha256": "0" * 64},
                       {"artifact_sha256": good["artifact_sha256"].upper()}, {"by": "Solizardking"}, {"by": "someone"}, {"tools": []}, {"matched": []},
                       {"tools": ["Z3 9.9.9"]}, {"matched": ["The program uses 72 CU in every lane."]}, {"scope": ""}, {"platform": "Windows"},
                       {"review_url": good["review_url"] + "0"}, {"verified": True}):
            with self.subTest(change), self.assertRaises(ValueError):
                self.replay(**change)
        for path in ("0" * 64, "../runs.json", "/etc/passwd"):
            with self.subTest(path), self.assertRaises((ValueError, OSError)):
                self.replay(review_sha256=path)
        for record in ({"receipts": []}, {"checks": []}, {"author": "tangjie-0212"}, {"kind": "proof"}, {"revision": "2" * 40},
                       {"checks": [{**c, "outcome": "review"} for c in RECORDS["EV-0017"]["checks"]]}):
            with self.subTest(record), self.assertRaises(ValueError):
                self.replay(record)
        with self.assertRaises(ValueError):
            px.replay_for({"replays": [good, good]}, RECORDS["EV-0017"])

    def test_another_review_text_is_refused(self):
        good = REPLAYS["replays"][0]
        review = json.loads((ROOT / px.ARCHIVE / good["review_sha256"]).read_bytes())
        for change in ({"login": "someone"}, {"updated_at": "2026-12-30T00:00:00Z"}, {"body": "Three clean macOS runs matched."}, {"schema": "x"}, {"note": 1}):
            raw = json.dumps({**review, **change}).encode()
            with self.subTest(change), mock.patch.object(Path, "read_bytes", return_value=raw), self.assertRaises(ValueError):
                self.replay(review_sha256=hashlib.sha256(raw).hexdigest())   # a fitting hash doesn't help
            with mock.patch.object(Path, "read_bytes", return_value=raw), self.assertRaises(ValueError):
                self.replay()

    @unittest.skipIf(SHALLOW, "the pinned commits need the full history")
    def test_a_claim_added_to_the_catalog_changes_nothing(self):
        catalog = json.loads((ROOT / "site/evidence-catalog.json").read_bytes())
        for r in catalog["records"]:
            if r["id"] == "EV-0012":
                r.update(receipts=[], checks=[{"by": "independent-lab", "outcome": "same_result", "found": "All good.", "url": "https://example.com"}])
        raw, read = json.dumps(catalog).encode(), Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda p: raw if p.name == "evidence-catalog.json" else read(p)):
            row = next(p for p in px.from_catalog(BOOK) if p["key"] == "EV-0012")
        self.assertEqual({k: s["state"] for k, s in row["status"].items() if k in ("kernel_checked_model", "hash_match", "independently_replayed")},
                         {"hash_match": "not_run", "kernel_checked_model": "recorded", "independently_replayed": "unknown"})
        taken = copy.deepcopy(BOOK)
        taken["replays"]["replays"][0]["withdrawn"] = "The reviewer took it back."
        row = next(p for p in px.from_catalog(taken) if p["key"] == "EV-0017")
        self.assertEqual(row["status"]["independently_replayed"], {"state": "unknown", "why": "The replay by TANGJIE-0212 was withdrawn: The reviewer took it back."})
        for bad in ({"policy": 2}, {"schema": "x"}, {"trusted": True}, {"replays": [{**REPLAYS["replays"][0], "record": "EV-9999"}]}):
            with self.assertRaises(ValueError):
                list(px.from_catalog({**BOOK, "replays": {**REPLAYS, **bad}}))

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

    def test_every_offered_file_arrives_with_its_hash(self):
        offered = {e["sha256"]: e["bytes"] for p in DATA["passports"] for e in p["evidence"] if e["served"]}
        self.assertEqual(len(offered), 42)
        offered.update({p["replay"]["review_sha256"]: p["replay"]["bytes"] for p in DATA["passports"] if p["replay"]})
        self.assertEqual(set(offered), set(proof_passports.listed()))
        for digest, size in offered.items():
            with self.subTest(digest):
                status, body, _ = self.get("/api/proofs/receipt/" + digest)
                self.assertEqual((status, hashlib.sha256(body).hexdigest(), len(body)), (200, digest, size))
                self.assertNotRegex(body.decode(), r"PRIVATE KEY|\bsk-[A-Za-z0-9]{20}|\bghp_|[?&]api[-_]?key=\w|\[(\s*\d{1,3}\s*,){63}\s*\d{1,3}\s*\]")
        self.assertTrue(all(e["served"] for p in DATA["passports"] for e in p["evidence"] if "/Solizardking/Crust/" in e["url"]))

    def test_the_archive_holds_only_what_the_page_names(self):
        folder = ROOT / proof_passports.ARCHIVE
        names = {f.name for f in folder.iterdir()}
        self.assertEqual(names, {f.name for f in folder.iterdir() if f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest() == f.name})
        self.assertLessEqual(names, set(proof_passports.listed()))

    def test_a_link_out_of_the_repository_is_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve() / "repo"
            (root / proof_passports.ARCHIVE).mkdir(parents=True)
            (root.parent / "outside").write_bytes(b"secret")
            digest = hashlib.sha256(b"secret").hexdigest()
            (root / proof_passports.ARCHIVE / digest).symlink_to(root.parent / "outside")
            with mock.patch.object(proof_passports, "ROOT", root), mock.patch.object(proof_passports, "listed", return_value={digest: "../outside"}):
                self.assertIsNone(proof_passports.receipt(digest))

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
