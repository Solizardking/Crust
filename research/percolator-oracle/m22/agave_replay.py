"""Runs the same ELF in the bank of Agave 4.5.2, in one process and without a network, and compares it with LiteSVM's receipt.

    python agave_replay.py PATH/TO/crust-m4-agave receipt.json

The program is the one from ``research/cv14/m4/agave`` (pull request 1079), unchanged. Its genesis is at Unix time 0 and
its clock moves by 0.3 seconds a slot, so the times of each case are moved down together to fit. It does not report return data.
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
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_gate import compile_gate                                                       # noqa: E402
from reference import cases, expected                                                        # noqa: E402
from replay import PROGRAM                                                                # noqa: E402

CLOCK = "SysvarC1ock11111111111111111111111111111111"
SYSTEM = "11111111111111111111111111111111"
MOVED = 1_800_000_000 - 40                                # what was 1,800,000,000 becomes 40
FEE = 5000


def name(text):
    return Pubkey(hashlib.sha256(f"crust percolator m22 {text}".encode()).digest())


def b64(raw):
    return base64.b64encode(raw).decode()


def move(at):
    return at - MOVED if abs(at - 1_800_000_000) < 100 else at


def moved(call):
    """The same case with its times moved together."""
    at, held = 93, call.data
    if len(held) >= 101 and held[40] == 1:
        held = held[:at] + struct.pack("<q", move(struct.unpack_from("<q", held, at)[0])) + held[at + 8:]
    return replace(call, data=held, now=move(call.now), last=move(call.last))


def slot(now):
    return max(1, -(-now * 10 // 3))


def ask(runner, elf, group):
    """All cases with one price account, each in the block with the time it needs."""
    blocks, hashes = slot(max(call.now for _, call in group)), []
    accounts, listed, watched = {}, defaultdict(list), {}
    for n in range(blocks + 1):
        hashes.append(Hash(hashlib.sha256(f"m22 block {n}".encode()).digest()))
    for title, call in group:
        payer, record, source = name(f"payer {title}"), name(f"record {title}"), Pubkey.from_string(call.key)
        accounts[str(payer)] = [10**9, "", SYSTEM, False]
        accounts[str(record)] = [10**9, b64(call.record_bytes()), str(PROGRAM if call.record_owned else name("another program")), False]
        accounts[str(source)] = [10**9, b64(call.data), call.owner, call.executable]
        metas = {"source": AccountMeta(source, False, call.writable), "record": AccountMeta(record, False, call.record_writable)}
        ix = Instruction(PROGRAM, call.instruction, [metas[part] for part in call.accounts.split(", ") if part])
        tx = Transaction.new_unsigned(Message.new_with_blockhash([ix], payer, hashes[slot(call.now) - 1]))
        listed[slot(call.now)].append((title, call, bytes(tx)))
        watched[title] = str(payer), str(record), str(source)
    request = {
        "accounts": accounts, "programs": {str(PROGRAM): b64(elf)}, "leader": str(name("leader")), "leader_lamports": 2 * 10**9, "vote": str(name("vote")),
        "stake": str(name("stake")), "mint": str(name("mint")), "lamports_per_signature": FEE, "blockhashes": [str(h) for h in hashes], "watch": [CLOCK],
        "blocks": [{"transactions": [b64(raw) for *_, raw in listed[n]], "touched": sorted({CLOCK}.union(*(watched[t] for t, *_ in listed[n])))}
                   for n in range(1, blocks + 1)]}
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
            payer, record, source = watched[title]
            assert held[payer][0] == 10**9 - FEE and held[record] == accounts[record] and held[source] == accounts[source], title
            yield title, code, units


def main(runner, receipt):
    elf, before = compile_gate(), json.loads(Path(receipt).read_text())
    assert hashlib.sha256(elf).hexdigest() == before["elf_sha256"]
    groups = defaultdict(list)
    skipped = [title for title, call in cases() if call.now < 0]          # this bank's clock starts at 0
    for title, call in cases():
        if title not in skipped:
            call = moved(call)
            groups[call.key, call.data, call.owner, call.executable].append((title, call))
    runner = str(Path(runner).resolve(strict=True))
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        rows = [row for part in pool.map(lambda group: list(ask(runner, elf, group)), groups.values()) for row in part]
    units = {row["case"]: row.get("compute_units") for row in before["cases"]}
    codes = {row["case"]: row["code"] for row in before["cases"]}
    alone = [title for title, *_ in rows if codes[title] is None]         # LiteSVM could not hold this one
    other = [title for title, code, used in rows if title not in alone and (code, used) != (codes[title], units[title])]
    assert not other, other
    print(json.dumps({
        "schema": "crust/percolator-m22-agave-replay/v1", "reference": "Agave 4.5.2 bank, one process, no network",
        "reference_executable_sha256": hashlib.sha256(Path(runner).read_bytes()).hexdigest(), "elf_sha256": before["elf_sha256"],
        "transactions": len(rows), "accepted": sum(not code for _, code, _ in rows), "refused": sum(bool(code) for _, code, _ in rows),
        "same_error_and_units_as_litesvm": len(rows) - len(alone), "only_agave_could_run": alone, "not_run_here": skipped, "differences": 0,
        "price_and_record_accounts_unchanged": True, "return_data_compared": False, "signatures_checked": False, "consensus": False,
        "provider_authenticated": False, "market_integration": False}, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
