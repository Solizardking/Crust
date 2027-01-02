"""The Proof Foundry: one program from source to passport, the Crust402 workbench, and the preview page that shows both."""
from dataclasses import replace
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sdk/python"), str(ROOT / "research/foundry")]
import golden  # noqa: E402
import source_commit  # noqa: E402
import workbench  # noqa: E402
from crust_sdk.app import SYSTEM_PROGRAM, AccountMeta, Instruction, address_bytes  # noqa: E402
from research.cv14.m1.bank import Account, Transaction, Unsupported  # noqa: E402
from research.foundry.bank import AssignBank  # noqa: E402
from studio import foundry  # noqa: E402

KIT, LAB = foundry.EVIDENCE / "pay_once", foundry.EVIDENCE / "crust402"
sha = lambda data: sha256(data).hexdigest()  # noqa: E731


class RecordedTests(unittest.TestCase):
    """What is in evidence/foundry fits the files beside it, and says no more than was done."""

    def test_the_passport_belongs_to_the_files_and_the_receipt_to_the_scripts(self):
        receipt = json.loads((KIT / "receipt.json").read_bytes())
        made = golden.passport((KIT / "pay_once.crust").read_bytes(), (KIT / "pay_once.so").read_bytes(), (KIT / "proof.json").read_bytes(), receipt, (KIT / "receipt.json").read_bytes())
        self.assertEqual(made, json.loads((KIT / "passport.json").read_bytes()))
        for file, wanted in {**receipt["files"], **receipt["steps"]["lean"]["files"], **receipt["steps"]["build"]["compiler_sha256"]}.items():
            self.assertEqual(sha((ROOT / file).read_bytes()), wanted, file)
        self.assertEqual((ROOT / golden.PROGRAM).read_bytes(), (KIT / "pay_once.crust").read_bytes())

    def test_the_old_passport_is_inside_unchanged(self):
        made = json.loads((KIT / "passport.json").read_bytes())
        extra = made.pop("foundry")
        self.assertEqual(made, golden.make_passport(*((KIT / f).read_bytes() for f in ("pay_once.crust", "pay_once.so", "proof.json"))))
        self.assertEqual(extra["security_review"], "NOT AUDITED")

    def test_nobody_calls_it_independent(self):
        receipt, card = (json.loads((folder / file).read_bytes()) for folder, file in ((KIT, "receipt.json"), (LAB, "workbench-passport.json")))
        self.assertEqual(receipt["steps"]["second_person"]["status"], "not_run")
        self.assertEqual({row["status"] for row in receipt["steps"].values()}, {"checked", "not_run"})
        self.assertEqual((card["status"], card["independent_replay"], card["recorded_network"], card["proof_verified_by_passport"]), ("SIMULATED", "not_run", "NOT RUN", False))

    def test_the_build_and_the_bank_say_the_same_again(self):
        receipt = json.loads((KIT / "receipt.json").read_bytes())
        made = golden.compile_program((ROOT / golden.PROGRAM).read_text())
        self.assertEqual(made.elf, (KIT / "pay_once.so").read_bytes())
        genesis, programs, blocks, lives = golden.corpus(golden.App(golden.idl(made.program), golden.PROGRAM_ID), made.elf)
        chain = golden.Chain(genesis, golden.m4.CONFIG, {}, golden.ledger.LEADER, golden.ledger.blockhash(0))
        chain.bank = AssignBank(genesis, golden.m4.CONFIG, programs)
        self.assertEqual(golden.m4.facts_sha256(golden.m4.run(chain, blocks, only_included=True)), receipt["steps"]["agave"]["facts_sha256"])
        self.assertEqual(sha(json.dumps(lives, separators=(",", ":")).encode()), receipt["steps"]["crust_bank"]["corpus_sha256"])

    @unittest.skipUnless(shutil.which("lean"), "needs Lean 4.36.0")
    def test_lean_accepts_the_model_without_new_axioms(self):
        try:
            _, axioms, rows = golden.lean([list(golden.life(0))])
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(axioms, json.loads((KIT / "receipt.json").read_bytes())["steps"]["lean"]["theorems"])
        self.assertEqual(len(rows[0]), golden.CALLS)


