# SPDX-License-Identifier: Apache-2.0
"""Minimal stdlib-only MCP JSON-RPC 2.0 stdio bridge for DEFAI-06 conformance.

Exposes only the four read-only crust_farm_* tools over stdin/stdout line-delimited
JSON-RPC. Zero network calls, zero credentials, zero signing.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from studio import farm_preview, toolchain


def handle_request(req: dict) -> dict:
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": farm_preview.tools()}}

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str) or not name.startswith("crust_farm_"):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"UNKNOWN_TOOL: Tool '{name}' is not in DEFAI read-only scope.", "data": {"error_code": "UNKNOWN_TOOL"}},
            }
        try:
            res = toolchain.call_tool(name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": res}
        except farm_preview.FarmPreviewError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc), "data": {"error_code": exc.code}},
            }
        except ValueError as exc:
            msg = str(exc)
            code = "UNEXPECTED_ARGUMENTS" if "Unexpected or missing" in msg else "INVALID_PARAMS"
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": msg, "data": {"error_code": code}},
            }

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            resp = handle_request(req)
        sys.stdout.write(json.dumps(resp, sort_keys=True) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
