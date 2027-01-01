#!/usr/bin/env python3
"""Turns what a finished run left behind into evidence files. It reads the log and the stopped ledgers and no key.

    python3 collect.py RUN_FOLDER AGAVE_LEDGER_TOOL OUT_FOLDER

    log.txt.xz          the lines about blocks, votes, final blocks and phases, unchanged and in order
    blocks.jsonl        every block of every ledger once, its id made again from the raw shreds
    certificates.jsonl  the first finalization certificate found for each slot, in the form of ../afterglow/receipt.py
    more.jsonl          other certificates for those slots: leaders can gather different votes for one block
    genesis.bin.xz      the genesis file
    nodes.json          which ledger had which blocks
    run.json            time, memory and hashes of the run
"""
from __future__ import annotations

import json
import lzma
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "afterglow-v2"))
import capture  # noqa: E402

KEEP = re.compile(r"CRUST |event_handler\] \w+: (Block Block|Voting |Finalized Block|Initializing consensus pool|ProduceWindow)")


def dump(line: object) -> str:
    return json.dumps(line, sort_keys=True, separators=(",", ":")) + "\n"


def main() -> None:
    run, tool, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    log = (run / "log.txt").read_text()
    out.mkdir(parents=True)
    # Where the ledgers were on this machine says nothing, so that part goes.
    kept = "".join(re.sub(r" ledger /\S*", "", line) + "\n" for line in log.splitlines() if KEEP.search(line))
    (out / "log.txt.xz").write_bytes(lzma.compress(kept.encode()))
    (out / "run.json").write_bytes((run / "run.json").read_bytes())
    blocks, certificates, nodes, complete, genesis = {}, {}, {}, {}, set()
    for m in re.finditer(r"CRUST node (\d+)", log):
        ledger = run / f"ledger-{m[1]}"
        genesis.add((ledger / "genesis.bin").read_bytes())
        with subprocess.Popen([tool, "blockstore", "-l", str(ledger), "--ignore-ulimit-nofile-error", "shred-meta", "--starting-slot", "0"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as p:
            found: dict[int, dict] = {}
            for slot, index, fec, _, resigned, raw in capture.shreds(p.stdout):
                found.setdefault(slot, {})[index] = fec, raw[85] & 0xC0 == 0xC0, resigned, raw
        if p.returncode:
            raise SystemExit(f"agave-ledger-tool: {p.returncode}")
        have, left = [], []
        for slot in sorted(found):
            if (got := capture.block(slot, found[slot])) is None:
                left.append(slot)
                continue
            have.append(slot)
            if blocks.setdefault(slot, got[0]) != got[0]:
                raise SystemExit(f"slot {slot}: two ledgers hold different blocks")
            for c in got[1]:
                if c not in certificates.setdefault(c["slot"], []):
                    certificates[c["slot"]].append(c)
        nodes[m[1]] = {"blocks": len(have), "first": have[0], "last": have[-1], "incomplete": left}
        complete[m[1]] = set(have)
    for i, have in complete.items():         # blocks that every other validator has
        nodes[i]["missing"] = sorted(set.intersection(*(x for j, x in complete.items() if j != i)) - have)
    if len(genesis) != 1:
        raise SystemExit("the ledgers have different genesis files")
    (out / "blocks.jsonl").write_text("".join(dump(blocks[s]) for s in sorted(blocks)))
    (out / "certificates.jsonl").write_text("".join(dump(certificates[s][0]) for s in sorted(certificates)))
    (out / "more.jsonl").write_text("".join(dump(c) for s in sorted(certificates) for c in certificates[s][1:]))
    (out / "genesis.bin.xz").write_bytes(lzma.compress(genesis.pop()))
    (out / "nodes.json").write_text(json.dumps(nodes, indent=1) + "\n")
    print(f"{len(blocks)} blocks, {len(certificates)} slots with a certificate, {nodes}")


if __name__ == "__main__":
    main()
