import copy
import json
import unittest
from unittest.mock import patch
from studio import hub, passport_mcp, toolchain
from studio.caller import Caller

DATA = json.loads(passport_mcp.ROOT.joinpath("site/proofs.json").read_bytes())
ROWS = {p["key"]:p for p in DATA["passports"]}
P = ROWS["exact-canary-lean"]
ID = P["id"]

def call(name, **args):
    return toolchain.call_tool("crust_passport_"+name, args)

class PassportMCP(unittest.TestCase):
    def test_registered_hosted_rpc(self):
        caller = Caller("oauth:test")
        msg = {"jsonrpc":"2.0","id":1,"method":"tools/list"}
        tools = {t["name"]:t for t in hub.mcp_handle(msg, caller=caller)[1]["result"]["tools"]}
        for name in toolchain.PASSPORT_TOOLS:
            self.assertTrue(tools[name]["annotations"]["readOnlyHint"])
            self.assertFalse(tools[name]["inputSchema"]["additionalProperties"])
        msg.update(method="tools/call",params={"name":"crust_passport_get","arguments":{"passport_id":ID}})
        result = hub.mcp_handle(msg,caller=caller)[1]["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["passport"],P)

    def test_search(self):
        self.assertEqual(call("search",limit=1)["total"],DATA["count"]-len(DATA["revoked"]))
        self.assertEqual(len(call("search",limit=1)["results"]),1)
        self.assertEqual(call("search",query=P["artifact"]["sha256"])["results"][0]["artifact"]["sha256"],P["artifact"]["sha256"])
        self.assertTrue(all(p["track"]=="Percolator" for p in call("search",track="Percolator")["results"]))
        for bad in [{"limit":True},{"limit":21},{"offset":-1},{"query":""},{"track":42},{"extra":1}]:
            with self.assertRaises(ValueError):call("search",**bad)

    def test_verification_pinned_actual_bytes(self):
        v=call("verify",passport_id=ID)
        self.assertTrue(v["identity_matches"])
        self.assertTrue(v["all_listed_receipts_match"])
        self.assertFalse(v["proof_reexecuted"])
        self.assertEqual(v["recorded_status"],P["status"])
        for e in v["evidence"]:
            r=call("receipt",passport_id=ID,sha256=e["sha256"])
            self.assertEqual(r["sha256"],e["sha256"])
        for digest in ["a"*64,"../etc/passwd","https://example.com"]:
            with self.assertRaises(ValueError):call("receipt",passport_id=ID,sha256=digest)
        with patch("studio.proof_passports.receipt",return_value=None):
            self.assertFalse(call("verify",passport_id=ID)["all_listed_receipts_match"])

    def test_no_receipt_is_not_a_mismatch(self):
        for row in DATA["passports"]:
            listed=[e for e in passport_mcp._receipts(row) if e["listed"]]
            self.assertIs(call("verify",passport_id=row["id"])["all_listed_receipts_match"],True if listed else None)

    def test_every_card_matches(self):
        for row in DATA["passports"]:
            if row["id"] in DATA["revoked"]:continue
            v=call("card",passport_id=row["id"])
            self.assertTrue(v["preview_matches"])
            self.assertFalse(v["official_issuance_established"])
            self.assertFalse(v["mint_performed"])
            self.assertIsNone(v["unsigned_transaction"])

    def test_card_tamper(self):
        with patch("studio.proof_passports.read",return_value=b"wrong"):
            with self.assertRaises(ValueError):call("card",passport_id=ID)

    def test_revoked_unknown_and_mutation(self):
        for ident in ["a"*64,"../secret",42]:
            with self.assertRaises(ValueError):call("get",passport_id=ident)
        d=copy.deepcopy(DATA);d["revoked"][ID]="test"
        with patch.object(passport_mcp,"_catalog",return_value=(d,"x")):
            with self.assertRaises(ValueError):call("get",passport_id=ID)
            self.assertNotIn(ID,[r["id"] for r in call("search",query=ID)["results"]])
        d=copy.deepcopy(DATA);p=next(r for r in d["passports"] if r["id"]==ID);p["revision"]="b"*40
        with patch.object(passport_mcp,"_catalog",return_value=(d,"x")):
            with self.assertRaises(ValueError):call("verify",passport_id=ID)

    def test_plan_never_executes(self):
        res=call("reproduce_plan",passport_id=ID)
        self.assertEqual(res["commands"],P["commands"])
        self.assertFalse(res["proof_reexecuted"])
        self.assertFalse(res["authenticated_chain_state"])

if __name__=="__main__":unittest.main()
