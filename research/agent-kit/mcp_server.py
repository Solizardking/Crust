"""Conformant local stdio MCP server (JSON-RPC 2.0, offline, read-only default).

Implements official MCP stdio transport protocol negotiation:
- initialize (protocolVersion negotiation: 2025-03-26 / 2024-11-05)
- notifications/initialized
- ping
- tools/list (immutable approved tool registry with strict JSON schemas)
- tools/call (fail-closed validation, size limit, no unknown fields/tools/dynamic URLs)

Zero external dependencies beyond Python stdlib + Crust SDK.
No arbitrary filesystem, command execution, network calls, or wallet access.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from manifest_validator import canonical_bytes
from runtime import AgentRuntime

SUPPORTED_PROTOCOL_VERSIONS = ("2025-03-26", "2024-11-05")
MAX_FRAME_BYTES = 16384


def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


class LocalMcpServer:
    """Stateful single-session local stdio MCP server bound to an immutable AgentRuntime."""

    def __init__(self, runtime: AgentRuntime):
        self.runtime = runtime
        self.initialized = False
        self.negotiated_version: str | None = None

    def handle_message(self, raw_line: str) -> dict[str, Any] | None:
        if len(raw_line.encode("utf-8")) > MAX_FRAME_BYTES:
            return _error(None, -32001, f"payload exceeds max frame size ({MAX_FRAME_BYTES} bytes)")
        try:
            msg = json.loads(raw_line)
        except ValueError:
            return _error(None, -32700, "parse error: invalid JSON")

        if type(msg) is not dict or msg.get("jsonrpc") != "2.0" or type(msg.get("method")) is not str:
            return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid JSON-RPC 2.0 request")

        req_id = msg.get("id")
        method = msg["method"]
        params = msg.get("params")

        if method == "initialize":
            if params is not None and type(params) is not dict:
                return _error(req_id, -32602, "initialize params must be an object")
            requested = (params or {}).get("protocolVersion", SUPPORTED_PROTOCOL_VERSIONS[0])
            self.negotiated_version = (
                requested if requested in SUPPORTED_PROTOCOL_VERSIONS else SUPPORTED_PROTOCOL_VERSIONS[0]
            )
            self.initialized = True
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": self.negotiated_version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "crust-agent-kit-local-mcp",
                        "version": "0.2.0",
                    },
                    "instructions": (
                        "Offline local Crust Agent Kit MCP server. Tool registry is immutable per "
                        "approved manifest; no network, filesystem, command execution, or signing."
                    ),
                },
            }

        if method == "notifications/initialized":
            self.initialized = True
            return None

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if not self.initialized:
            return _error(req_id, -32001, "session not initialized; call initialize first")

        if method == "tools/list":
            if params is not None and (type(params) is not dict or set(params.keys()) - {"cursor"}):
                return _error(req_id, -32602, "invalid tools/list params")
            tools = []
            for t in self.runtime.manifest["tools"]:
                tools.append({
                    "name": t["name"],
                    "description": t["description"],
                    "inputSchema": t["schema"],
                    "annotations": {
                        "readOnlyHint": bool(t["read_only"]),
                        "destructiveHint": False,
                        "openWorldHint": False,
                    },
                })
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

        if method == "tools/call":
            if type(params) is not dict or set(params.keys()) != {"name", "arguments"}:
                return _error(req_id, -32602, "tools/call requires exact params: name and arguments")
            name = params.get("name")
            arguments = params.get("arguments")
            if type(name) is not str or type(arguments) is not dict:
                return _error(req_id, -32602, "tools/call name must be string and arguments must be object")
            if "tool" in arguments:
                return _error(req_id, -32602, "arguments must not override tool name")
            try:
                receipt = self.runtime.execute_action({"tool": name, **arguments})
            except ValueError as exc:
                return _error(req_id, -32001, f"policy denied: {exc}")
            is_error = receipt["status"] == "refused"
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": is_error,
                    "content": [
                        {
                            "type": "text",
                            "text": canonical_bytes(receipt).decode("utf-8"),
                        }
                    ],
                },
            }

        # Deny capability-addition or unknown methods fail-closed
        return _error(req_id, -32601, f"method not found or forbidden: {method!r}")

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
        inp = stdin if stdin is not None else sys.stdin
        out = stdout if stdout is not None else sys.stdout
        for line in inp:
            stripped = line.strip()
            if not stripped:
                continue
            response = self.handle_message(stripped)
            if response is not None:
                out.write(json.dumps(response, separators=(",", ":"), ensure_ascii=True) + "\n")
                out.flush()
        return 0


def serve_workspace_stdio(workspace_dir: Path) -> int:
    rt = AgentRuntime.load_workspace(workspace_dir)
    return LocalMcpServer(rt).serve_stdio()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python mcp_server.py <workspace_dir>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(serve_workspace_stdio(Path(sys.argv[1])))
