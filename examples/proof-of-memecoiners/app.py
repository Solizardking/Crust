"""Proof of Memecoiners: a local, read-only view of recorded Crust proofs. It runs no proofs and takes no uploads."""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import socket
import sys
import threading

import evidence
from evidence import Refused, Store

VERSION = "0.2.0"
MAX_BODY = 32_768
CONNECTION_SECONDS = 10
MAX_CONNECTIONS = 32
PROTOCOLS = ("2025-11-25", "2025-06-18")
STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8")}
STORE = Store()


def _tool(name, title, description, properties=None, required=()):
    schema = {"type": "object", "properties": properties or {}, "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return {"name": name, "title": title, "description": description, "inputSchema": schema,
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}


PROGRAM = {"program": {"type": "string", "enum": ["agent_budget", "token_escrow", "launch_curve"]}}
TOOLS = [
    _tool("pom_catalog", "Recorded proofs", "List the three example programs, what was checked for each, and what was not. "
          "These are recorded results. No proof is run."),
    _tool("pom_receipt", "One recorded receipt", "Return one program's recorded proof receipt after checking its pinned bytes. "
          "A receipt is a record, not a new proof.", PROGRAM, ["program"]),
    _tool("pom_negative_control", "Broken versions", "Show the versions with one guard changed, the rule each one broke and the "
          "input that broke it, and the versions that still prove without a guard because no rule asks for it. "
          "Leave out program to see all of them.", PROGRAM),
]


def call_tool(store: Store, name: str, args: dict) -> dict:
    schema = next(t for t in TOOLS if t["name"] == name)["inputSchema"]
    if set(args) - set(schema["properties"]) or set(schema.get("required", ())) - set(args):
        raise Refused("unexpected or missing argument")
    program = args.get("program")
    if "program" in args and (type(program) is not str or program not in PROGRAM["program"]["enum"]):
        raise Refused("unknown program")
    if name == "pom_catalog":
        return store.catalog()
    if name == "pom_receipt":
        raw, _ = store.raw(program, "receipt")
        return {"program": program, "receipt_sha256": evidence.digest(raw), "proof_executed_by_service": False,
                "receipt": evidence.parse(raw)}
    m = store.manifest()
    pick = lambda kind: sorted(n for n, x in m[kind].items() if program in (None, x["program"]))
    return {"proof_executed_by_service": False, "broken_versions": [store.broken(n) for n in pick("broken")],
            "rule_gaps": [store.gap(n) for n in pick("gaps")]}


