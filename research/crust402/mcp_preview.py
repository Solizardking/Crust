"""A local MCP server (stdio) that lets an agent read about Crust402. It is not part of the hosted tools.

    python mcp_preview.py            # then speak JSON-RPC, one message in a line

Four tools, all read-only. None pays, signs, sends, runs a proof, opens an address or takes a path.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crust402                                                             # noqa: E402
import evidence                                                             # noqa: E402

LINE, VERSION = 16_384, "2025-06-18"
NOTE = "Test only. Made-up names and amounts. Nothing here is a payment, a permission to pay, or a sign that something is safe."


def listing(_):
    """Every piece of evidence in one line each."""
    data = evidence.index()
    return {"schema": data["schema"], "kinds": data["kinds"], "evidence": [{k: row[k] for k in ("id", "kind", "title", "status")} for row in data["evidence"]]}


def one(args):
    """One piece in full, with the hashes worked out now, from the files next to this server."""
    found = [row for row in evidence.index()["evidence"] if row["id"] == args["id"]]
    if not found:
        raise ValueError("unknown id, ask crust402_list")
    return {**found[0], "hashed": "now", "proof_run_by_this_call": False}


def example(_):
    """The one made-up story: a quote in x402 form, each step with its reason, and the receipts."""
    steps, receipts = [], []
    for words, reason, state, receipts in crust402.story():
        steps.append({"what": words, "done": reason == 0, "reason": None if reason == 0 else crust402.REASONS[reason], "payer": str(state[0]), "service": str(state[1]), "permission_left": str(state[2])})
    return {"quote": crust402.as_x402(crust402.Quote(1, 7, 9, 250, 42, 100)), "steps": steps, "receipts": [crust402.view(r) for r in receipts]}


def preview(args):
    """Would this made-up request fit a fresh permission? It keeps nothing, and the answer is about numbers only."""
    numbers = {}
    for key in ("price", "paid", "most_at_once", "most_in_all", "payer_has"):
        if not args[key].isascii() or not args[key].isdigit() or len(args[key]) > 20 or int(args[key]) >= crust402.U64:
            raise ValueError(f"{key} must be a whole number below 2^64, as text")
        numbers[key] = int(args[key])
    quote = crust402.Quote(1, 7, 9, numbers["price"], 1, 100)
    reason = crust402.why(crust402.Permission(7, 9, numbers["most_at_once"], 100), crust402.State(numbers["payer_has"], 0, numbers["most_in_all"]), crust402.Request(quote, 7, 9, numbers["paid"], 1, 1, True))
    return {"fits": reason == 0, "reason": None if reason == 0 else crust402.REASONS[reason], "executed": False}


TEXT = {"type": "string", "maxLength": 64}
TOOLS = {"crust402_list": (listing, {}), "crust402_evidence": (one, {"id": TEXT}), "crust402_example": (example, {}), "crust402_preview": (preview, {k: TEXT for k in ("price", "paid", "most_at_once", "most_in_all", "payer_has")})}


def describe():
    return [{"name": name, "description": f"{call.__doc__} {NOTE}", "inputSchema": {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False},
             "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}} for name, (call, fields) in TOOLS.items()]


def call(params):
    name, args = params.get("name"), params.get("arguments", {})
    if type(name) is not str or name not in TOOLS:
        raise ValueError("unknown tool")
    work, fields = TOOLS[name]
    if type(args) is not dict or set(args) != set(fields) or any(type(v) is not str or len(v) > TEXT["maxLength"] for v in args.values()):
        raise ValueError(f"wrong arguments, needed: {', '.join(fields) or 'none'}")
    return {"note": NOTE, "read_only": True, "data": work(args)}


def answer(message):
    """The reply to one message, or nothing if it wants none."""
    if type(message) is not dict or message.get("jsonrpc") != "2.0" or type(message.get("method")) is not str:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "not a request"}}
    method, params = message["method"], message.get("params", {})
    if "id" not in message:
        return None
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    if method == "initialize":
        return {**reply, "result": {"protocolVersion": VERSION, "capabilities": {"tools": {}}, "serverInfo": {"name": "crust402-preview", "version": "0.1.0"}, "instructions": NOTE}}
    if method == "ping":
        return {**reply, "result": {}}
    if method == "tools/list":
        return {**reply, "result": {"tools": describe()}}
    if method != "tools/call" or type(params) is not dict:
        return {**reply, "error": {"code": -32601, "message": "no such method"}}
    try:
        found, wrong = call(params), False
    except ValueError as error:
        found, wrong = {"error": str(error)}, True
    return {**reply, "result": {"content": [{"type": "text", "text": json.dumps(found, ensure_ascii=False)}], "structuredContent": found, "isError": wrong}}


def unique(pairs):
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("the same key twice")
    return dict(pairs)


def main():
    for line in iter(lambda: sys.stdin.buffer.readline(LINE + 1), b""):
        if len(line) > LINE:
            sys.exit("a message that is too long")
        try:
            reply = answer(json.loads(line, object_pairs_hook=unique))
        except (ValueError, RecursionError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not JSON"}}
        if reply:
            print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
