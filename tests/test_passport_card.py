"""Passport cards: the same bytes every time, one spelling for each, and one verdict from Python's data, Lean and the page."""
import base64
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import passport_card as pc  # noqa: E402

from studio import gateway  # noqa: E402

LAB = ROOT / "research/passport-nft"
INDEX = json.loads((pc.CARDS / "index.json").read_bytes())
PASSPORTS = {p["id"]: p for p in json.loads((ROOT / "site/proofs.json").read_bytes())["passports"]}
RUN = json.loads((LAB / "evidence/core-local.json").read_bytes())
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
GENESIS = hashlib.sha256(b"a local network").digest()


def address(text):
    n = 0
    for letter in text:
        n = n * 58 + ALPHABET.index(letter)
    return n.to_bytes(32, "big")


def files(key):
    c = INDEX["cards"][key]
    return (pc.CARDS / f"{c['card']}.json").read_bytes(), (pc.CARDS / f"{c['art']}.svg").read_bytes()


GENESIS_CARD = next(k for k, c in INDEX["cards"].items() if c["card"] == RUN["card"])
JSON, ART = files(GENESIS_CARD)
C = pc.decode(bytes.fromhex(json.loads(JSON)["commitment"]))


class Files(unittest.TestCase):
    def test_everything_is_up_to_date_and_every_passport_has_a_card(self):
        now = {p.name: p.read_bytes() for p in pc.CARDS.iterdir() if p.name != "issued.json"}
        self.assertEqual(pc.build(now), now)
        self.assertEqual(set(INDEX["cards"]), set(PASSPORTS) - set(json.loads((ROOT / "site/proofs.json").read_bytes())["revoked"]))
        for name, raw in now.items():
            if name != "index.json":
                self.assertEqual(pc.sha(raw), name[:64])

    def test_old_cards_stay_and_changed_ones_stop_the_build(self):
        old = b"an older card"
        self.assertEqual(pc.build({pc.sha(old) + ".json": old})[pc.sha(old) + ".json"], old)
        with self.assertRaises(ValueError):
            pc.build({pc.sha(old) + ".json": b"changed"})

    def test_every_card_follows_from_its_commitment(self):
        for key, c in INDEX["cards"].items():
            meta, art = files(key)
            commitment, again = pc.verify(meta)
            self.assertEqual((again, commitment["passport"].hex(), commitment["origin"]), (art, key, b"\0"))
            data = json.loads(meta)
            self.assertEqual(data["attributes"][0]["value"], pc.HEADLINES[c["headline"]][0])
            self.assertEqual(data["crust"]["status"], {k: s["state"] for k, s in PASSPORTS[key]["status"].items()})
            self.assertIn("not an audit", data["description"])
            self.assertLessEqual(len(pc.BASE + c["card"] + ".json"), 200)

    def test_only_a_pinned_replay_prints_repeated(self):
        for key, c in INDEX["cards"].items():
            if c["headline"] == "repeated":
                self.assertEqual(PASSPORTS[key]["status"]["independently_replayed"]["state"], "repeated")

    def test_the_pictures_are_plain(self):
        for key in INDEX["cards"]:
            art = files(key)[1].decode()
            root = ET.fromstring(art)
            tags = {e.tag.rpartition("}")[2] for e in root.iter()}
            self.assertLessEqual(tags, {"svg", "defs", "linearGradient", "radialGradient", "stop", "rect", "path", "g", "text", "circle", "use"})
            self.assertNotRegex(art.replace("http://www.w3.org/2000/svg", ""), r"https?:|url\((?!#)|\son\w+=|@import")
            self.assertEqual({v for e in root.iter() for k, v in e.attrib.items() if k.endswith("href")}, {"#half"})   # one claw and its mirror image: two

    def test_a_changed_card_is_refused(self):
        text = JSON.decode()
        mark = json.loads(JSON)["commitment"]
        bad = {"a status": text.replace('"independently_replayed":"not_run"', '"independently_replayed":"repeated"'), "the headline": text.replace("author’s run", "audited"),
               "a repeated key": text.replace('{"name":', '{"name":"x","name":', 1), "a space": text.replace(",", ", ", 1), "an extra key": text.replace('{"name":', '{"extra":1,"name":', 1),
               "the picture": text.replace(INDEX["cards"][GENESIS_CARD]["art"], "0" * 64), "a fraction": text.replace('{"name":', '{"extra":1.5,"name":', 1),
               "the commitment": text.replace(mark, mark[:-2] + ("00" if mark[-2:] != "00" else "01")), "cut off": text[:-9], "the link": text.replace("https://crust.trade/proofs#", "javascript:#")}
        for what, value in bad.items():
            with self.subTest(what):
                self.assertNotEqual(value, text)
                with self.assertRaises(ValueError):
                    pc.verify(value.encode())