class AssignTests(unittest.TestCase):
    """The bank does one case of Assign, and stops at every other."""

    def one(self, signer=True, writable=True, owner=None, **more):
        who, pays, program = (golden.name(f"assign {x}") for x in ("who", "pays", "program"))
        bank = AssignBank({who: replace(Account(10**9), **more), pays: Account(10**9)}, golden.m4.CONFIG, {})
        made = Instruction(SYSTEM_PROGRAM, (AccountMeta(who, signer, writable),), b"\1\0\0\0" + address_bytes(owner or program))
        return bank, who, program, bank.execute(Transaction(pays, (made,)))

    def test_the_supported_case(self):
        bank, who, program, outcome = self.one()
        self.assertIsNone(outcome.error)
        self.assertEqual(bank.get(who).owner, program)

    def test_everything_else_stops(self):
        for more in ({"signer": False}, {"writable": False}, {"owner": SYSTEM_PROGRAM}, {"data": b"\1"}):
            with self.subTest(more), self.assertRaises(Unsupported):
                self.one(**more)


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lines = (LAB / "journal.jsonl").read_bytes().splitlines(keepends=True)

    def read(self, raw):
        path = self.folder / "j.jsonl"
        path.write_bytes(raw)
        return workbench.Journal(path, workbench.S.Rules(0, workbench.SERVICE, 0, workbench.MOST), workbench.PERMISSION)

    def test_a_cut_at_any_byte_keeps_the_whole_lines_and_names_the_rest(self):
        raw, whole = b"".join(self.lines), 0
        for at in range(0, len(raw) + 1, 37):
            book, whole = self.read(raw[:at]), raw[:at].count(b"\n")
            self.assertEqual((len(book.events), book.incomplete), (whole, raw[:at].rsplit(b"\n", 1)[-1]))
            if book.incomplete:
                with self.assertRaises(ValueError):
                    book.write("deliver", 1)
                self.assertEqual(len(book.repair().events), whole)
                self.assertFalse(book.incomplete)

    def test_a_line_twice_counts_once(self):
        for n in range(len(self.lines)):
            book = self.read(b"".join(self.lines[:n + 1] + self.lines[n:]))
            self.assertEqual((book.twice, book.service.numbers()), (1, self.read(b"".join(self.lines)).service.numbers()))

    def test_a_changed_or_missing_line_stops(self):
        for n in range(len(self.lines) - 1):
            for changed in (self.lines[:n] + self.lines[n + 1:], [*self.lines[:n], self.lines[n].replace(b'"answer":', b'"answer": '), *self.lines[n + 1:]], [*self.lines[:n], self.lines[n + 1], self.lines[n], *self.lines[n + 2:]]):
                with self.subTest(n), self.assertRaises(ValueError):
                    self.read(b"".join(changed))

    def test_an_answer_that_the_rules_do_not_give_stops(self):
        row = json.loads(self.lines[-1])
        row["answer"] += 1
        with self.assertRaises(ValueError):
            self.read(b"".join(self.lines[:-1]) + json.dumps(row).encode() + b"\n")


