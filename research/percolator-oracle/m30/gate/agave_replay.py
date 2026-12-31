"""Runs the same ELF in the bank of Agave 4.5.2, in one process and without a network, and compares it with LiteSVM's receipt.

    python agave_replay.py PATH/TO/crust-cv14-m4-agave receipt.json

The program is the one from ``research/cv14/m4/agave``, unchanged. Its genesis is at Unix time 0 and its clock moves by 0.3 seconds
a slot, so the times of each case are moved down together to fit. It does not report return data.
"""
import base64
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from solders.hash import Hash
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_replay import PROGRAM, instruction                                                     # noqa: E402
from sources_gate import compile_gate                                                      # noqa: E402
from sources_model import CHAINLINK_FIELDS, PYTH_FIELDS, cases, expected, layout, size           # noqa: E402

CLOCK, SYSTEM = "SysvarC1ock11111111111111111111111111111111", "11111111111111111111111111111111"
MOVED = 1_800_000_000 - 40                                # what was 1,800,000,000 becomes 40
FEE = 5000


def name(text):
    return Pubkey(hashlib.sha256(f"crust percolator m30 {text}".encode()).digest())


def b64(raw):
    return base64.b64encode(raw).decode()


def move(at):
    return at - MOVED if abs(at - 1_800_000_000) < 100 else at


def moved(call):
    """The same case with its times moved together."""
    def data(raw, fields, field, kind):
        at = layout(fields)[field][0]
        return raw if len(raw) != size(fields) else raw[:at] + struct.pack(kind, move(struct.unpack_from(kind, raw, at)[0])) + raw[at + struct.calcsize(kind):]
    return replace(call, pyth=data(call.pyth, PYTH_FIELDS, "publish_time", "<q"), chainlink=data(call.chainlink, CHAINLINK_FIELDS, "timestamp", "<I"),
                   now=move(call.now), last_pyth=move(call.last_pyth), last_chainlink=move(call.last_chainlink))


def slot(now):
    return max(1, -(-now * 10 // 3))


def ask(runner, elf, group):
    """All cases with the same two price accounts, each in the block with the time it needs."""
    blocks, accounts, listed, watched = slot(max(call.now for _, call in group)), {}, defaultdict(list), {}
    hashes = [Hash(hashlib.sha256(f"m30 block {n}".encode()).digest()) for n in range(blocks + 1)]
    for title, call in group:
        payer, record = name(f"payer {title}"), name(f"record {title}")
        accounts[str(payer)] = [10**9, "", SYSTEM, False]
        accounts[str(record)] = [10**9, b64(call.record_bytes()), str(PROGRAM if call.record_owned else name("another program")), False]
        for key, data, owner, executable in zip(call.keys, (call.pyth, call.chainlink), call.owners, call.executable):
            accounts[key] = [10**9, b64(data), owner, executable]
        tx = Transaction.new_unsigned(Message.new_with_blockhash([instruction(call, record)], payer, hashes[slot(call.now) - 1]))
        listed[slot(call.now)].append((title, call, bytes(tx)))
        watched[title] = str(payer), str(record), *call.keys
    request = {
        "accounts": accounts, "programs": {str(PROGRAM): b64(elf)}, "leader": str(name("leader")), "leader_lamports": 2 * 10**9, "vote": str(name("vote")),
        "stake": str(name("stake")), "mint": str(name("mint")), "lamports_per_signature": FEE, "blockhashes": [str(h) for h in hashes], "watch": [CLOCK],
        "blocks": [{"transactions": [b64(raw) for *_, raw in listed[n]], "touched": sorted({CLOCK}.union(*(watched[t] for t, *_ in listed[n])))} for n in range(1, blocks + 1)]}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "ledger.json"
        file.write_text(json.dumps(request), encoding="utf-8")
        out = subprocess.run([runner, str(file)], check=True, capture_output=True, text=True, cwd=tmp, timeout=300).stdout
    answers = {row["slot"]: row for row in map(json.loads, out.splitlines()) if "slot" in row}
    for n, block in sorted(listed.items()):
        held = answers[n]["accounts"]
        clock = struct.unpack("<QqQQq", base64.b64decode(held[CLOCK][1]))[4]
        for (title, call, _), (error, fee, units) in zip(block, answers[n]["results"], strict=True):
            assert clock == call.now, (title, clock, call.now)
            code = expected(call)[0]
            assert error == (f"InstructionError(0, Custom({code}))" if code else None) and fee == FEE, (title, error, fee, code)
            payer, *rest = watched[title]
            assert held[payer][0] == 10**9 - FEE and all(held[key] == accounts[key] for key in rest), title
            yield title, code, units


def main(runner, receipt):
    elf, before = compile_gate(), json.loads(Path(receipt).read_text())
    assert hashlib.sha256(elf).hexdigest() == before["elf_sha256"]
    groups, skipped = defaultdict(list), [title for title, call in cases() if call.now < 0]          # this bank's clock starts at 0
    for title, call in cases():
        if title not in skipped:
            call = moved(call)
            groups[call.keys, call.pyth, call.chainlink, call.owners, call.executable].append((title, call))
    runner = str(Path(runner).resolve(strict=True))
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        rows = [row for part in pool.map(lambda group: list(ask(runner, elf, group)), groups.values()) for row in part]
    units, codes = ({row["case"]: row.get(key) for row in before["cases"]} for key in ("compute_units", "code"))
    alone = [title for title, *_ in rows if codes[title] is None]         # LiteSVM could not hold this one
    other = [title for title, code, used in rows if title not in alone and (code, used) != (codes[title], units[title])]
    assert not other, other
    print(json.dumps({
        "schema": "crust/percolator-m30-agave-replay/v1", "reference": "Agave 4.5.2 bank, one process, no network",
        "reference_executable_sha256": hashlib.sha256(Path(runner).read_bytes()).hexdigest(), "elf_sha256": before["elf_sha256"],
        "transactions": len(rows), "accepted": sum(not code for _, code, _ in rows), "refused": sum(bool(code) for _, code, _ in rows),
        "same_error_and_units_as_litesvm": len(rows) - len(alone), "only_agave_could_run": alone, "not_run_here": skipped, "differences": 0,
        "price_and_record_accounts_unchanged": True, "return_data_compared": False, "signatures_checked": False, "consensus": False,
        "providers_authenticated": False, "market_integration": False}, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
