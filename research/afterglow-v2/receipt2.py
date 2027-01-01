#!/usr/bin/env python3
"""A finality receipt that also shows the blocks between a checkpoint and the final block.

    python3 receipt2.py make TIP CHECKPOINT --evidence DIR --genesis-hash HASH --agave BIN --lean BIN --agave-tree BIN --lean-chain BIN
    python3 receipt2.py verify FILE         --evidence DIR --genesis-hash HASH --agave BIN --lean BIN --agave-tree BIN --lean-chain BIN

You have to trust one thing, the genesis hash, and it never comes from the receipt. Both the checkpoint and the
final block need a finalization certificate that passes every check of `../afterglow/receipt.py`. The links between
them are checked twice: by the program that was proved in Lean, and by Agave's own `merkle_tree.rs`.

A verdict is `verified`, `refused` (something is wrong) or `unavailable` (evidence is missing, and the reason is
given). The exit codes are 0, 1 and 3. Nothing is sent, no key is read, and no vote is made.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "afterglow"))
import receipt as v1  # noqa: E402
from receipt import Refusal, need  # noqa: E402

SCHEMA = "crust/afterglow/finality/v2"
NODE = b"\1SOLANA_MERKLE_SHREDS_NODE"
TREE_FILE = "596e3c3eb24631ca937081d4a471e3f1fd9d0f3c522e78e533ff857b29125d53"
MAX_LINKS = 4096
# Refusals that say that evidence is missing, not that it is wrong.
MISSING = {"no certificate for this slot": "no-certificate", "genesis does not fix the stake of this epoch": "no-epoch-stake"}
NOT_SHOWN = [text for text in v1.NOT_SHOWN if "ancestors" not in text] + [
    "that block 0 follows from the genesis file: its id is only what block 1 says",
    "that SHA-256 cut to 20 bytes has no collision: the proof says what follows if there is none in these blocks",
]


class Unavailable(Refusal):
    """Evidence is missing. `code` is the reason."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code


def sha(*parts: bytes) -> bytes:
    return hashlib.sha256(b"".join(parts)).digest()


def block_tree(block: dict[str, Any]) -> tuple[str, str]:
    """The id of a block, and the path of its parent leaf."""
    n = len(block["pieces"])
    row = [bytes.fromhex(p) for p in block["pieces"]]
    row.append(sha(block["parent_slot"].to_bytes(8, "little"), bytes.fromhex(block["parent_block_id"]), n.to_bytes(4, "little")))
    at, path = n, b""
    while len(row) > 1:
        path += row[min(at ^ 1, len(row) - 1)][:20]
        row = [sha(NODE, row[i][:20], row[min(i + 1, len(row) - 1)][:20]) for i in range(0, len(row), 2)]
        at //= 2
    return row[0].hex(), path.hex()


def number(value: Any, bits: int) -> bool:
    return type(value) is int and 0 <= value < 2**bits


def read_block(line: bytes) -> dict[str, Any]:
    b = v1.strict_json(line)
    need("a block of another form", type(b) is dict and set(b) == {"slot", "parent_slot", "parent_block_id", "pieces"}
         and number(b["slot"], 64) and number(b["parent_slot"], 64) and v1.hexed(b["parent_block_id"], 32)
         and type(b["pieces"]) is list and 0 < len(b["pieces"]) <= 32768 and all(v1.hexed(p, 32) for p in b["pieces"]))
    return b


def read_link(link: Any) -> dict[str, Any]:
    need("a link of another form", type(link) is dict and set(link) == {"parent_slot", "parent_block_id", "pieces", "path"}
         and number(link["parent_slot"], 64) and v1.hexed(link["parent_block_id"], 32) and number(link["pieces"], 32)
         and v1.hexed(link["path"]) and len(link["path"]) % 40 == 0)
    return link