class WorkbenchTests(unittest.TestCase):
    def test_it_makes_the_same_files_again(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt = workbench.run(Path(folder))
            if receipt["sdk"]["instructions_compared"] == "NOT RUN":
                self.skipTest("needs Node that reads TypeScript")
            for file in source_commit.MADE:
                self.assertEqual((Path(folder) / file).read_bytes(), (LAB / file).read_bytes(), file)
        books = receipt["books"]
        self.assertEqual(books["paid_says_the_program"], books["handed_over_or_settled"] + books["paid_but_for_no_invoice"])
        self.assertEqual([i["stage"] for i in receipt["invoices"]], [workbench.S.DELIVERED, workbench.S.RELEASED, workbench.S.WAITING])


class SourceCommitTests(unittest.TestCase):
    """The second passport names the commit, and that commit alone makes the same payment."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "lab"
        shutil.copytree(LAB, self.folder)
        self.card = json.loads((LAB / source_commit.NAME).read_bytes())

    def test_it_is_the_first_passport_and_four_more_things(self):
        first = json.loads((LAB / "workbench-passport.json").read_bytes())
        self.assertEqual({k: self.card[k] for k in first}, first)
        self.assertEqual(set(self.card) - set(first), {"journal_sha256", "source", "not_verified", "earlier_passport_sha256"})
        self.assertEqual(self.card, source_commit.passport(LAB, self.card["source"]["commit"]))

    def test_that_commit_makes_the_same_files(self):
        try:
            self.assertEqual(source_commit.check(LAB), [])
        except source_commit.NotChecked as why:
            self.skipTest(str(why))

    def test_a_changed_passport_is_named(self):
        for key, value in (("journal_sha256", "0" * 64), ("not_verified", ""), ("independent_replay", "checked"), ("elf_sha256", "0" * 64)):
            (self.folder / source_commit.NAME).write_text(json.dumps({**self.card, key: value}))
            self.assertEqual(source_commit.check(self.folder), [source_commit.NAME], key)

    def test_a_changed_story_is_named_also_with_new_hashes(self):
        receipt = json.loads((self.folder / "workbench.json").read_bytes())
        receipt["books"]["left"] += 1
        raw = workbench.G.dump(receipt).encode()
        (self.folder / "workbench.json").write_bytes(raw)
        with self.assertRaises(ValueError):
            source_commit.check(self.folder)
        first = {**json.loads((self.folder / "workbench-passport.json").read_bytes()), "receipt_sha256": sha(raw)}
        (self.folder / "workbench-passport.json").write_text(workbench.G.dump(first))
        (self.folder / source_commit.NAME).write_text(workbench.G.dump(source_commit.passport(self.folder, self.card["source"]["commit"])))
        try:
            self.assertEqual(source_commit.check(self.folder), ["workbench.json", "workbench-passport.json"])
        except source_commit.NotChecked as why:
            self.skipTest(str(why))

    def test_a_commit_that_is_not_here_is_no_answer(self):
        (self.folder / source_commit.NAME).write_text(json.dumps(source_commit.passport(self.folder, "0" * 40)))
        with self.assertRaises(source_commit.NotChecked):
            source_commit.check(self.folder)

    def test_only_a_whole_commit_name_counts(self):
        for name in ("main", "9c13131a", "--output=x", "", self.card["source"]["commit"] + "\n", self.card["source"]["commit"].upper()):
            with self.assertRaises(ValueError):
                source_commit.passport(LAB, name)


class AgentTests(unittest.TestCase):
    """The same files through the read-only tools that agents already have."""

    def ask(self, tool, **arguments):
        from studio import hub
        status, out = hub.mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}, client="foundry-test")
        self.assertEqual(status, 200)
        return out

    def test_an_agent_finds_the_receipts_and_checks_their_hashes(self):
        for name, file in (("foundry-pay-once", KIT / "receipt.json"), ("crust402-workbench", LAB / "workbench.json")):
            said = self.ask("crust_artifact_integrity", artifact_id=name, sha256=sha(file.read_bytes()))["result"]["structuredContent"]
            self.assertTrue(said["read_only"])
            self.assertEqual((said["status"], said["artifact"]["bytes"], said["artifact"]["checked_proof"]), ("digest_match", file.stat().st_size, False))
            self.assertEqual(self.ask("crust_artifact_integrity", artifact_id=name, sha256="0" * 64)["result"]["structuredContent"]["status"], "digest_mismatch")

    def test_an_unknown_id_is_an_error_and_not_an_answer(self):
        out = self.ask("crust_artifact_integrity", artifact_id="foundry-pay-twice", sha256="0" * 64)
        self.assertTrue(out.get("error") or out["result"]["isError"], out)


class PageTests(unittest.TestCase):
    def test_every_file_has_the_hash_of_the_index(self):
        index = foundry.index()
        for kit, row in index["kits"].items():
            for file, said in row["files"].items():
                status, body, _ = foundry.respond(f"/foundry/evidence/{kit}/{file}", True)
                self.assertEqual((status, sha(body), len(body)), (200, said["sha256"], said["bytes"]), file)
            self.assertEqual(foundry.passport(row["passport_id"])["kit"], kit)
            for id, file in row["earlier"].items():
                self.assertEqual((foundry.passport(id)["kit"], foundry.passport(id)["passport"]), (kit, json.loads((foundry.EVIDENCE / kit / file).read_bytes())))

    def test_the_first_payment_passport_is_still_found(self):
        self.assertEqual(foundry.passport("dcce2dd7993a161aad07f06152c2cfe486a8ac33dea22a7223de68443d3126d3")["kit"], "crust402")

    def test_an_address_by_hash_gives_that_file_or_nothing(self):
        for kit in foundry.index()["kits"].values():
            for row in kit["files"].values():
                status, data, _ = foundry.respond(f"/foundry/sha256/{row['sha256']}", True)
                self.assertEqual((status, sha256(data).hexdigest()), (200, row["sha256"]))
                self.assertEqual(foundry.respond(f"/foundry/sha256/{row['sha256']}", False)[0], 401)
        for wrong in ("0" * 64, "", "../receipt.json", "/foundry/evidence/pay_once/receipt.json"):
            self.assertEqual(foundry.respond(f"/foundry/sha256/{wrong}", True)[0], 404)

    def test_an_unknown_id_has_no_evidence(self):
        for wrong in ("", "0" * 64, "pay_once", foundry.index()["kits"]["pay_once"]["passport_id"].upper(), None):
            self.assertIsNone(foundry.passport(wrong))

    def test_only_listed_files_are_served_and_a_stranger_gets_no_evidence(self):
        for path in ("/foundry/../README.md", "/foundry/evidence/pay_once/../attempts.json", "/foundry/evidence/pay_once", "/foundry/%2e%2e/README.md", "/foundry/foundry.py"):
            self.assertEqual(foundry.respond(path, True)[0], 404, path)
        for path in ("/foundry", "/foundry/index.json", "/foundry/foundry.js", "/foundry/evidence/pay_once/receipt.json", "/foundry/none"):
            status, body, _ = foundry.respond(path, False)
            self.assertEqual((status, b"Sign in with GitHub" in body), (401, True), path)

    def test_the_server_asks_for_a_sign_in_only_when_hosted(self):
        from studio import __main__ as studio

        class Quiet(studio.LocalHandler):
            log_message = lambda *_: None  # noqa: E731
        server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()

        def get(path, **headers):
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", headers=headers)
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10) as r:
                    return r.status, r.headers
            except urllib.error.HTTPError as error:
                return error.code, error.headers
        status, headers = get("/foundry")
        self.assertEqual(status, 200)
        self.assertIn("default-src 'none'; script-src 'self'", headers["Content-Security-Policy"])
        server.public_mode = True
        with patch.object(studio, "get_oauth_session", lambda s: {"login": "x"} if s == "good" else None):
            self.assertEqual(get("/foundry/index.json", Host="studio.crust.trade")[0], 401)
            self.assertEqual(get("/foundry/index.json", Host="studio.crust.trade", Cookie="crust_gh_session=bad")[0], 401)
            self.assertEqual(get("/foundry/index.json", Host="studio.crust.trade", Cookie="crust_gh_session=good")[0], 200)
            self.assertEqual(get("/foundry", Host="crust.trade")[0], 404)

    def test_the_page_reads_no_html_from_files_and_opens_no_wallet(self):
        script = (foundry.PAGE / "foundry.js").read_text()
        for word in ("innerHTML", "insertAdjacentHTML", "eval(", "localStorage", "signTransaction", "sendTransaction", "WebSocket", "window.solana"):
            self.assertNotIn(word, script)
        self.assertEqual(set(re.findall(r"fetch\(([^)]*)\)", script)), {"path"})
        for page in foundry.PAGE.glob("*.html"):
            self.assertNotRegex(page.read_text(), r"<script(?![^>]*src=)|style=|onclick")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_words_for_each_state(self):
        code = f"""import {{STATES, state, find, lookup}} from {json.dumps((foundry.PAGE / 'foundry.js').as_uri())};
const index = {{kits: {{a: {{passport_id: 'a'.repeat(64)}}, c: {{passport_id: 'd'.repeat(64), earlier: {{['c'.repeat(64)]: 'old.json'}}}}}}}};
const p = [{{id: 'x', title: 'Pay', summary: 'an invoice', group: 'Money'}}];
console.log(JSON.stringify([['checked', 'independent', 'verified', 'constructor', undefined, 'not_run', 'skipped', 'unsupported'].map(state), new Set(Object.values(STATES).map(([w]) => w)).size === Object.keys(STATES).length,
  lookup(index, 'a'.repeat(64)), lookup(index, 'b'.repeat(64)), lookup(index, 'toString'), lookup(index, 'c'.repeat(64)), find(p, ' INVOICE pay').length, find(p, 'zebra').length, find(p, '').length]));"""
        done = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, timeout=60)
        states, different, *rest = json.loads(done.stdout or self.fail(done.stderr))
        self.assertEqual([s[0] for s in states], ["Checked by the author", "Checked by somebody else", "Unknown", "Unknown", "Unknown", "Not run", "Skipped", "Unsupported"])
        self.assertEqual([s[0] for s in states if s[1] == "ok"], ["Checked by somebody else"])
        self.assertEqual((different, rest), (True, ["a", None, None, "c", 1, 0, 1]))


if __name__ == "__main__":
    unittest.main()
