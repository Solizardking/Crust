"""Programs that read the clock, in blocks that cross epochs and leave slots out, run by Crust and by Agave 4.5.2's bank with Alpenglow on.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.clock_epochs --agave PATH > NEW.json       # PATH: clock_epochs, built from the folder agave

In ``clock_reference`` each block is given a made-up clock. Here nobody gives one. Crust works out every clock from the last one with
``epoch_clock``, and Agave does the same by itself. Programs read it in the three ways there are: two system calls and the account. Two more
programs are locks, one until a time and one until an epoch, so a wrong clock gives another result and not only another number.

Both must agree on the clock while each block runs and after it, on every error, fee and number of units, and on every named account.
All accounts are made up. Nothing is signed, and nothing uses a network.
"""
import argparse
from base64 import b64decode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import struct

from crust_sdk.app import AccountMeta, Instruction, address_bytes
from research.cv14.m1.bank import Account, Transaction, describe
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import ledger, replay as m4
from research.cv14.m4.bank import Chain
from research.cv16 import instructions as isa, sbpf, sysvars
from research.cv16.syscalls_reference import DATA, FINISH, LOAD, MOVE, STACK, START, STORE, call, file, keep
from research.cv17.block_replay import FullReplayBank
from research.cv17.epoch_clock import CLOCK, SECOND, Schedule, closed, opened

SCHEMA = "crust/cv17-clock-epochs/receipt/v1"
SCHEDULE, NANOSECONDS = "SysvarEpochSchedu1e111111111111111111111111", "GaGQ2vyb3xuUwjKiq9tQQWoqhzWYh7LbiLXvqG2sUzzG"
BORN, BLOCKS, SIZE = 1_800_000_000, 240, 64              # the time of the first block, blocks for each chain, bytes of an account
#: The chains: epochs of one length, a length that is not a power of two, and epochs that grow. Leaders are chosen one epoch ahead, as on
#: every public network. Agave's bank does not go on if they are chosen later, or if a whole epoch has no block, so neither is here.
CHAINS = {"epochs of 32": Schedule(32, 32), "epochs of 45": Schedule(45, 45), "epochs that grow": Schedule(256, 256, True), "epochs that grow to 100": Schedule(100, 100, True)}
EPOCH, TIME = 16, 32                                     # where they are in the clock
SECOND_DATA = sbpf.INPUT + 96 + 40 + 10240 + 8 + 88      # the data of the second account, when the first one is the clock
LESS, LESS_SIGNED = 0xAD, 0xCD


def lock(at, less):
    """Writes the clock down if the number in the account is reached, or gives up with Custom(7)."""
    parts = [*START, *call("sol_get_clock_sysvar", STACK), (isa.CONSTANT, 6, 0, 0, STACK), (LOAD, 2, 6, at, 0), (LOAD, 3, 9, 0, 0)]
    return [*parts, (less, 2, 3, len(parts) + 4, 0), (STORE, 9, 2, 8, 0), *FINISH, (MOVE, 0, 0, 0, 7), (isa.EXIT, 0, 0, 0, 0)]


def programs():
    """Each keeps what it saw in its account."""
    key = address_bytes(sysvars.CLOCK)
    yield "system call", [*START, *call("sol_get_clock_sysvar", STACK), *keep(0, 7), *call("sol_memcpy_", DATA, STACK, 40)], b""
    yield "system call by name", [*START, *call("sol_get_sysvar", 0, STACK, 0, 40), *keep(0, 7), *call("sol_memcpy_", DATA, STACK, 40)], key
    yield "part of it by name", [*START, *call("sol_get_sysvar", 0, STACK, EPOCH, 24), *keep(0, 7), *call("sol_memcpy_", DATA, STACK, 24)], key
    yield "more than there is by name", [*START, *call("sol_get_sysvar", 0, STACK, EPOCH, 25), *keep(0, 7)], key
    yield "nothing by name", [*START, *call("sol_get_sysvar", 0, STACK, 40, 0), *keep(0, 7)], key
    yield "a name that nobody has", [*START, *call("sol_get_sysvar", 0, STACK, 0, 40), *keep(0, 7)], bytes(32)
    yield "into the account by name", [*START, *call("sol_get_sysvar", 0, DATA, 0, 40), *keep(0, 7)], key
    yield "past all numbers by name", [*START, *call("sol_get_sysvar", 0, STACK, (1 << 64) - 8, 8), *keep(0, 7)], key
    yield "account", [(isa.CONSTANT, 9, 0, 0, SECOND_DATA), *call("sol_memcpy_", SECOND_DATA, sbpf.INPUT + 96, 40)], b""
    yield "until a time", lock(TIME, LESS_SIGNED), b""
    yield "until an epoch", lock(EPOCH, LESS), b""