class Chain:
    """The evidence folder, and the four programs that check it."""

    def __init__(self, folder: Path, genesis_hash: str, agave: Path, lean: Path, agave_tree: Path, lean_chain: Path) -> None:
        self.finality = v1.Evidence(folder, genesis_hash, agave, lean)
        self.tree, self.chain = agave_tree, lean_chain
        file = folder / "blocks.jsonl"
        self.blocks: dict[int, dict[str, Any]] | None = None
        if file.exists():
            self.blocks = {}
            for line in file.read_bytes().splitlines():
                b = read_block(line)
                need("two blocks for a slot", b["slot"] not in self.blocks)
                self.blocks[b["slot"]] = b
        self.done: dict[int, dict[str, Any]] = {}

    def final(self, slot: int) -> dict[str, Any]:
        """The v1 receipt of one block: its certificate passed every check there."""
        if slot not in self.done:
            try:
                self.done[slot] = self.finality.receipt(slot)
            except Unavailable:
                raise
            except Refusal as why:
                if str(why) in MISSING:
                    raise Unavailable(MISSING[str(why)], f"slot {slot}: {why}") from why
                raise
        return self.done[slot]

    def links(self, tip: dict[str, Any], checkpoint: dict[str, Any]) -> list[dict[str, Any]]:
        """From the captured blocks. What is made here is not believed: `check` comes after it."""
        if self.blocks is None:
            raise Unavailable("no-blocks", "the capture kept no blocks, so nothing shows the parents")
        slot, found = tip["slot"], []
        while slot > checkpoint["slot"]:
            if slot not in self.blocks:
                raise Unavailable("no-block", f"the capture has no block {slot}")
            b = self.blocks[slot]
            found.append({"parent_slot": b["parent_slot"], "parent_block_id": b["parent_block_id"], "pieces": len(b["pieces"]), "path": block_tree(b)[1]})
            need("slots that do not go down", b["parent_slot"] < slot)
            slot = b["parent_slot"]
        return found

    def check(self, tip: dict[str, Any], checkpoint: dict[str, Any], links: Any) -> None:
        need("the list of links", type(links) is list and len(links) <= MAX_LINKS)
        for link in links:
            read_link(link)
        said = v1.run(self.chain, ["advance"], "|".join([str(checkpoint["slot"]), checkpoint["block_id"], str(tip["slot"]), tip["block_id"], ";".join(
            f"{x['parent_slot']},{x['parent_block_id']},{x['pieces']},{x['path']}" for x in links)]) + "\n")
        need("the proved Lean program refuses the links", said == ["ok"])
        ids = [tip["block_id"]] + [x["parent_block_id"] for x in links]
        said = v1.run(self.tree, ["verify"], "".join(f"{i}|{x['parent_slot']}|{x['parent_block_id']}|{x['pieces']}|{x['path']}\n" for i, x in zip(ids, links)))
        need("Agave's tree code refuses a link", said == ["ok"] * len(links))

    def receipt(self, tip: int, checkpoint: int, links: Any = None) -> dict[str, Any]:
        need("the checkpoint is after the block", checkpoint <= tip)
        last, first = self.final(tip), self.final(checkpoint)
        if links is None:
            links = self.links(last["block"], first["block"])
        self.check(last["block"], first["block"], links)
        need("Agave's tree code is another file", v1.run(self.tree, ["source"], "") == [TREE_FILE])
        return {
            "schema": SCHEMA,
            "network": {"genesis_hash": self.finality.hash, "shred_version": last["cluster"]["shred_version"]},
            "protocol": {"name": "alpenglow-votor", "certificate_form": "agave-4.5.2-footer", "agave_commit": v1.AGAVE, "tree_file_sha256": TREE_FILE},
            "verifier": {"version": "2.0.0", "theorem": "CrustAncestry.checker_sound", "lean_toolchain": "leanprover/lean4:v4.36.0"},
            "stake": {"source": "the genesis file", "epochs": sorted({first["epoch"]["epoch"], last["epoch"]["epoch"]}), "total": last["epoch"]["total_stake"],
                      "validators": last["epoch"]["validators"], "table_sha256": last["epoch"]["table_sha256"]},
            "checkpoint": {**first["block"], "finality_receipt_sha256": v1.sha(v1.canonical(first))},
            "final": {**last["block"], "finality_receipt_sha256": v1.sha(v1.canonical(last))},
            "ancestry": {"blocks": len(links), "links": links},
            "not_shown": NOT_SHOWN,
        }

    def verify(self, raw: bytes) -> dict[str, Any]:
        """Both certificates are checked again from the evidence, and the links that the receipt carries from the receipt."""
        need("the receipt is too large", len(raw) <= v1.MAX_RECEIPT)
        said = v1.strict_json(raw)
        need("unknown schema", type(said) is dict and said.get("schema") == SCHEMA)
        at = [said[k].get("slot") if type(said.get(k)) is dict else None for k in ("final", "checkpoint")]
        need("no slots", all(number(s, 64) for s in at))
        need("no ancestry", type(said.get("ancestry")) is dict and "links" in said["ancestry"])
        own = self.receipt(at[0], at[1], said["ancestry"]["links"])
        if where := v1.first_difference(own, said):
            raise Refusal(f"not what the evidence says: {where}")
        return {"status": "verified", "receipt_sha256": v1.sha(v1.canonical(said)), "checkpoint": own["checkpoint"]["slot"], "final": own["final"]["slot"],
                "block_id": own["final"]["block_id"], "blocks_between_checked": own["ancestry"]["blocks"],
                "account_state_verified": False, "public_network": False, "voting_authorized": False}


def verdict(why: Refusal) -> dict[str, Any]:
    if isinstance(why, Unavailable):
        return {"status": "unavailable", "code": why.code, "reason": str(why)}
    return {"status": "refused", "reason": str(why)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("verb", choices=("verify", "make"))
    parser.add_argument("what", nargs="+", help="a receipt, or the slots of the final block and of the checkpoint")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--genesis-hash", required=True)
    for name in ("agave", "lean", "agave-tree", "lean-chain"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if len(args.what) != (1 if args.verb == "verify" else 2):
        parser.error("verify takes one file, make takes two slots")
    try:
        chain = Chain(args.evidence, args.genesis_hash, *(p.resolve() for p in (args.agave, args.lean, args.agave_tree, args.lean_chain)))
        found = chain.verify(Path(args.what[0]).read_bytes()) if args.verb == "verify" else chain.receipt(*map(int, args.what))
    except Refusal as why:
        found = verdict(why)
    print(json.dumps(found, indent=1))
    return {"refused": 1, "unavailable": 3}.get(found.get("status", ""), 0)


if __name__ == "__main__":
    raise SystemExit(main())