class Commitment(unittest.TestCase):
    def test_every_field_changes_the_bytes_and_every_cut_is_refused(self):
        raw = pc.encode(C)
        self.assertEqual(pc.decode(raw), C)
        other = {"origin": b"\1", "passport": bytes(32), "title": b"x", "repository": b"https://x", "revision": bytes(20), "kind": b"\1", "artifact": b"", "status": bytes(8),
                 "receipts": b"", "scope": bytes(32), "renderer": b"y", "art": bytes(32)}
        self.assertEqual(len({pc.encode({**C, k: v}) for k, v in other.items()} | {raw}), len(other) + 1)
        for i in range(len(raw)):
            with self.assertRaises(ValueError):
                pc.decode(raw[:i])
        with self.assertRaises(ValueError):
            pc.decode(raw + b"\0")

    def test_wrong_sizes_are_refused(self):
        for k, v in {"origin": b"\2", "passport": bytes(31), "title": b"", "revision": bytes(32), "kind": b"\x08", "artifact": bytes(16), "status": bytes(7), "receipts": bytes(33),
                     "scope": b"", "renderer": bytes(65), "art": bytes(33)}.items():
            with self.subTest(k), self.assertRaises(ValueError):
                pc.encode({**C, k: v})
        with self.assertRaises(ValueError):
            pc.encode({**C, "status": b"\x08" + bytes(7)})


class Anyone(unittest.TestCase):
    FACTS = json.loads((ROOT / "docs/passport-card-example/facts.json").read_bytes())

    def make(self, folder, facts, base="https://example.com/cards/"):
        (folder / "facts.json").write_text(json.dumps(facts))
        for name in ("program.so", "receipt.json"):
            (folder / name).write_bytes(name.encode())
        return subprocess.run([sys.executable, str(ROOT / "scripts/passport_card.py"), "make", str(folder / "facts.json"), "--base", base, "--out", str(folder / "out")], capture_output=True, text=True)

    def test_the_example_makes_a_card_that_says_nobody_reviewed_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = self.make(Path(tmp), self.FACTS)
            self.assertEqual(done.returncode, 0, done.stderr)
            card = next((Path(tmp) / "out").glob("*.json"))
            c, _ = pc.verify(card.read_bytes())
            self.assertEqual((c["origin"], pc.headline(c), set(c["status"])), (b"\1", "unreviewed", {6}))
            again = subprocess.run([sys.executable, str(ROOT / "scripts/passport_card.py"), "verify", str(card)], capture_output=True, text=True)
            self.assertEqual(again.returncode, 0, again.stderr)
            next((Path(tmp) / "out").glob("*.svg")).write_bytes(b"other")
            self.assertEqual(subprocess.run([sys.executable, str(ROOT / "scripts/passport_card.py"), "verify", str(card)], capture_output=True).returncode, 1)

    def test_bad_facts_are_refused(self):
        bad = [{**self.FACTS, "reviewed": True}, {**self.FACTS, "status": "repeated"}, {**self.FACTS, "not_shown": []}, {**self.FACTS, "program": "../../etc/passwd"},
               {**self.FACTS, "receipts": ["missing.json"]}, {**self.FACTS, "title": "a\u202eb"}, {**self.FACTS, "title": "e\u0301"}, {**self.FACTS, "revision": "main"},
               {**self.FACTS, "url": "javascript:alert(1)"}, {k: v for k, v in self.FACTS.items() if k != "claim"}]
        with tempfile.TemporaryDirectory() as tmp:
            for facts in bad:
                done = self.make(Path(tmp), facts)
                self.assertEqual((done.returncode, done.stderr[:7]), (1, "Refused"), facts)
            for base in ("http://example.com/", "https://example.com", "https://example.com/?a=/", "https://user@example.com/"):
                self.assertEqual(self.make(Path(tmp), self.FACTS, base).returncode, 1, base)