PROGRAMS = {title: (name(f"cv17 epochs {title}"), file([[*code, *FINISH]], constants or bytes(8))) for title, code, constants in programs()}


def slots(title, schedule):
    """The slots of a chain: now and then some are left out, and by name the first and the last one of an epoch, and eight around an end."""
    rng, slot, out = random.Random(f"crust cv17 slots {title}"), 0, []
    first = [s for s in range(1, 5000) if schedule.epoch(s) != schedule.epoch(s - 1)]
    gone = {first[1], first[2] - 1, *range(first[3] - 4, first[3] + 4)}
    while len(out) < BLOCKS:
        slot += 1 if rng.random() < .9 else rng.randrange(2, 9)
        if slot not in gone:
            out.append(slot)
    return out


def chain(title, schedule):
    """Accounts, and for each block its slot, its time and its transactions."""
    rng, payer, time = random.Random(f"crust cv17 epochs {title}"), name("cv17 epochs payer"), BORN * SECOND
    genesis, blocks, last = {ledger.LEADER: Account(ledger.LEADER_LAMPORTS), payer: Account(100 * SOL)}, [], 0
    all_slots = slots(title, schedule)
    for n, slot in enumerate(all_slots, 1):
        time += (slot - last) * rng.randrange(150, 900) * 1_000_000 + rng.randrange(1_000_000)
        last, rows = slot, []
        # Every program runs in the first two blocks of an epoch and the last one, and two of them in every other block.
        near = {schedule.epoch(s) for s in all_slots[max(0, n - 3):n + 1]}
        for what in list(PROGRAMS) if len(near) > 1 else rng.sample(list(PROGRAMS), 2):
            key, pid = name(f"cv17 epochs {title} {n} {what}"), PROGRAMS[what][0]
            data = bytes(SIZE)
            if what == "until a time":                   # around the time that is right, so that the parent's and the block's own time differ
                data = struct.pack("<q", time // SECOND + rng.randrange(-2, 2)).ljust(SIZE, b"\0")
            elif what == "until an epoch":
                data = struct.pack("<Q", max(0, schedule.epoch(slot) + rng.randrange(-1, 2))).ljust(SIZE, b"\0")
            genesis[key] = Account(SOL, data, pid)
            metas = (AccountMeta(key, False, True),)
            if what == "account":
                metas = (AccountMeta(sysvars.CLOCK, False, False), *metas)
            rows.append((f"{what}/{n}", Transaction(payer, (Instruction(pid, metas, b""),)), ledger.blockhash(n - 1)))
        blocks.append((slot, time, rows))
    return genesis, blocks


def start(genesis, schedule):
    """Crust's chain and its clock, before the first block."""
    bank, clock = Chain(genesis, m4.CONFIG, {}, ledger.LEADER, ledger.blockhash(0)), CLOCK.pack(0, BORN, 0, schedule.leaders(0), BORN)
    bank.bank = FullReplayBank(genesis, m4.CONFIG, dict(PROGRAMS.values()), {sysvars.CLOCK: clock, sysvars.RENT: sysvars.rent(m4.CONFIG.rent_per_byte)})
    return bank, clock


def run(genesis, blocks, schedule, see=opened):
    """Crust's side. ``see`` is the rule for the clock that programs see."""
    bank, clock = start(genesis, schedule)
    for n, (slot, time, rows) in enumerate(blocks, 1):
        seen, clock = see(clock, slot, schedule), closed(clock, slot, time, schedule)
        bank.bank.sysvars = {**bank.bank.sysvars, sysvars.CLOCK: seen}
        results = [describe(bank.execute(tx, blockhash)) for _, tx, blockhash in rows]
        bank.end_block(ledger.blockhash(n))
        yield seen, clock, results, {k: bank.bank.get(k) for k in touched(rows)}


def touched(rows):
    return sorted({ledger.LEADER}.union(*({tx.payer, *(a.address for i in tx.instructions for a in i.accounts)} for _, tx, _ in rows)) - {sysvars.CLOCK})


def request(genesis, blocks, schedule):
    asked = m4.request(genesis, dict(PROGRAMS.values()), [[], *(rows for _, _, rows in blocks)], start(genesis, schedule)[0])
    asked |= {"schedule": [schedule.slots, schedule.offset, schedule.warmup], "creation_time": BORN, "sysvars": [sysvars.CLOCK, SCHEDULE, NANOSECONDS], "watch": sorted(genesis)}
    for block, (slot, time, rows) in zip(asked["blocks"], blocks, strict=True):
        block |= {"slot": slot, "time": time, "touched": touched(rows)}
    return asked


def summary(schedule, blocks, results):
    """What Crust found in one chain, as it stands in the receipt."""
    count, errors, facts = Counter(), Counter(), sha256()
    for (slot, _, rows), (seen, left, said, accounts) in zip(blocks, results, strict=True):
        count += {"blocks": 1, "transactions": len(rows), "clocks": 2, "accounts": len(accounts)}
        errors.update(mine["error"] or "none" for mine in said)
        facts.update(json.dumps([slot, seen.hex(), left.hex(), said, {k: [a.lamports, a.data.hex(), a.owner] for k, a in accounts.items()}], sort_keys=True).encode())
    return {"slots_in_an_epoch": schedule.slots, "epochs_that_grow": schedule.warmup, "last_slot": slot, "slots_left_out": slot - len(blocks),
            "epochs": len({schedule.epoch(slot) for slot, _, _ in blocks}), **count, "errors": dict(sorted(errors.items())), "facts_sha256": facts.hexdigest()}


def compare(title, schedule, runner):
    """Runs one chain in both banks and stops at the first difference."""
    genesis, blocks = chain(title, schedule)
    first, *theirs, _ = m4.agave(runner, request(genesis, blocks, schedule))
    held = lambda row, what, key: b64decode(row[what][key][1])
    if held(first, "sysvars", SCHEDULE) != schedule.data or Schedule.read(held(first, "sysvars", SCHEDULE)) != schedule:
        raise AssertionError(f"{title}: another schedule")
    if held(first, "sysvars", sysvars.CLOCK) != start(genesis, schedule)[1]:
        raise AssertionError(f"{title}: another first clock")
    ours = list(run(genesis, blocks, schedule))
    for (slot, time, rows), (seen, left, results, accounts), got in zip(blocks, ours, theirs, strict=True):
        for what, mine in (("opened", seen), ("closed", left)):
            if held(got, what, sysvars.CLOCK) != mine:
                raise AssertionError(f"{title}, slot {slot}: {what}: Crust {CLOCK.unpack(mine)}, Agave {CLOCK.unpack(held(got, what, sysvars.CLOCK))}")
        if held(got, "closed", NANOSECONDS) != struct.pack("<q", time) or got["epoch"] != schedule.epoch(slot):
            raise AssertionError(f"{title}, slot {slot}: another time or epoch")
        for (what, _, _), mine, raw in zip(rows, results, got["results"], strict=True):
            if mine != m4.outcome(raw):
                raise AssertionError(f"{title}, slot {slot}, {what}: Crust {mine}, Agave {raw}")
        for key, mine in accounts.items():
            if m4.account(got["accounts"][key]) != mine:
                raise AssertionError(f"{title}, slot {slot}, {key}: Crust {mine}, Agave {got['accounts'][key]}")
    return summary(schedule, blocks, ours)


def receipt(runner):
    chains = {title: compare(title, schedule, runner) for title, schedule in CHAINS.items()}
    return {"schema": SCHEMA, "reference": "Agave 4.5.2, its bank in memory with every feature on, Alpenglow too",
            "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(), "programs": list(PROGRAMS), "chains": chains,
            "together": {k: sum(c[k] for c in chains.values()) for k in ("blocks", "epochs", "transactions", "clocks", "accounts")}, "different": 0,
            "claims": {"clock_over_epochs": True, "slots_left_out": True, "whole_bank_hash_over_an_epoch": False, "stake_and_rewards": False, "block_time_checked_against_limits": False,
                       "tower_clock": False, "signatures_checked": False, "consensus": False, "voting": False, "reviewed_by_someone_else": False}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    print(json.dumps(receipt(parser.parse_args().agave), indent=1))
