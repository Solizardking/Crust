"""Studio playground asks the Crust faucet, and shows its own answer."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from studio import playground
from tests.test_studio_safety import Server

WALLET = "1" * 32


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self, n=-1):
        return self._body[:n] if n and n > 0 else self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def open(self, req, timeout=None):
        self.calls.append(req)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def refusal(status, body):
    raw = json.dumps(body).encode()
    return HTTPError("https://launch.crust.trade/api/faucet/claim", status, "refused", {}, io.BytesIO(raw))


class CrustFaucet(unittest.TestCase):
    def call(self, body, result):
        opener = FakeOpener(result)
        with patch.object(playground, "build_opener", return_value=opener):
            answer = playground.crust_faucet_claim(body)
        return answer, opener

    def test_devnet_and_edgenet_send_only_the_public_address(self):
        for cluster in ("devnet", "edgenet"):
            answer, opener = self.call(
                {"cluster": cluster, "pubkey": WALLET, "sol": 2, "rpc_url": "https://example.invalid"},
                FakeResponse(200, {"ok": True, "network": cluster, "wallet": WALLET, "amountSol": 0.25,
                                   "signature": "sig", "confirmed": True}),
            )
            self.assertEqual(len(opener.calls), 1)
            req = opener.calls[0]
            self.assertEqual(req.full_url, "https://launch.crust.trade/api/faucet/claim")
            self.assertEqual(req.get_method(), "POST")
            sent = json.loads(req.data.decode())
            self.assertEqual(sent, {"wallet": WALLET, "network": cluster})
            self.assertTrue(answer["ok"])
            self.assertTrue(answer["claimed"])
            self.assertEqual(answer["amountSol"], 0.25)
            self.assertEqual(answer["source"], "crust-faucet")

    def test_refusals_keep_the_faucet_reason(self):
        cases = [
            (429, {"ok": False, "network": "devnet", "code": "cooldown",
                   "error": "This wallet or connection already got Devnet SOL in the last 24 hours.",
                   "retryAt": 1}),
            (409, {"ok": False, "network": "edgenet", "code": "funded",
                   "error": "This wallet already has 0.250 EdgeNet SOL, enough to launch.",
                   "balanceSol": 0.25}),
        ]
        for status, body in cases:
            answer, opener = self.call({"cluster": body["network"], "pubkey": WALLET}, refusal(status, body))
            self.assertEqual(len(opener.calls), 1)
            self.assertFalse(answer["ok"])
            self.assertFalse(answer["claimed"])
            self.assertEqual(answer["code"], body["code"])
            self.assertEqual(answer["error"], body["error"])
            self.assertEqual(answer["faucet_status"], status)

    def test_mainnet_is_refused_without_calling_the_faucet(self):
        for cluster in ("mainnet", "mainnet-beta"):
            answer, opener = self.call({"cluster": cluster, "pubkey": WALLET}, FakeResponse(200, {"ok": True}))
            self.assertEqual(opener.calls, [])
            self.assertFalse(answer["ok"])
            self.assertFalse(answer["claimed"])
            self.assertEqual(answer["code"], "bad_network")
            self.assertIn("never pays on mainnet", answer["error"])

    def test_bad_wallet_is_not_forwarded(self):
        answer, opener = self.call({"cluster": "devnet", "pubkey": "not-a-wallet"}, FakeResponse(200, {"ok": True}))
        self.assertEqual(opener.calls, [])
        self.assertEqual(answer["code"], "bad_wallet")
        self.assertFalse(answer["claimed"])

    def test_page_uses_the_crust_faucet_and_not_the_cluster_airdrop(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        page = (root / "studio/index.html").read_text(encoding="utf-8")
        script = (root / "studio/studio.js").read_text(encoding="utf-8")
        self.assertIn("Request Crust Faucet", page)
        self.assertNotIn("pg-airdrop-sol", page)
        self.assertNotIn("pg-airdrop-sol", script)
        handler = script[script.find('$("pg-airdrop").addEventListener'):script.find('$("pg-deploy-btn").addEventListener')]
        self.assertIn("/api/solana/crust-faucet", handler)
        self.assertNotIn("/api/solana/airdrop", handler)
        self.assertIn("never pays on mainnet", handler)
        self.assertNotIn("Airdropped", handler)


class CrustFaucetRoute(Server):
    def test_route_refuses_mainnet_and_a_private_key_field(self):
        code, answer = self.post("/api/solana/crust-faucet", {"cluster": "mainnet-beta", "pubkey": WALLET})
        self.assertEqual(code, 200)
        self.assertFalse(answer["ok"])
        self.assertEqual(answer["code"], "bad_network")
        code, answer = self.post("/api/solana/crust-faucet", {"cluster": "devnet", "pubkey": WALLET, "secret_key": "abc"})
        self.assertEqual(code, 422)
        self.assertRegex(answer["error"], "key")


if __name__ == "__main__":
    unittest.main()
