"""Local-only M0 proof-carrying agent harness; no real signing or network."""
import copy
import hashlib
import json
from pathlib import Path
from crust_sdk import LocalVm, address, prove

ROOT = Path(__file__).resolve().parent
U64 = 2**64 - 1
TOOLS = {"fixture_quote": 1, "fixture_risk": 2}



def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def uint(value):
    return type(value) is int and 0 <= value <= U64


class Harness:
    """No wallets, external tools or persistent authority. LocalVm uses synthetic signers."""
    def __init__(self, limit=100, agent_name="demo"):
        if not uint(limit):
            raise ValueError("invalid limit")
        if type(agent_name) is not str or not 1 <= len(agent_name) <= 64 or not agent_name.isascii() or not all(c.isalnum() or c in "-_" for c in agent_name):
            raise ValueError("invalid local agent name")
        self.build = prove(ROOT / "constitution.crust")
        self.vm = LocalVm(self.build)
        self.owner = self.vm.wallet("constitution-owner")
        self.agent = self.vm.wallet("constitution-agent-" + agent_name)
        self.gate = self.vm.address("constitution-" + agent_name)
        app = self.vm.app
        result = self.vm.send(app.create("Constitution", self.gate, payer=self.owner),
                              app.instruction("open", {"gate": self.gate, "owner": self.owner}, {"agent": self.agent, "limit": limit}))
        if not result.ok:
            raise RuntimeError(result.error)
        self.receipts = []

    def state(self):
        return self.vm.read("Constitution", self.gate)

    def propose(self, request):
        """Accept only typed proposals; identity is bound by local harness, never request."""
        if type(request) is not dict or set(request) != {"tool", "nonce", "amount"}:
            raise ValueError("exact proposal fields required")
        if type(request["tool"]) is not str or request["tool"] not in TOOLS or not all(uint(request[k]) for k in ("nonce", "amount")):
            raise ValueError("invalid fixture proposal")
        before = self.vm.data(self.gate)
        intent = digest(request)
        r = self.vm.send(self.vm.app.instruction("admit", {"gate": self.gate, "agent": self.agent},
            {"tool": TOOLS[request["tool"]], "nonce": request["nonce"], "amount": request["amount"], "intent": address(bytes.fromhex(intent))}))
        after = self.vm.data(self.gate)
        if not r.ok and before != after:
            raise RuntimeError("rejected action mutated gate")
        # Pure integer fixture only, deliberately no exchange rate or financial advice.
        result = None if not r.ok else ({"fictional_units": request["amount"] * 2} if request["tool"] == "fixture_quote" else {"fictional_exposure": request["amount"]})
        record = {"schema": "crust.agent-kit.action/v1", "scope": "local-fixture", "intent": dict(request), "intent_sha256": intent,
                  "tool_manifest_sha256": digest(TOOLS),
                  "constitution_elf_sha256": self.build.sha256, "constitution_source_sha256": self.build.receipt["source_sha256"],
                  "previous_receipt_sha256": self.receipts[-1]["receipt_sha256"] if self.receipts else None,
                  "before_sha256": hashlib.sha256(before).hexdigest(), "after_sha256": hashlib.sha256(after).hexdigest(),
                  "admitted": r.ok, "compute_units": r.units, "result": result, "network_used": False, "funds_moved": False}
        record["receipt_sha256"] = digest(record)
        self.receipts.append(record)
        return copy.deepcopy(record)

    def mcp(self, message):
        """Minimal in-process MCP-shaped discovery/dispatch; not a server or authenticated transport."""
        if type(message) is not dict or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"),str):
            raise ValueError("invalid local request")
        if message["method"] == "tools/list":
            result = {"tools": [{"name": name, "description": "Fictional offline computation only",
                                    "inputSchema": {"type": "object", "additionalProperties": False,
                                                    "properties": {"nonce": {"type": "integer", "minimum": 0, "maximum": U64}, "amount": {"type": "integer", "minimum": 1, "maximum": U64}}, "required": ["nonce", "amount"]}} for name in TOOLS]}
        elif message["method"] == "tools/call":
            p = message.get("params")
            if type(p) is not dict or set(p) != {"name", "arguments"} or type(p["arguments"]) is not dict or set(p["arguments"]) != {"nonce", "amount"}:
                raise ValueError("invalid tool call")
            result = {"content": [{"type": "text", "text": canonical(self.propose({"tool": p["name"], **p["arguments"]})).decode()}]}
        else:
            raise ValueError("unsupported method")
        return {"jsonrpc": "2.0", "id": message.get("id"), "result": result}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="demo")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    h = Harness(args.limit, args.name)
    for tool, nonce, amount in [("fixture_quote", 0, 60), ("fixture_risk", 0, 1), ("fixture_risk", 1, 50), ("fixture_risk", 1, 40)]:
        print(canonical(h.propose(dict(tool=tool, nonce=nonce, amount=amount))).decode())
