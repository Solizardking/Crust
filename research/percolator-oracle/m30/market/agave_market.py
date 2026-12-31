"""Runs one market from market_replay.py in the bank of Agave 4.5.2 and compares every account byte after every block.

    python agave_market.py PATH/TO/crust-cv14-m4-agave PATH/TO/percolator_prog.so > agave-receipt.json

The bank is the program in ``research/cv14/m4/agave``, unchanged: one process, no network, no signatures. Its clock moves by 0.3 seconds
a slot from 0, so the local market is opened at slot 40. Accounts cannot be written between blocks, so each report has an account of its own.
"""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

sys.path.insert(0, str(Path(__file__).resolve().parent))
from market_replay import CAP, FEED, Pair, m24, m27                                           # noqa: E402

FIRST, CLOCK, FEE = 40, "SysvarC1ock11111111111111111111111111111111", 5000
name = lambda text: Pubkey(hashlib.sha256(f"crust m30 market {text}".encode()).digest())
b64 = lambda raw: base64.b64encode(raw).decode()


def seconds(slot):
    return slot * 3 // 10


def local(elf, percent, cap):
    """The market in LiteSVM: its accounts when it has just been opened, then every call and the accounts after each slot."""
    pair = Pair(elf, 8, cap, FIRST, seconds)
    keys = pair.watched()
    start = {str(key): [pair.link.vm.get_account(key).lamports, b64(pair.link.data(key)), str(m24.WRAPPER), False] for key in keys}
    after = {}
    for slot in range(FIRST + 4, FIRST + 48, 4):                                                # one new report each time
        pair.at(slot, m27.PRICE * percent // 100)
        losing = 1 if percent > 100 else 0
        for side in (2, losing, losing, losing, 1 - losing):
            pair.crank(side)
        after[slot] = {str(key): hashlib.sha256(pair.link.data(key)).hexdigest() for key in keys}
    return pair, start, after


def run(runner, elf, percent, cap):
    pair, accounts, after = local(elf, percent, cap)
    payer, last = pair.link.payer.pubkey(), max(after)
    accounts[str(payer)] = [10**10, "", "11111111111111111111111111111111", False]
    hashes = [Hash(hashlib.sha256(f"block {n}".encode()).digest()) for n in range(last + 1)]
    sent, wanted = {}, {}
    for n, (slot, side, done, price, published, row) in enumerate(pair.calls):
        feed = name(f"report {published}")
        accounts[str(feed)] = [10**7, b64(m24.gate.encode(price=price, conf=0, publish_time=published)), str(m24.RECEIVER), False]
        ix = pair.desk.crank_instruction(feed, side)
        budget = [request_heap_frame(128 * 1024), set_compute_unit_limit(1_400_000 - n)]                # makes equal calls different transactions
        sent.setdefault(slot, []).append(b64(bytes(Transaction.new_unsigned(Message.new_with_blockhash([*budget, ix], payer, hashes[slot - 1])))))
        wanted.setdefault(slot, []).append((row["error"], row["units"]))
    watch = [key for key in after[last]]
    request = {
        "accounts": accounts, "programs": {str(m24.WRAPPER): b64(elf)}, "leader": str(name("leader")), "leader_lamports": 2 * 10**9, "vote": str(name("vote")),
        "stake": str(name("stake")), "mint": str(name("mint")), "lamports_per_signature": FEE, "blockhashes": [str(h) for h in hashes], "watch": [CLOCK],
        "blocks": [{"transactions": sent.get(n, []), "touched": [CLOCK, *watch] if n in sent else [CLOCK]} for n in range(1, last + 1)]}
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "ledger.json").write_text(json.dumps(request), encoding="utf-8")
        out = subprocess.run([runner, str(Path(tmp) / "ledger.json")], check=True, capture_output=True, text=True, cwd=tmp, timeout=100).stdout
    rows = {row["slot"]: row for row in map(json.loads, out.splitlines()) if "slot" in row}
    calls = 0
    for slot, answers in wanted.items():
        for (error, units), (got, fee, used) in zip(answers, rows[slot]["results"], strict=True):
            text = f"InstructionError(2, Custom({error}))" if error is not None else None
            assert (got, used, fee) == (text, units, FEE), (slot, got, used, error, units)
            calls += 1
        for key in watch:
            assert hashlib.sha256(base64.b64decode(rows[slot]["accounts"][key][1])).hexdigest() == after[slot][key], (slot, key)
    return {"price_moves_to_percent": percent, "funding_cap": cap, "calls": calls, "done": pair.counts, "blocks_compared": len(after), "accounts_compared_per_block": len(watch)}


def main(runner, program):
    elf, runner = m27.known(program, "v3"), str(Path(runner).resolve(strict=True))
    print(json.dumps({
        "schema": "crust/percolator-m30-market-agave/v1", "reference": "Agave 4.5.2 bank, one process, no network",
        "reference_executable_sha256": hashlib.sha256(Path(runner).read_bytes()).hexdigest(), "elf_sha256": hashlib.sha256(elf).hexdigest(),
        "markets": [run(runner, elf, percent, cap) for percent, cap in ((170, 0), (170, CAP), (40, CAP))], "differences": 0,
        "compared": ["error", "fee", "compute units", "every byte of the market and the three accounts"], "signatures_checked": False, "consensus": False}, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
