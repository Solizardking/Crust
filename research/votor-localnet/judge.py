#!/usr/bin/env python3
"""Judges a collected run. Nothing here starts a node, signs or uses a network.

    python3 judge.py EVIDENCE --votor BIN --agave BIN --lean BIN --agave-tree BIN --lean-chain BIN

1. The proved checker of ../votor-lab replays every vote of the log.
2. Every certificate in the blocks passes the checks of ../afterglow: stake from genesis, threshold, real BLS signature.
3. Every signer in those certificates is a node whose log says that it cast that vote, so the log is not only its own witness.
4. Block ids and parents made again from raw shreds are those in the log.
5. The last certified block leads back to the first one, by ../afterglow-v2.
6. Changed traces must be refused.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import lzma
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "afterglow-v2")]
import convert  # noqa: E402
import receipt2  # noqa: E402

v1 = receipt2.v1


def replay(votor: Path, text: str) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile("w", suffix=".trace") as f:
        f.write(text)
        f.flush()
        said = subprocess.run([str(votor), f.name], capture_output=True, text=True, timeout=300).stdout
    return json.loads(said)


def phases(text: str) -> list[dict[str, Any]]:
    """What ended in each phase, as the log tells it."""
    new = lambda name: {"phase": name, "votes": dict.fromkeys("nFsNS", 0), "final_fast": 0, "final_slow": 0}  # noqa: E731
    out = [new("start")]
    for line in text.splitlines():
        if (m := re.search(r"CRUST (phase (\w+)|cut$)", line)):
            out.append(new(m[2] or "cut"))
        elif (m := re.search(r"Voting ([a-z-]+)", line)):
            out[-1]["votes"][{"notarize": "n", "finalize": "F", "skip": "s", "notarize-fallback": "N", "skip-fallback": "S"}[m[1]]] += 1
        elif (m := re.search(r"Finalized Block .* fast: (true|false)", line)):
            out[-1]["final_fast" if m[1] == "true" else "final_slow"] += 1
    return out


def damaged(text: str, blocks: int) -> dict[str, str]:
    """Traces with one change that breaks a rule. Each must be refused at a vote."""
    head, body = text.split("events\n")
    lines = body.splitlines()
    free = set(next(x for x in head.splitlines() if x.startswith("faulty")).split()[1:])
    at = lambda kind, n=0: [i for i, x in enumerate(lines) if x.startswith(kind + " ") and x.split()[1] not in free][n]  # noqa: E731
    make = lambda new: head + "events\n" + "\n".join(new) + "\n"  # noqa: E731
    first, final = at("n", 8), at("F", 4)
    node = lines[first].split()[1]
    slot = [x.split()[1] for x in head.splitlines() if x.startswith("block ")][int(lines[first].split()[2])]
    return {
        "the same notarize vote twice": make(lines[:first + 1] + [lines[first]] + lines[first + 1:]),
        "skip after notarize": make(lines[:first + 1] + [f"s {node} {slot}"] + lines[first + 1:]),
        "finalize a slot without a vote for it": make(lines[:final] + [f"F {lines[final].split()[1]} {int(lines[final].split()[2]) + 40}"] + lines[final:]),
        "fallback skip without a reason": make(lines[:first + 1] + [f"S {node} {slot}"] + lines[first + 1:]),
        "finalize before notarize": make([lines[final]] + lines),
        "a block out of its chain": make([f"n {node} {blocks}"] + lines),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("evidence", type=Path)
    for name in ("votor", "agave", "lean", "agave-tree", "lean-chain"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    folder, problems = args.evidence, []

    def must(what: str, ok: Any) -> None:
        if not ok:
            problems.append(what)

    text = lzma.decompress((folder / "log.txt.xz").read_bytes()).decode()
    log = convert.read(text)
    trace, order = convert.trace(log, log["forgets"])
    said = replay(args.votor, trace)
    must(f"the proved checker refuses the trace: {said}", said["verdict"] == "accepted")

    # Certificates
    genesis_hash = v1.b58(hashlib.sha256(lzma.decompress((folder / "genesis.bin.xz").read_bytes())).digest())
    chain = receipt2.Chain(folder, genesis_hash, *(p.resolve() for p in (args.agave, args.lean, args.agave_tree, args.lean_chain)))
    lines = (folder / "certificates.jsonl").read_bytes().splitlines() + (folder / "more.jsonl").read_bytes().splitlines()
    slots = [json.loads(line)["slot"] for line in lines]
    with ThreadPoolExecutor(4) as pool:
        receipts = list(pool.map(chain.finality.receipt, slots, lines))
    with tempfile.NamedTemporaryFile() as f:
        f.write(chain.finality.genesis)
        f.flush()
        table = json.loads(v1.run(args.agave.resolve(), ["verify", f.name, genesis_hash], lines[0].decode() + "\n")[0])["table"]
    weight = [next((r["stake"] for r in table if log["nodes"].get(r["node"]) == i), 0) for i in range(len(log["nodes"]))]
    must("the stake in the log is not the stake in genesis", all(a * log["stakes"][0] == b * weight[0] for a, b in zip(weight, log["stakes"])))
    cast = {(k, node, slot, block) for k, node, *rest in log["events"] if k != "x" for slot, block in [rest]}
    signatures = 0
    for r in receipts:
        slot, block = r["block"]["slot"], r["block"]["block_id"]
        for c in r["certificates"]:
            for rank in c["signers"]:
                node, signatures = log["nodes"].get(table[rank]["node"]), signatures + 1
                vote = ("F", node, slot, None) if c["kind"] == "Finalize" else ("n", node, slot, convert.b58(block))
                must(f"node {node} signed {vote} and did not log it", vote in cast)

    # Blocks
    known = chain.blocks or {}
    for slot, b in known.items():
        key, parent = (slot, convert.b58(receipt2.block_tree(b)[0])), (b["parent_slot"], convert.b58(b["parent_block_id"]))
        seen = log["blocks"].get(key)
        if seen is not None:
            must(f"block {slot} has another parent in the log", seen == parent)
    compared = sum((s, convert.b58(receipt2.block_tree(b)[0])) in log["blocks"] for s, b in known.items())
    final = {order[i] for i in {*said.get("final_fast", []), *said.get("final_slow", [])}}
    must("a node called a block final and the votes do not", set(log["final"]) <= final | {order[0]})
    must("two final blocks for a slot", len({s for s, _ in log["final"]}) == len(log["final"]))
    must("a certificate for a block that the checker does not call final", all((r["block"]["slot"], convert.b58(r["block"]["block_id"])) in final for r in receipts))

    tip, checkpoint = max(slots), min(slots)
    link = chain.receipt(tip, checkpoint)
    refused = {name: replay(args.votor, t) for name, t in damaged(trace, len(order) - 1).items()}
    for name, r in refused.items():
        must(f"accepted: {name}", r["verdict"] == "refused")

    votes = [e for e in log["events"] if e[0] != "x"]
    top = max(s for s, _ in log["final"])
    parents = {x["parent_slot"] for x in link["ancestry"]["links"]} | {tip}
    unseen = {s for s in parents if s and s not in {t for t, _ in log["final"]}}
    out = {
        "result": "FAIL" if problems else "PASS", "problems": problems[:20],
        "validators": len(log["nodes"]), "genesis_hash": genesis_hash,
        "votes": {"replayed_by_the_proved_checker": len(votes), **{k: sum(e[0] == k for e in votes) for k in "nFsNS"}},
        "checker": {k: said[k] for k in ("verdict", "events", "votes", "under_20_percent_faulty", "one_chain", "two_final_in_a_slot") if k in said},
        "blocks": {"in_ledgers": len(known), "same_as_in_the_log": compared, "final_by_the_votes": len(said.get("final_fast", [])) + len(set(said.get("final_slow", [])) - set(said.get("final_fast", []))),
                   "final_in_the_log": len(log["final"]), "skipped_slots": top - len({s for s, _ in log["final"] if s}) - len(unseen), "slots_known_final_only_as_a_parent": sorted(unseen)},
        "certificates": {"verified": len(receipts), "fast": sum(r["path"] == "fast" for r in receipts), "slow": sum(r["path"] == "slow" for r in receipts),
                         "signers": sorted({len(c["signers"]) for r in receipts for c in r["certificates"]}), "signatures_also_in_the_log": signatures},
        "chain": {"from": checkpoint, "to": tip, "links": link["ancestry"]["blocks"]},
        "phases": phases(text), "changed_traces_refused": {n: r.get("why", r["verdict"]) for n, r in refused.items()},
        "public_network": False, "voting_authorized": False,
    }
    cuts = re.findall(r"CRUST power cut \d+: (?:the vote history is (\d+) ms older|there is no)", text)
    if log["forgets"] or cuts:
        twice = convert.double(log)
        must(f"double votes of another validator: {twice}", set(twice) <= set(log["forgets"]))
        strict = replay(args.votor, convert.trace(log, [])[0])
        must("the checker does not see the double votes", not twice or strict["verdict"] == "refused")
        where = re.search(r"crust_local_votor\] CRUST small side (.*)", text)
        out["stress"] = {
            "stake_percent": log["stakes"], "forgetful_validator": log["forgets"], "slots_with_contradicting_votes": {str(k): v for k, v in twice.items()},
            "if_it_had_to_keep_the_rules": {k: strict[k] for k in ("verdict", "line", "why") if k in strict},
            "killed_with_sigkill": len(re.findall(r"CRUST killed ", text)), "started_again": len(re.findall(r"CRUST restart ", text)),
            "votes_restored_from_disk_and_sent_again": len(re.findall(r"Initializing consensus pool with restored vote", text)),
            "final_slots_on_the_small_side_of_the_cut": where[1] if where else None}
        if cuts:
            out["stress"]["power_cuts"] = len(cuts)
            out["stress"]["vote_history_lost_ms"] = [int(ms) if ms else None for ms in cuts]
            if later := re.search(r"CRUST 20 s later (.*)", text):
                i = log["forgets"][0]
                name = next(k for k, v in log["nodes"].items() if v == i)
                missing = json.loads((folder / "nodes.json").read_text())[str(i)]["missing"]
                own = [int(s) for s in re.findall(rf"{name}: ProduceWindow LeaderWindowInfo {{ start_slot: (\d+)", text)]
                out["stress"]["whole_disk"] = {"after_20_s": later[1], "blocks_it_never_got_back": missing, "of_them_its_own": [s for s in missing if s // 4 * 4 in own]}
            out["stress"]["votes_repeated_word_for_word"] = len(votes) - len(set(votes))
    print(json.dumps(out, indent=1))
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