class Network(unittest.TestCase):
    """The accounts in evidence/core-local.json were written by the real Core program in a local VM."""

    def cases(self):
        """(what, account hex, owning program, issuer, metadata, picture, the verdict)"""
        s = {x["step"]: x for x in RUN["steps"]}
        first, core, issuer = s["the page mints a card"]["account"], RUN["program"], RUN["issuer"]
        flip = lambda text, at: text[:at] + ("0" if text[at] != "0" else "1") + text[at + 1:]
        other = files(next(k for k in INDEX["cards"] if k != GENESIS_CARD))
        yield "minted", first, core, issuer, JSON, ART, "original"
        yield "given away", s["the issuer gives it to a holder"]["account"], core, issuer, JSON, ART, "original"
        yield "locked", s["the issuer locks the metadata"]["account"], core, issuer, JSON, ART, "original"
        yield "locked and given away", s["the holder passes it on after the lock"]["account"], core, issuer, JSON, ART, "original"
        yield "copied", s["a stranger mints a copy"]["account"], core, issuer, JSON, ART, "copy"
        yield "renamed", s["the stranger renames the copy"]["account"], core, issuer, JSON, ART, "changed"
        yield "another program's account", first, RUN["stranger"], issuer, JSON, ART, "unknown"
        yield "another issuer", first, core, RUN["stranger"], JSON, ART, "copy"
        yield "another card's files", first, core, issuer, *other, "changed"
        yield "another picture", first, core, issuer, JSON, other[1], "unknown"
        yield "changed metadata", first, core, issuer, JSON.replace(b"Record", b"record", 1).replace(b"This card", b"This Card"), ART, "changed"
        yield "a byte more", first + "00", core, issuer, JSON, ART, "unknown"
        yield "a byte less", first[:-2], core, issuer, JSON, ART, "unknown"
        yield "nothing", "", core, issuer, JSON, ART, "unknown"
        yield "a changed lock", flip(s["the issuer locks the metadata"]["account"], len(first) + 25), core, issuer, JSON, ART, "unknown"

    def test_the_local_run(self):
        self.assertEqual([(s["accepted"], s["step"]) for s in RUN["steps"]], [
            (True, "the page mints a card"), (False, "a stranger tries to take it"), (True, "the issuer gives it to a holder"), (False, "the holder tries to rename it"),
            (True, "the issuer locks the metadata"), (False, "the issuer tries to rename it after the lock"), (True, "the holder passes it on after the lock"),
            (True, "a stranger mints a copy"), (True, "the stranger renames the copy")])
        for before, after in zip(RUN["steps"], RUN["steps"][1:]):
            if not after["accepted"]:
                self.assertEqual((after["account"], after["lamports"]), (before["account"], before["lamports"]))

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_page_decides_the_same(self):
        cases = list(self.cases())
        ask = [{"account": a, "owner": o, "issuer": i, "json": base64.b64encode(j).decode(), "art": base64.b64encode(p).decode()} for _, a, o, i, j, p, _ in cases]
        done = subprocess.run(["node", str(LAB / "judge.mjs")], input=json.dumps(ask), capture_output=True, text=True, check=True)
        for case, got in zip(cases, json.loads(done.stdout)):
            self.assertEqual(got["verdict"], case[-1], case[0])

    @unittest.skipUnless(shutil.which("lake"), "needs Lean 4.36.0")
    def test_lean_decides_the_same(self):
        if os.environ.get("CRUST_SKIP_LEAN_BUILD") != "1":
            subprocess.run(["lake", "build"], cwd=LAB / "lean", check=True, capture_output=True)
        name = json.loads(JSON)["name"].encode()
        lines, want = [], []
        for _, account, owner, issuer, meta, art, verdict in self.cases():
            lines.append(" ".join(["verify", *(x.hex() for x in (GENESIS, address(RUN["program"]), address(issuer), name, pc.BASE.encode(), GENESIS, address(owner))), account, meta.hex(), art.hex()]))
            want.append(verdict == "original")
        lines.append(lines[0].replace(GENESIS.hex(), bytes(32).hex(), 1))   # the right card on the wrong network
        want.append(False)
        for key, c in INDEX["cards"].items():
            lines.append("commitment " + json.loads(files(key)[0])["commitment"])
            want.append(c["headline"])
        draw = random.Random(20261231)
        for size in [0, 1, 55, 56, 63, 64, 65, 119, 120, *(draw.randrange(400) for _ in range(20))]:
            raw = draw.randbytes(size)
            lines.append("sha256 " + raw.hex())
            want.append(pc.sha(raw))
        good = pc.encode(C)
        for _ in range(300):
            raw = bytearray(good)
            for _ in range(draw.randrange(1, 3)):
                raw[draw.randrange(len(raw))] = draw.randrange(256)
            raw = bytes(raw[:draw.randrange(len(raw))] if draw.random() < 0.2 else raw)
            try:
                want.append(pc.headline(pc.decode(raw)))
            except ValueError:
                want.append("refused")
            lines.append("commitment " + raw.hex())
        done = subprocess.run([str(LAB / "lean/.lake/build/bin/passport-nft-check")], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
        got = done.stdout.splitlines()
        self.assertEqual(len(got), len(want))
        for line, expected, answer in zip(lines, want, got):
            if type(expected) is bool:
                self.assertEqual(answer != "refused", expected, line[:60])
            else:
                self.assertEqual(answer, expected, line[:90])
        self.assertGreater(want.count("refused"), 30)

    def test_the_audit_names_every_theorem(self):
        written = {m for p in (LAB / "lean/PassportNft").glob("*.lean") for m in re.findall(r"^theorem (\w+)", p.read_text(), re.M)}
        printed = {x.rpartition(".")[2] for x in re.findall(r"#print axioms (\S+)", (LAB / "lean/Audit.lean").read_text())}
        self.assertEqual(written, printed)
        for path in (LAB / "lean").rglob("*.lean"):
            if ".lake" not in path.parts:
                self.assertNotRegex(path.read_text(), r"\b(sorry|admit|native_decide|unsafe|axiom)\b")


class Issued(unittest.TestCase):
    def test_the_published_list_agrees_with_the_receipt(self):
        issued = json.loads((ROOT / "site/cards/issued.json").read_text())
        got = json.loads((LAB / "evidence/devnet-mint.json").read_text())
        cards = json.loads((ROOT / "site/cards/index.json").read_text())["cards"]
        seen = set()
        for e in issued["events"]:
            self.assertEqual(e["event"], "issue")
            self.assertIn(e["card"], [c["card"] for c in cards.values()])
            self.assertNotIn((e["network"], e["card"]), seen)
            seen.add((e["network"], e["card"]))
        first = issued["events"][0]
        self.assertEqual({k: first[k] for k in ("network", "card", "asset", "signature", "slot", "day")}, {k: got[k] for k in ("network", "card", "asset", "signature", "slot", "day")})
        self.assertEqual(cards[got["passport"]]["card"], got["card"])
        self.assertEqual(hashlib.sha256(bytes.fromhex(got["read"]["account"])).hexdigest(), got["read"]["sha256"])

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_minted_account_is_an_original(self):
        got = json.loads((LAB / "evidence/devnet-mint.json").read_text())
        issuer = json.loads((ROOT / "site/cards/issued.json").read_text())["networks"]["devnet"]["issuer"]
        art = json.loads((ROOT / "site/cards/index.json").read_text())["cards"][got["passport"]]["art"]
        read = lambda name: base64.b64encode((ROOT / "site/cards" / name).read_bytes()).decode()
        ask = {"account": got["read"]["account"], "owner": got["read"]["owner"], "issuer": issuer, "json": read(got["card"] + ".json"), "art": read(art + ".svg")}
        both = subprocess.run(["node", str(LAB / "judge.mjs")], input=json.dumps([ask, ask | {"issuer": "1" * 32}]), capture_output=True, text=True, check=True).stdout
        self.assertEqual([x["verdict"] for x in json.loads(both)], ["original", "copy"])


class Page(unittest.TestCase):
    def test_the_cards_are_served_and_the_mint_page_reaches_only_devnet(self):
        for path in ("/mint", "/card.js", "/mint.js", "/cards/index.json", "/cards/issued.json", f"/cards/{RUN['card']}.json", f"/cards/{RUN['art']}.svg"):
            self.assertEqual(gateway.respond("landing", path)[0], 200, path)
        self.assertEqual(gateway.respond("landing", "/cards/" + "0" * 64 + ".json")[0], 404)
        self.assertIn("connect-src 'self' https://api.devnet.solana.com;", gateway._csp("/mint.html"))
        self.assertNotIn("solana.com", gateway._csp("/proofs.html"))
        for name in ("mint.js", "card.js"):
            text = (ROOT / "site" / name).read_text()
            self.assertNotIn("innerHTML", text)
            self.assertNotIn("mainnet", text.lower())


if __name__ == "__main__":
    unittest.main()
