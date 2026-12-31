"""The same endpoint through the official MCP Python client. Skipped, not passed, when `mcp` is not installed."""
import asyncio
import threading
import unittest
from unittest import mock

import app

try:
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client
except ImportError:
    ClientSession = None


def field(value, snake, camel):
    return getattr(value, snake) if hasattr(value, snake) else getattr(value, camel)


@unittest.skipIf(ClientSession is None, "the mcp package is not installed")
class Client(unittest.TestCase):
    def test_discovery_and_calls(self):
        server = app.Server(0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

        async def run():
            async with streamable_http_client(f"http://127.0.0.1:{server.server_port}/mcp") as streams:
                async with ClientSession(streams[0], streams[1]) as client:
                    hello = await client.initialize()
                    self.assertIn(field(hello, "protocol_version", "protocolVersion"), app.PROTOCOLS)
                    names = [t.name for t in (await client.list_tools()).tools]
                    self.assertEqual(names, ["pom_catalog", "pom_receipt", "pom_negative_control"])
                    for name, args in (("pom_catalog", {}), ("pom_receipt", {"program": "launch_curve"}), ("pom_negative_control", {})):
                        out = await client.call_tool(name, args)
                        self.assertFalse(field(out, "is_error", "isError"))
                        self.assertFalse(field(out, "structured_content", "structuredContent")["proof_executed_by_service"])
                    bad = await client.call_tool("pom_receipt", {"program": "../../etc/passwd"})
                    self.assertTrue(field(bad, "is_error", "isError"))
                    with self.assertRaises(Exception) as caught:
                        await client.call_tool("sign", {})
                    self.assertIn("Unknown tool", str(caught.exception))
                    return field(hello, "protocol_version", "protocolVersion")

        with mock.patch.object(app.Handler, "log_message", lambda *a: None):
            print("negotiated", asyncio.run(asyncio.wait_for(run(), 30)))


if __name__ == "__main__":
    unittest.main()