def rpc(store: Store, req):
    """One MCP message. Returns the reply, or None when there is nothing to reply to."""
    def error(code, message, ident=None):
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}
    if type(req) is not dict or req.get("jsonrpc") != "2.0" or set(req) - {"jsonrpc", "id", "method", "params", "result", "error"}:
        return error(-32600, "Invalid request")
    if "method" not in req:
        # A reply from the client. This server asks nothing, so there is nothing to match it with.
        return None if "id" in req and ("result" in req) != ("error" in req) else error(-32600, "Invalid request")
    method, params, ident = req["method"], req.get("params", {}), req.get("id")
    if type(method) is not str or "result" in req or "error" in req or ("id" in req and type(ident) not in (str, int)):
        return error(-32600, "Invalid request")
    if type(ident) is str and len(ident) > 256:
        return error(-32600, "Invalid request")
    if "id" not in req:
        return None
    if type(params) is not dict:
        return error(-32602, "Invalid params", ident)

    def result(value):
        return {"jsonrpc": "2.0", "id": ident, "result": value}
    if method == "initialize":
        asked = params.get("protocolVersion")
        if type(asked) is not str or type(params.get("capabilities")) is not dict or type(params.get("clientInfo")) is not dict:
            return error(-32602, "Invalid params", ident)
        return result({"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {}},
                       "serverInfo": {"name": "proof-of-memecoiners", "version": VERSION},
                       "instructions": "Recorded Crust proofs of three example programs. Read-only. Nothing is run, signed or sent."})
    if method == "ping":
        return result({})
    if method == "tools/list":
        if params.get("cursor") is not None:
            return error(-32602, "Unknown cursor", ident)
        return result({"tools": TOOLS})
    if method != "tools/call":
        return error(-32601, "Method not found", ident)
    name, args = params.get("name"), params.get("arguments", {})
    if set(params) - {"name", "arguments", "_meta"} or type(args) is not dict:
        return error(-32602, "Invalid params", ident)
    if type(name) is not str or name not in {t["name"] for t in TOOLS}:
        return error(-32602, "Unknown tool", ident)
    try:
        data = call_tool(store, name, args)
    except Refused as e:
        return result({"content": [{"type": "text", "text": f"Refused: {e}."}], "isError": True})
    return result({"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}], "structuredContent": data,
                   "isError": False})


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, store: Store = STORE):
        self.store, self.slots = store, threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(("127.0.0.1", port), Handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        def stop():
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        timer = threading.Timer(CONNECTION_SECONDS, stop)
        timer.daemon = True
        timer.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            timer.cancel()
            self.slots.release()

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "pom", ""

    def reply(self, code, data=b"", ctype="application/json; charset=utf-8", extra=()):
        if not isinstance(data, bytes):
            data = json.dumps(data, sort_keys=True).encode()
        self.send_response(code)
        for key, value in (("Content-Type", ctype), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                           ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                           ("Cross-Origin-Resource-Policy", "same-origin"),
                           ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"), *extra):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def allowed(self) -> bool:
        """Only this machine's own pages. A page on another site cannot reach the service by pointing a name at loopback."""
        hosts, origins = self.headers.get_all("Host") or [], self.headers.get_all("Origin") or []
        names = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        if len(hosts) == 1 and hosts[0] in names and (not origins or origins == ["http://" + hosts[0]]):
            return True
        self.reply(403, {"error": "Forbidden origin or host"})
        return False

    def do_GET(self):
        if not self.allowed():
            return
        store, path = self.server.store, self.path
        try:
            if path in STATIC:
                name, ctype = STATIC[path]
                return self.reply(200, evidence.read(store.root, "static/" + name), ctype)
            if path == "/health":
                return self.reply(200, {"service": "proof-of-memecoiners", "version": VERSION, "mode": "local-read-only"})
            if path == "/ready":
                bad = [p["program"] for p in store.catalog()["programs"] if "status" in p]
                return self.reply(503 if bad else 200, {"ready": not bad, "refused": bad})
            if path == "/api/v2/catalog":
                return self.reply(200, store.catalog())
            if path == "/api/v2/manifest":
                store.manifest()
                return self.reply(200, evidence.read(store.root, "MANIFEST.json"))
            m = re.fullmatch(r"/api/v2/programs/([a-z_]{1,40})/(receipt|replay|source)", path)
            if m and m[1] in PROGRAM["program"]["enum"]:
                raw, name = store.raw(m[1], m[2])
                ctype = "text/plain; charset=utf-8" if m[2] == "source" else "application/json"
                return self.reply(200, raw, ctype, [("Content-Disposition", f'attachment; filename="{name}"')])
            if path == "/mcp":
                return self.reply(405, {"error": "This server sends no events. Use POST."}, extra=[("Allow", "POST")])
        except Refused as e:
            return self.reply(503, {"error": f"Evidence refused: {e}"})
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.allowed():
            return
        if self.path != "/mcp":
            return self.reply(404, {"error": "Not found"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Send application/json"})
        length = self.headers.get_all("Content-Length") or []
        if self.headers.get("Transfer-Encoding") is not None or len(length) != 1 or not re.fullmatch(r"[0-9]{1,9}", length[0]):
            return self.reply(411, {"error": "Send one Content-Length"})
        size = int(length[0])
        if size > MAX_BODY:
            return self.reply(413, {"error": "Request too large"})
        version = self.headers.get("MCP-Protocol-Version")
        if version is not None and version not in PROTOCOLS:
            return self.reply(400, {"error": "Unsupported MCP protocol version"})
        raw = self.rfile.read(size)
        if len(raw) != size:
            return self.reply(400, {"error": "Incomplete request"})
        try:
            req = evidence.parse(raw, MAX_BODY)
        except Refused:
            return self.reply(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
        res = rpc(self.server.store, req)
        if res is None:
            return self.reply(202)
        self.reply(400 if res.get("error", {}).get("code") == -32600 else 200, res)

    def log_message(self, fmt, *args):
        """Request lines can hold anything a caller typed, so only the method and the status are written."""
        if fmt.startswith('"%s"') and len(args) > 1:
            sys.stderr.write(f"{self.command} {args[1]}\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--compare", nargs=2, metavar=("PROGRAM", "RECEIPT"), help="compare your receipt with the recorded one and exit")
    a = p.parse_args(argv)
    try:
        if a.compare:
            with Path(a.compare[1]).open("rb") as f:
                out = evidence.compare(STORE, a.compare[0], f.read(evidence.MAX_FILE + 1))
            print(json.dumps(out, indent=1))
            return 0 if out["matches"] else 1
        STORE.manifest()
    except (Refused, OSError) as e:
        print(f"Refused: {e}", file=sys.stderr)
        return 2
    server = Server(a.port)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
