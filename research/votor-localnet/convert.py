#!/usr/bin/env python3
"""Turns the log of the four validators into a trace for the proved checker of ../votor-lab.

    python3 convert.py LOG TRACE

Every vote line, block line and restart comes from Agave's own log, in its order. One process wrote it, and each
validator writes the line before it sends the vote, so a vote is always logged before anyone can use it.

Agave does not log who received which vote. The trace therefore gives every node each vote as soon as it is logged.
That is more than a node really had, so `accepted` says: each vote has a justification among the votes really cast
before it. That is all that the safety theorem asks. It does not say that the node had seen them.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys
from typing import Any

BLOCK = r"Block \{ slot: (\d+), block_id: BlockId\((\w+)\) \}"
VOTES = {"n": r"Voting notarize for (\d+) (\w+)$", "F": r"Voting finalize for (\d+)$", "s": r"Voting skip for (\d+)$",
         "N": rf"Voting notarize-fallback for {BLOCK}$", "S": r"Voting skip-fallback for (\d+)$"}


def b58(text: str) -> str:
    """Agave prints block ids in base 58."""
    raw, out = bytes.fromhex(text), ""
    n = int.from_bytes(raw, "big")
    while n:
        n, r = divmod(n, 58)
        out = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def double(log: dict[str, Any]) -> dict[int, list[int]]:
    """Per validator the slots where its votes contradict each other: two blocks, a block and a skip, or a finalize
    vote together with a skip or a fallback vote. A vote repeated word for word is no contradiction."""
    cast: dict[tuple[int, int], set[tuple[str, Any]]] = {}
    for kind, node, *rest in log["events"]:
        if kind != "x":
            cast.setdefault((node, rest[0]), set()).add((kind, rest[1]))
    out: dict[int, list[int]] = {}
    for (node, slot), votes in sorted(cast.items()):
        kinds = {k for k, _ in votes}
        if sum(k in "ns" for k, _ in votes) > 1 or ("F" in kinds and kinds & set("sNS")):
            out.setdefault(node, []).append(slot)
    return out


def read(text: str) -> dict[str, Any]:
    """Nodes, blocks, votes, final blocks and phases of a log."""
    found = list(re.finditer(r"CRUST node (\d+) (\w+)(?: stake (\d+))?( forgets)?", text))
    nodes = {m[2]: int(m[1]) for m in found}
    blocks: dict[tuple[int, str], tuple[int, str]] = {}
    events: list[tuple[Any, ...]] = []
    final: dict[tuple[int, str], set[tuple[int, bool]]] = {}
    for line in text.splitlines():
        if (m := re.search(r"crust_local_votor\] CRUST (.*)", line)):
            if m[1].startswith("restart "):
                events.append(("x", int(m[1].split()[1])))
            continue
        if not (m := re.search(r"agave_votor::event_handler\] (\w+): (.*)", line)) or m[1] not in nodes:
            continue
        node, said = nodes[m[1]], m[2]
        if (b := re.match(rf"Block {BLOCK} parent {BLOCK}$", said)):
            key, parent = (int(b[1]), b[2]), (int(b[3]), b[4])
            if blocks.setdefault(key, parent) != parent:
                raise SystemExit(f"two parents for {key}")
        elif (b := re.match(rf"Finalized {BLOCK} fast: (true|false)$", said)):
            final.setdefault((int(b[1]), b[2]), set()).add((node, b[3] == "true"))
        elif said.startswith("Voting "):
            for kind, form in VOTES.items():
                if (v := re.match(form, said)):
                    events.append((kind, node, int(v[1]), v[2] if kind in "nN" else None))
                    break
            else:
                raise SystemExit(f"a vote of another form: {said}")
    return {"nodes": nodes, "stakes": [int(m[3] or 1) for m in found], "forgets": [int(m[1]) for m in found if m[4]], "blocks": blocks, "events": events, "final": final}


def trace(log: dict[str, Any], faulty: list[int]) -> tuple[str, list[tuple[int, str]]]:
    """The trace, and the block that each number in it stands for. `faulty` validators may do anything."""
    order: list[tuple[int, str]] = [(0, "genesis"), *sorted(k for k in log["blocks"] if k[0] > 0)]
    at = {key: i for i, key in enumerate(order)}
    n = len(log["nodes"])
    lines = ["crust/votor-trace/v1", f"voters {n}", " ".join(["faulty", *map(str, faulty)]), "table " + " ".join(map(str, log["stakes"])), "block 0 0"]
    for key in order[1:]:
        parent = log["blocks"][key]
        lines.append(f"block {key[0]} {0 if parent[0] == 0 else at[parent]}")
    lines.append("events")
    votes = 0
    for kind, node, *rest in log["events"]:
        if kind == "x":
            # What it had received counts for certificates from now on. The votes still in the other pools reach it again.
            lines.append(f"x {node}")
            lines += [f"r {node} {i}" for i in range(votes)]
            continue
        slot, block = rest
        lines.append(f"{kind} {node} {at[slot, block] if block else slot}")
        lines += [f"r {other} {votes}" for other in range(n)]
        votes += 1
    return "\n".join(lines) + "\n", order


def main() -> None:
    log = read(Path(sys.argv[1]).read_text())
    text, _ = trace(log, log["forgets"])
    Path(sys.argv[2]).write_text(text)


if __name__ == "__main__":
    main()
