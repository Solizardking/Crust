"""Writes components.json: what each part of the stack has shown, who ran it, and what is missing. Edit here, then run this file."""
import json
from pathlib import Path

PULL = "https://github.com/Solizardking/Crust/pull/"
EVIDENCE = {"live_devnet": "Read from Devnet now", "two_machines": "Run by the project on two machines", "author": "Run by its author only"}


def part(id, name, gate, evidence, summary, shown, missing, links, commit=None):
    return {"id": id, "name": name, "gate": gate, "evidence": evidence, "evidence_text": EVIDENCE[evidence], "summary": summary, "shown": [{"label": a, "value": b} for a, b in shown],
            "missing": missing, "commit": commit, "links": [{"text": a, "url": b} for a, b in links], "independent_review": False, "mainnet_ready": False}


PARTS = [
    part("oracle", "Percolator market", "Devnet test", "live_devnet", "A SOL/USD market with test tokens. It stops by itself when its price is older than 30 seconds.",
         [("Program", "read back from Devnet, compared with the tested file"), ("Price", "Chainlink's Devnet account"), ("Older upstream tests", "84 of 148 pass with the price stop")],
         ["The 64 upstream tests that fail need a review one by one", "Funding, liquidation and emergency exit over a full life", "A price source that mainnet can use", "Weeks of steady running and an outside review"],
         [("Devnet test, #1275", PULL + "1275"), ("Price stop, #1255", PULL + "1255")], "ea4a32387ac4e5687d21f821647fb0efb0d6676e"),
    part("validator", "Crust validator", "Local only", "two_machines", "Runs recorded blocks from a private Agave 4.5.2 cluster in Crust's own bank and compares every result.",
         [("Blocks", "68, slots 5 to 72"), ("Transactions", "168 of 168 the same"), ("Accounts", "30 of 30 modeled ones the same"), ("Recent blockhashes", "73 of 73 the same")],
         ["Seven accounts of the runtime itself are not modeled, so there is no bank hash", "Voting, fork choice and consensus do not exist yet", "It does not follow Devnet by itself"],
         [("Replay, #1286", PULL + "1286"), ("Second machine, #1290", PULL + "1290")], "7da8d17d10f5c1cf988d089fe8a116b8585b628e"),
    part("amm", "Crust AMM", "Local only", "author", "The same swap in fewer compute units, with a Lean theorem for most paths of the compiled file.",
         [("Swap without logs", "67.5 compute units, was 95.5"), ("Swap with logs", "267.5 compute units, was 295.5"), ("Paths with a theorem", "79 of 96"), ("Size", "4,080 bytes, was 3,288")],
         ["17 paths are tested and have no theorem", "Very large pools gain little, and some refused calls cost more", "Deposits and withdrawals over a full life", "No pool is deployed"],
         [("Faster swap, #1258", PULL + "1258"), ("Linked receipt, #1260", PULL + "1260"), ("Sandbox page, #1269", PULL + "1269")], "4212cf3fc7e748c8502b67a126bdadfdae776685"),
    part("lean-client", "Lean Solana client", "Local only", "author", "Checks small state changes with Lean, apart from the code that made them.",
         [("Lean and native runs", "7,650 the same"), ("Broken inputs", "7 of 7 refused"), ("Theorems over all 64-bit inputs", "3")],
         ["It covers a few functions, not Solana's state", "Snapshots, shreds and signatures"],
         [("lean-solana-client #45", "https://github.com/Solizardking/lean-solana-client/pull/45")], "5a2970fae579ebc02491534fe52f94a268deda46"),
    part("agent-kit", "Agent Kit", "Local only", "author", "Fixed rules an agent has to pass before it may act, with a journal of every step.",
         [("Lean checks", "6 and 14 pass"), ("Tools for other agents", "local only")],
         ["The proofs cover the rules, not what an agent decides", "It cannot sign or send, on purpose", "A security review before any public server"],
         [("Lifecycle, #1288", PULL + "1288"), ("Lean audit, #1287", PULL + "1287")], "8d1262f7ea37b4c1b054ba0c40e8f0bce330a567"),
    part("launchpad", "Launchpad", "Devnet test", "author", "Launch and trade test tokens on a bonding curve. It has its own site and server.",
         [("Network", "Devnet and test tokens"), ("Mainnet", "refused")],
         ["No outside audit", "This page does not measure it"],
         [("launch.crust.trade", "https://launch.crust.trade")])]

if __name__ == "__main__":
    Path(__file__).with_name("components.json").write_text(json.dumps({"schema": "crust/stack-components/v1", "reviewed_on": "2026-12-30", "components": PARTS}, indent=1) + "\n")
