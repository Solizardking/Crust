"""The local Mainnet page: one message, one mint, and no way in for another site. The full rehearsal is research/passport-nft/mainnet/rehearsal.py."""
import base64
import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import passport_mainnet as pm  # noqa: E402

WALLET, ASSET = "7vsKD3dfdSxcFmbkDc4Jc8DsP4oAZdVdCfgKrcBRD5x6", "GTZ9xgfPsyYDtduXro8VBrr1XUms9hKMpiFyCpUivB6C"


class Mainnet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.receipt, self.calls = Path(tmp.name) / "receipt.json", []
        self.mint = pm.Mint(WALLET, self.receipt, self.rpc, None)

    def rpc(self, method, *params):
        self.calls.append(method)
        return {"getBalance": {"value": 10**8}, "simulateTransaction": {"value": {"err": None, "accounts": [{"lamports": 10**8 - 2_400_950}]}}, "sendTransaction": "x", "getBlockHeight": 5,
                "getSignatureStatuses": {"value": [None]}}[method]

    def ready(self):
        text = pm.message(WALLET, ASSET, pm.GENESIS)
        self.mint.made = {"asset": ASSET, "message": text, "last": 100, "blockhash": pm.GENESIS, "cost": 2_400_950}
        return b"\2" + b"\1" * 128 + text

    def test_the_card_is_the_published_one(self):
        card = json.loads((ROOT / "site/cards/index.json").read_text())["cards"][pm.PASSPORT]
        self.assertEqual((card["card"], card["art"]), (pm.CARD, pm.ART))
        self.assertEqual(json.loads((ROOT / f"site/cards/{pm.CARD}.json").read_text())["name"], pm.NAME)
        run = json.loads((ROOT / "research/passport-nft/evidence/core-local.json").read_text())
        self.assertEqual(run["program"], pm.CORE)
        for text in (WALLET, ASSET, pm.SYSTEM, pm.CORE):
            self.assertEqual(pm.encode(pm.decode(text)), text)

    def test_the_message_is_the_one_that_was_minted_on_devnet(self):
        got = json.loads((ROOT / "research/passport-nft/evidence/devnet-mint.json").read_text())
        raw = base64.b64decode(got["transaction"])
        blockhash = pm.encode(raw[129 + 4 + 5 * 32:][:32])
        self.assertEqual(raw[129:], pm.message(WALLET, got["asset"], blockhash))

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_page_builds_the_same_bytes(self):
        out = subprocess.run(["node", str(ROOT / "research/passport-nft/build_tx.mjs"), WALLET, ASSET, pm.NAME, pm.SITE + pm.CARD + ".json", pm.GENESIS], capture_output=True, text=True, check=True).stdout
        self.assertEqual(base64.b64decode(out)[129:], pm.message(WALLET, ASSET, pm.GENESIS))

    def test_only_the_shown_transaction_is_sent(self):
        raw = self.ready()
        for at in (0, 129, 140, 300, len(raw) - 1):
            bad = bytearray(raw)
            bad[at] ^= 1
            with self.assertRaises(pm.Stop):
                self.mint.send(base64.b64encode(bad).decode())
        self.assertEqual((self.calls, self.receipt.exists()), ([], False))
        self.assertEqual(self.mint.send(base64.b64encode(raw).decode())["state"], "sent")
        self.assertEqual(json.loads(self.receipt.read_text())["asset"], ASSET)

    def test_it_never_mints_twice(self):
        raw = base64.b64encode(self.ready()).decode()
        self.mint.send(raw)
        with self.assertRaises(pm.Stop):
            self.mint.prepare(ASSET)
        self.ready()
        sent = self.calls.count("sendTransaction")
        with self.assertRaises(pm.Stop):
            self.mint.send(raw)
        self.assertEqual(self.calls.count("sendTransaction"), sent)
        with self.assertRaises(pm.Stop):  # A receipt of another wallet is left alone.
            pm.Mint(ASSET, self.receipt, self.rpc, None).status()
        self.receipt.write_text("{")
        with self.assertRaises(pm.Stop):
            self.mint.prepare(ASSET)
        self.assertEqual(self.receipt.read_text(), "{")

    def test_other_sites_and_other_names_are_refused(self):
        server = pm.serve(self.mint, 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_port
        self.assertEqual(server.server_address[0], "127.0.0.1")

        def ask(method, path, body=None, **headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request(method, path, body, {"Host": f"localhost:{port}"} | {k.replace("_", "-"): v for k, v in headers.items()})
            r = c.getresponse()
            return r.status, r.read().decode()
        code, page = ask("GET", "/")
        token = page.split('data-token="')[1].split('"')[0]
        good = {"Origin": f"http://localhost:{port}", "X_Token": token}
        self.assertEqual((code, ask("POST", "/status", "{}", **good)), (200, (200, '{"state": "none"}')))
        self.assertEqual(ask("GET", "/", Host="evil.example")[0], 404)
        for path in ("/../README.md", "/scripts/passport_mainnet.py", "/%2e%2e/README.md", "/card.json?x"):
            self.assertEqual(ask("GET", path)[0], 404)
        for change in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"X_Token": "0" * 32}, {"X_Token": ""}, {"Host": "evil.example"}):
            self.assertEqual(ask("POST", "/status", "{}", **(good | change))[0], 403, change)
        self.assertEqual(ask("POST", "/status", " " * 4001, **good)[0], 403)
        self.assertEqual(ask("POST", "/send", '{"tx": "AA==", "more": 1}', **good)[0], 404)
        self.assertEqual(ask("POST", "/send", '{"tx": "AA=="}', **good)[0], 409)
        self.assertEqual(ask("POST", "/send", "[", **good)[0], 500)
        self.assertEqual(self.calls, [])

    def test_the_public_site_does_not_serve_it(self):
        from studio import gateway
        for path in ("/passport_mainnet.py", "/mainnet", "/mainnet/page.html"):
            self.assertEqual(gateway.respond("landing", path)[0], 404)


if __name__ == "__main__":
    unittest.main()
