"""Offline unit tests for observer RPC failover on HTTP 402/403."""
from email.message import Message
from io import BytesIO
import time
import unittest
from unittest import mock
import urllib.error

from research.observer import observer as o


class ObserverFallbackTests(unittest.TestCase):
    def test_http_402_fails_over_to_public_without_forwarding_tatum_key(self):
        rpc = o.Rpc(
            o.TATUM_DEVNET_RPC,
            rate=4,
            tatum_key="fictional-secret-key",
            fallback_url=o.PUBLIC,
            primary_retry_seconds=60,
        )
        err_402 = urllib.error.HTTPError(
            o.TATUM_DEVNET_RPC, 402, "Payment Required", Message(), BytesIO(b"")
        )
        fallback_reply = BytesIO(b'{"jsonrpc":"2.0","result":538560000}')
        with (
            mock.patch.object(rpc.opener, "open", side_effect=err_402) as primary_open,
            mock.patch("urllib.request.urlopen", return_value=fallback_reply) as fb_open,
        ):
            slot = rpc("getSlot", {"commitment": "finalized"})
        self.assertEqual(slot, 538560000)
        self.assertEqual(primary_open.call_count, 1)
        self.assertEqual(fb_open.call_count, 1)
        fb_req = fb_open.call_args.args[0]
        self.assertEqual(fb_req.full_url, o.PUBLIC)
        self.assertIsNone(fb_req.get_header("X-api-key"))
        self.assertNotIn("fictional-secret-key", rpc.name)
        self.assertIn("api.devnet.solana.com", rpc.name)
        self.assertIn("HTTP 402", rpc.name)

    def test_primary_recovers_after_retry_window(self):
        rpc = o.Rpc(
            o.TATUM_DEVNET_RPC,
            rate=4,
            tatum_key="fictional-secret-key",
            fallback_url=o.PUBLIC,
            primary_retry_seconds=1,
        )
        err_402 = urllib.error.HTTPError(
            o.TATUM_DEVNET_RPC, 402, "Payment Required", Message(), BytesIO(b"")
        )
        with (
            mock.patch.object(rpc.opener, "open", side_effect=err_402),
            mock.patch("urllib.request.urlopen", return_value=BytesIO(b'{"jsonrpc":"2.0","result":1}')),
        ):
            self.assertEqual(rpc("getSlot"), 1)
        self.assertIn("fallback", rpc.name)
        rpc._fallback_until = time.monotonic() - 1
        with mock.patch.object(rpc.opener, "open", return_value=BytesIO(b'{"jsonrpc":"2.0","result":2}')):
            self.assertEqual(rpc("getSlot"), 2)
        self.assertIsNone(rpc.primary_error)
        self.assertEqual(rpc.name, "a server set by the operator")

    def test_refuses_non_https_remote_fallback(self):
        with self.assertRaises(o.Refused):
            o.Rpc(o.PUBLIC, fallback_url="http://example.com/rpc")


if __name__ == "__main__":
    unittest.main()
