"""Runs the compiled gate on LiteSVM and compares every answer with ``sources_model.expected``.

The test puts all accounts there, so this shows how the gate treats bytes and says nothing about who wrote them. The recorded
mainnet accounts are real bytes; the record of last times starts empty and follows each accepted answer.
"""
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import re
import struct
import sys

import solders
from solders.account import Account
from solders.instruction import AccountMeta, Instruction
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources_gate import compile_gate                                                      # noqa: E402
from sources_model import Call, cases, expected, random_calls                                 # noqa: E402

ROOT = Path(__file__).resolve().parent
PROGRAM, PAYER, RECORD = (Pubkey(bytes([n]) * 32) for n in (31, 33, 35))
RANDOM = 6000


def instruction(call, record=RECORD):
    parts = [AccountMeta(Pubkey.from_string(key), False, writable) for key, writable in zip(call.keys, call.writable)] + [AccountMeta(record, False, call.writable[2])]
    metas = dict(zip(("pyth", "chainlink", "record"), parts))
    return Instruction(PROGRAM, call.instruction, [metas[name] for name in call.accounts.split(", ") if name])


def held(call):
    """The three accounts of a call."""
    return [Account(10**9, data, Pubkey.from_string(owner), executable) for data, owner, executable in zip((call.pyth, call.chainlink), call.owners, call.executable)] + [
        Account(10**9, call.record_bytes(), PROGRAM if call.record_owned else PAYER)]


def run(vm, call):
    """((error code or 0, return data or None), compute units). Checks that no account changed."""
    clock = vm.get_clock()
    clock.unix_timestamp = call.now
    vm.set_clock(clock)
    keys = [*map(Pubkey.from_string, call.keys), RECORD]
    for key, account in zip(keys, held(call)):
        vm.set_account(key, account)
    before = [vm.get_account(key) for key in keys]
    result = vm.send_transaction(Transaction.new_unsigned(Message.new_with_blockhash([instruction(call)], PAYER, vm.latest_blockhash())))
    vm.expire_blockhash()
    assert [vm.get_account(key) for key in keys] == before, "an account changed"
    if isinstance(result, FailedTransactionMetadata):
        found = re.search(r"Custom\((\d+)\)", str(result.err()))
        assert found, str(result.err())
        return (int(found[1]), None), result.meta().compute_units_consumed()
    answer = result.return_data()
    assert answer.program_id == PROGRAM
    return (0, bytes(answer.data)), result.compute_units_consumed()


def machine(elf):
    vm = LiteSVM().with_sigverify(False)
    vm.add_program(PROGRAM, elf)
    vm.set_account(PAYER, Account(10**15, b"", Pubkey.default()))
    return vm


def recorded(vm, path):
    """The real accounts, read by read, with a record that follows what was accepted."""
    record, data, last = json.loads(path.read_text()), [None, None], (0, 0)
    answers, ages, both, apart = Counter(), ([], []), 0, []
    for _, now, *changed in record["rows"]:
        data = [bytes.fromhex(new) if new else old for new, old in zip(changed, data)]
        call = Call(*data, now, last_pyth=last[0], last_chainlink=last[1])
        want, (got, _) = expected(call), run(vm, call)
        assert got == want, (now, got, want)
        seen = struct.unpack_from("<q", data[0], 93)[0], struct.unpack_from("<I", data[1], 208)[0]
        prices = struct.unpack_from("<q", data[0], 73)[0], struct.unpack_from("<q", data[1], 216)[0]
        for kept, at in zip(ages, seen):
            kept.append(now - at)
        both += all(0 <= now - at <= 30 for at in seen)
        apart.append(10_000 * abs(prices[0] - prices[1]) / min(prices))
        answers[str(got[0])] += 1
        if not got[0]:
            last = struct.unpack("<QQ", got[1][8:24])
    summary = lambda kept: {"least": min(kept), "middle": sorted(kept)[len(kept) // 2], "most": max(kept), "reads_at_most_30": sum(0 <= age <= 30 for age in kept)}
    return {"record_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "network": record["network"], "servers": 1, "reads": len(record["rows"]), "missed_reads": record["missed_reads"],
            "seconds": record["rows"][-1][1] - record["rows"][0][1], "age_seconds": {"pyth": summary(ages[0]), "chainlink": summary(ages[1])}, "reads_with_both_at_most_30": both,
            "answers": dict(sorted(answers.items())), "prices_accepted": answers["0"], "most_apart_bps": round(max(apart), 2)}


def main():
    elf = compile_gate()
    assert elf == compile_gate()
    vm, rows, counts, units = machine(elf), [], Counter(), []
    for title, call in cases():
        if any(call.executable):                  # LiteSVM holds an executable account only if it is a program; prove.py covers the flag
            rows.append({"case": title, "code": None, "not_run": "LiteSVM refuses to hold such an account"})
            continue
        want, (got, used) = expected(call), run(vm, call)
        assert got == want, (title, got, want)
        rows.append({"case": title, "code": got[0], "return_data": got[1] and got[1].hex(), "compute_units": used})
    for call in random_calls(random.Random("crust percolator m30"), RANDOM):
        want, (got, used) = expected(call), run(vm, call)
        assert got == want, (call, got, want)
        counts[str(got[0])] += 1
        units.append(used)
    print(json.dumps({
        "schema": "crust/percolator-m30-replay/v1", "elf_bytes": len(elf), "elf_sha256": hashlib.sha256(elf).hexdigest(),
        "source_sha256": hashlib.sha256((ROOT / "two_sources.crust").read_bytes()).hexdigest(), "runtime": "solders " + solders.__version__,
        "cases": rows, "random_calls": RANDOM, "random_answers": dict(sorted(counts.items())), "random_most_compute_units": max(units), "differences": 0,
        "recorded_mainnet": recorded(vm, ROOT / "mainnet.json"),
        "accounts_changed": 0, "accounts_seeded_by_the_test": True, "clock_failure_reached": False, "signatures_checked": False,
        "chainlink_states_a_confidence": False, "market_integration": False, "settlement_eligible": False}, indent=2))


if __name__ == "__main__":
    main()
