"""One inventory, and everything that repeats it. No network."""
import json
import re
import sys
import unittest
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "sdk" / "python")]

import mcp_inventory  # noqa: E402
from crust_sdk.chain_index import ChainIndexClient  # noqa: E402
from studio import hub, mcp2_catalog, release_inventory as inv, toolchain  # noqa: E402
from studio.caller import LOCAL, Caller  # noqa: E402

STORED = json.loads(inv.FILE.read_text(encoding="utf-8"))
COMMIT = "a" * 40


def listed(local, caller=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    return {t["name"]: t for t in hub.mcp_handle(body, caller=caller)[1]["result"]["tools"]}


class SameEverywhere(unittest.TestCase):
    def test_every_written_copy_is_current(self):
        for rel, text in mcp_inventory.outputs():
            self.assertEqual((ROOT / rel).read_text(encoding="utf-8"), text, rel + ": run tools/mcp_inventory.py --write")

    def test_the_server_lists_what_the_inventory_says(self):
        where = {t["name"]: t["where"] for t in STORED["tools"]}
        hosted, local = listed(False, Caller("oauth:x")), listed(True, LOCAL)
        self.assertEqual(set(local), set(where))
        self.assertEqual(set(hosted), {n for n, w in where.items() if w == "hosted_and_local"})
        self.assertEqual(set(local) - set(hosted), {"crust_verify_prepare", "crust_verify_job_status", "crust_verify_artifact"})

    def test_local_only_tools_refuse_a_hosted_caller(self):
        for name in inv.tool_names()[1]:
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}
            for caller in (None, Caller("oauth:x")):
                out = hub.mcp_handle(body, caller=caller)[1]
                self.assertTrue("error" in out or out["result"].get("isError"), name)

    def test_each_tool_is_in_one_group(self):
        count = Counter(n for g in mcp2_catalog.CAPABILITY_CATALOG for n in g["tools"])
        self.assertEqual(count, Counter(t["name"] for t in hub.MCP_TOOLS))
        for group in mcp2_catalog.CAPABILITY_CATALOG:
            self.assertLessEqual(set(group["components"]), set(inv.COMPONENTS))

    def test_the_tools_that_write(self):
        self.assertEqual(inv.writing_tools(), ["crust_hub_register_bot", "crust_hub_publish_receipt", "crust_faucet_claim"])
        self.assertEqual(set(inv.writing_tools()), set(hub.MCP_WRITE_TOOLS))

    def test_schemas_are_closed(self):
        for tool in hub.MCP_TOOLS:
            self.assertIs(tool["inputSchema"]["additionalProperties"], False, tool["name"])

    def test_the_portal_marks_local_tools(self):
        html = (ROOT / mcp_inventory.PORTAL).read_text(encoding="utf-8")
        hosted, local = html.split(mcp_inventory.START)[1].split(mcp_inventory.END)[0].split("more in a local Studio only")
        names = lambda part: set(re.findall(r"<b>(crust_\w+)</b>", part))  # noqa: E731
        self.assertEqual((names(hosted), names(local)), tuple(map(set, inv.tool_names())))

    def test_index_tools_rest_routes_and_sdk(self):
        table = {"crust_index_status": ("status", "/api/v1/index/status"), "crust_index_get_checkpoint": ("get_checkpoint", None),
                 "crust_index_get_block": ("get_block", "/api/v1/index/blocks/"),
                 "crust_index_get_transaction": ("get_transaction", "/api/v1/index/transactions/"),
                 "crust_index_get_program_activity": ("get_program_activity", "/api/v1/index/programs/"),
                 "crust_index_verify_query": ("verify_query", None)}  # None: MCP and SDK only
        self.assertEqual(set(table), {n for n in toolchain.TOOL_NAMES if n.startswith("crust_index_")})
        server = (ROOT / "studio/__main__.py").read_text(encoding="utf-8")
        self.assertEqual({r for _, r in table.values() if r} | {"/api/v1/index/"}, set(re.findall(r'"(/api/v1/index/[a-z/]*)"', server)))
        specs = {t["name"]: set(t["inputSchema"]["properties"]) for t in toolchain.TOOLS}
        for tool, (method, _) in table.items():
            code = getattr(ChainIndexClient, method).__code__
            taken = set(code.co_varnames[1:code.co_argcount + code.co_kwonlyargcount])
            self.assertEqual(taken, specs[tool], tool)


