"""What this copy of Crust contains, worked out from the copy itself.

Five questions are answered separately, because one word such as "deployed" can't answer them all:

* source      Are the files in this copy, and which merge brought them in?
* deployment  Does this server offer tools for it? Is there a site, which this server hasn't checked?
* evidence    Which recorded receipts are there, with their hashes? Who ran them?
* network     Which chain can it touch?
* freshness   Is the answer a file, or something looked up when you ask?

Only the merges are stored, in ``mcp-inventory.json``. ``tools/mcp_inventory.py`` reads them from Git, because the hosted
copy has no Git history. Nothing here says that something is safe, and a merge says nothing about a deployment.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path

from studio import evidence

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "studio" / "mcp-inventory.json"

# id: title, the pull requests, its files, its receipts, its MCP tools, its site, network, freshness, scope, caveats
COMPONENTS = {
    "sdk": {
        "title": "Crust Python & TypeScript SDK", "pulls": [], "paths": ["sdk/python", "sdk/typescript"], "receipts": [],
        "tools": [], "site": None, "network": "devnet or local",
        "scope": "Typed client helpers, address validation, and read-only evidence wrappers.",
        "caveats": ["No custody or automatic signing; callers control their own wallets."],
    },
    "proof-studio": {
        "title": "Crust Proof Studio", "pulls": [1304], "paths": ["studio/proof_studio.py"], "receipts": [],
        "tools": [], "site": "https://studio.crust.trade", "network": "none",
        "scope": "Committed .crust starter templates, compile/check/replay, and pinned Lean scope.",
        "caveats": ["Model proofs are not automatically compiled-ELF equivalence proofs."],
    },
    "agent-kit": {
        "title": "Crust Agent Kit (M0/M2 research)", "pulls": [1282, 1288], "paths": ["research/agent-kit"], "receipts": [],
        "tools": [], "site": None, "network": "none",
        "scope": "Solana-native agent kit combining Lean and .crust constitution models.",
        "caveats": ["Research prototype; local CLI only, not a hosted signing agent."],
    },
    "crust-das": {
        "title": "crustDAS (SPL Token & Token-2022 vertical slice)", "pulls": [1370, 1388], "paths": ["research/crust-das"],
        "receipts": ["research/crust-das/receipt-v3.json"], "tools": [], "site": None, "network": "none",
        "scope": "Offline SPL Token and Token-2022 mints and accounts, with a local JSON-RPC server and Lean theorems about the index.",
        "caveats": ["No hosted DAS API: run it locally.", "Metaplex Token Metadata/Core and Bubblegum are not yet included.",
                    "A dataset root is not a Solana bank hash."],
    },
    "privacy-rings": {
        "title": "Crust Privacy Rings (reference model)", "pulls": [1371], "paths": ["research/crust-privacy"],
        "receipts": ["research/crust-privacy/receipt-das-v2.json"], "tools": [], "site": None, "network": "none",
        "scope": "Scoped asset membership, bounded balance threshold, and policy authorization.",
        "caveats": ["Non-ZK reference model only — privacy hashes are NOT zero-knowledge proofs.", "No anonymity and no private transfer."],
    },
    "defai-connect": {
        "title": "DeFAI CONNECT (C0/C1 unsigned action plans)", "pulls": [1373], "paths": ["research/defai-connect"],
        "receipts": ["research/defai-connect/receipt-das-v2.json"], "tools": [], "site": None, "network": "none",
        "scope": "Read-only asset and stake discovery, policy checks, and unsigned action plan previews from fixtures.",
        "caveats": ["Produces unsigned action previews only — never builds, signs, or broadcasts transactions.",
                    "Oracle M30 attachment is REFERENCE_ONLY."],
    },
    "pq-verifier": {
        "title": "Post-Quantum Verifier Gates", "pulls": [], "paths": ["verify/pq_gate.py", "verify/pq_registry_gate.py"], "receipts": [],
        "tools": [], "site": None, "network": "none",
        "scope": "Local gate checks for post-quantum registry receipts.",
        "caveats": ["Local receipt verification only; not an on-chain mainnet verifier deployment."],
    },
    "firecrust": {
        "title": "Firecrust / Crust Crawler Evidence", "pulls": [1337, 1345], "paths": ["research/firecrust"], "receipts": [],
        "tools": [], "site": None, "network": "none",
        "scope": "Read-only crawler evidence discovery.",
        "caveats": ["Public arbitrary URL crawl/extract is disabled pending separate SSRF and resource review."],
    },
    "lean-indexer": {
        "title": "Crust Lean Indexer (I0-I2 vertical slice)", "pulls": [1383, 1386, 1378], "paths": ["research/crust-indexer", "studio/indexer_mcp.py"],
        "receipts": [], "site": None, "network": "none",
        "tools": ["crust_index_status", "crust_index_get_block", "crust_index_get_transaction", "crust_index_get_program_activity",
                  "crust_index_verify_query", "crust_index_get_checkpoint"],
        "scope": "Offline block and transaction index over the pinned CV-STATE-01 capture. It doesn't follow a live chain.",
        "caveats": ["Index Merkle root is NOT Solana consensus.",
                    "The capture used confirmed commitment and omitted previousBlockhash (labeled confirmed-local)."],
    },
    "epoch-stakes": {
        "title": "Crust Epoch Stakes (read-only adapter, proofs, native check, shadow observer)", "pulls": [1374, 1376, 1377, 1379],
        "paths": ["research/epoch-stakes"],
        "receipts": ["research/epoch-stakes/receipt.json", "research/epoch-stakes/tower-parity-receipt.json", "research/epoch-stakes/lean/lean-receipt.json"],
        "tools": ["crust_epoch_stakes_evidence"], "site": None, "network": "none",
        "scope": "Structural checks of epoch-stake accounts against generated cases and a pinned reference.",
        "caveats": ["Not authenticated runtime state.", "Voting is NO-GO."],
    },
    "percolator-m31": {
        "title": "Percolator M31 local market lifecycle and stale reduce-only candidate", "pulls": [1352, 1361], "paths": ["research/percolator-oracle/m31", "research/percolator-oracle/m31-stale"],
        "receipts": [], "tools": [], "site": None, "network": "none",
        "scope": "Local populated two-party lifecycle, and a local candidate for reducing a position while the price is stale.",
        "caveats": ["The live Devnet market does not run this."],
    },
    "launchpad": {
        "title": "Crust Launchpad (Devnet test fair-launch)", "pulls": [1271], "paths": ["studio/evidence_mcp.py"], "receipts": [],
        "tools": ["crust_launchpad_status"], "site": "https://launch.crust.trade", "network": "devnet (mainnet NO-GO)",
        "scope": "Devnet test-only fair-launch discovery and research .crust artifacts.",
        "caveats": ["Devnet test tokens only; mainnet is NO-GO; no signing or custody."],
    },
}


@lru_cache(maxsize=1)
def merges() -> dict:
    """Pull request number, as text, to the merge that Git recorded. ``None`` means that no merge was found."""
    return json.loads(FILE.read_text(encoding="utf-8"))["merges"]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tool_names() -> tuple[list[str], list[str]]:
    """The tools of the hosted list, and those that only a local Studio offers. Straight from the list that is served."""
    from studio import hub

    names = [t["name"] for t in hub.MCP_TOOLS]
    return [n for n in names if n not in hub.LOCAL_ONLY], [n for n in names if n in hub.LOCAL_ONLY]


def writing_tools() -> list[str]:
    """The tools that change something: a public hub card, or test SOL from the faucet. None of them reaches mainnet."""
    from studio import hub

    return [t["name"] for t in hub.MCP_TOOLS if not t["annotations"]["readOnlyHint"]]


def pull(number: int) -> dict:
    merge = merges().get(str(number))
    return {"number": number, "url": f"https://github.com/Solizardking/Crust/pull/{number}",
            "state": "merged" if merge else "no_merge_found", "merge_commit": merge and merge["commit"],
            "merged_at": merge and merge["at"], "head": merge and merge["head"]}


def source(name: str) -> dict:
    """``merged`` needs both: a merge in Git, and the files in this copy."""
    c = COMPONENTS[name]
    here = all((ROOT / p).exists() for p in c["paths"])
    pulls = [pull(n) for n in c["pulls"]]
    state = "not_in_this_copy" if not here else "merged" if any(p["state"] == "merged" for p in pulls) else "in_this_copy"
    return {"state": state, "paths": c["paths"], "pull_requests": pulls}


def deployment(name: str) -> dict:
    c, running = COMPONENTS[name], evidence.commit()
    hosted = set(tool_names()[0])
    return {"state": "tools_on_this_server" if set(c["tools"]) & hosted else "separate_site_not_checked" if c["site"] else "not_hosted",
            "tools": c["tools"], "site": c["site"], "running_commit": running,
            "note": "Merged source is not a deployment. " + ("This server runs the commit named here." if running
                                                              else "This server doesn't know which commit it runs.")}


def receipts(name: str) -> dict:
    found = []
    for rel in COMPONENTS[name]["receipts"]:
        path = ROOT / rel
        found.append({"path": rel, "sha256": _digest(path) if path.is_file() else None})
    return {"state": "recorded" if found and all(r["sha256"] for r in found) else "missing" if found else "none_listed",
            "run_by": "the authors" if found else None, "independent_replay": "none recorded here",
            "receipts": found, "note": "A hash shows which file this is, not that its claims are right. Nothing was run to answer you."}


def status(name: str) -> str:
    """The one-word status that v1 clients read. The separate fields say more."""
    where = deployment(name)["state"]
    if source(name)["state"] == "not_in_this_copy":
        return "unsupported"
    if where == "tools_on_this_server":
        return "deployed" if evidence.commit() else "local_only"
    return "not_checked" if where == "separate_site_not_checked" else "local_only"


def component(name: str) -> dict:
    c, src = COMPONENTS[name], source(name)
    return {"component": name, "title": c["title"], "status": status(name), "cluster": c["network"], "network": c["network"],
            "source_pr": " / ".join(f"#{p['number']} ({'merged' if p['state'] == 'merged' else 'not merged'})" for p in src["pull_requests"]) or "main",
            "scope": c["scope"], "caveats": c["caveats"], "source": src, "deployment": deployment(name),
            "execution_evidence": receipts(name), "freshness": {"kind": "files_in_this_copy", "observed_at": None}}


def listed_tools() -> list[dict]:
    """Every tool with where it runs and a hash of its input schema, for the inventory file and the portal."""
    from studio import hub, toolchain

    local = set(tool_names()[1])
    return [{"name": t["name"], "where": "local_studio_only" if t["name"] in local else "hosted_and_local",
             "read_only": t["annotations"]["readOnlyHint"],
             "metered": t["name"] in toolchain.METERED, "description": t["description"],
             "input_schema_sha256": hashlib.sha256(json.dumps(t["inputSchema"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()}
            for t in hub.MCP_TOOLS]