class SeparateAnswers(unittest.TestCase):
    def test_merged_needs_a_merge_and_the_files(self):
        self.assertEqual(inv.source("crust-das")["state"], "merged")
        with patch.object(inv, "merges", lambda: {}):
            self.assertEqual(inv.source("crust-das")["state"], "in_this_copy")
        with patch.dict(inv.COMPONENTS["crust-das"], paths=["research/not-here"]):
            self.assertEqual(inv.source("crust-das")["state"], "not_in_this_copy")
            self.assertEqual(inv.status("crust-das"), "unsupported")

    def test_a_merge_never_means_hosted_or_run(self):
        for name in inv.COMPONENTS:
            c = inv.component(name)
            self.assertEqual(c["execution_evidence"]["independent_replay"], "none recorded here")
            self.assertNotEqual(c["execution_evidence"]["state"], "missing", name)
            self.assertNotIn("verified", c)
        with patch("studio.evidence.commit", lambda: COMMIT):
            self.assertEqual(inv.component("crust-das")["status"], "local_only")
            self.assertEqual(inv.component("proof-studio")["status"], "not_checked")
            self.assertEqual(inv.component("lean-indexer")["deployment"]["running_commit"], COMMIT)

    def test_deployed_needs_a_known_running_commit(self):
        states = lambda: {c["id"]: c["status"] for c in mcp2_catalog.capabilities({})["capabilities"]}  # noqa: E731
        with patch("studio.evidence.commit", lambda: None):
            self.assertEqual(set(states().values()), {"local_only"})
        with patch("studio.evidence.commit", lambda: COMMIT):
            now = states()
            self.assertEqual(now.pop("verification-jobs"), "local_only")
            self.assertEqual(set(now.values()), {"deployed"})

    def test_a_missing_receipt_is_missing(self):
        with patch.dict(inv.COMPONENTS["crust-das"], receipts=["research/crust-das/none.json"]):
            self.assertEqual(inv.receipts("crust-das")["state"], "missing")

    def test_open_pull_requests_stay_unmerged(self):
        self.assertEqual(inv.pull(1378)["state"], "no_merge_found")
        self.assertEqual(mcp2_catalog.epoch_stakes_evidence()["draft_stack"], [])
        self.assertEqual(mcp2_catalog.capabilities({})["reconciled_drafts"]["#1370"]["status"], "merged")


class MarketAge(unittest.TestCase):
    NOW = datetime(2026, 12, 31, 12, 0, 40, tzinfo=timezone.utc)

    def look(self, age=5, checked="2026-12-31T12:00:30Z", status="open", ok=True, data=None):
        data = {"checked_at": checked, "markets": {"percolator": {"status": status, "price_age_seconds": age}}} if data is None else data
        return mcp2_catalog._market({"ok": ok, "observed_at": "x", "data": data, "error": "no"}, self.NOW)

    def test_the_wait_counts_too(self):
        self.assertEqual((self.look(5)["status"], self.look(5)["age_seconds"]), ("observed_fresh", 15))
        self.assertEqual(self.look(20)["status"], "observed_fresh")
        self.assertEqual(self.look(20, checked="2026-12-31T12:00:29.999999Z")["status"], "stale_or_unknown")
        self.assertEqual((self.look(21)["status"], self.look(21)["age_seconds"]), ("stale_or_unknown", 31))

    def test_no_guessing(self):
        for age in (None, True, -1, 5.0, float("nan"), "5"):
            self.assertEqual(self.look(age)["status"], "stale_or_unknown", age)
        for case in (dict(checked="soon"), dict(checked=None), dict(checked="2026-12-31T12:01:30Z"), dict(checked="2026-12-31T12:00:30"),
                     dict(status="paused"), dict(data={"age_seconds": 1}), dict(data=[]), dict(data={"markets": None})):
            self.assertEqual(self.look(**case)["status"], "stale_or_unknown", case)
        self.assertEqual(self.look(ok=False)["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
