"""The hash of the whole bank in every block of chains that cross epochs, computed by Crust and compared with Agave 4.5.2's bank with Alpenglow on.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.epoch_boundary --agave PATH > NEW.json     # PATH: epoch_boundary, built from the folder agave

Crust starts from the accounts of Agave's first bank. After that it takes nothing from Agave: ``epoch_bank`` works out every account that a
block changes, and each hash from its own last one. Then both sides are compared: the hash, the sum of all lamports, and every changed account.

Two things are made up and given to both, since nobody votes here: what each validator has earned, and when stake starts and stops.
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

from crust_sdk.app import SYSTEM_PROGRAM, address, address_bytes
from research.cv14.m1.bank import Account, Config, Transaction, describe
from research.cv14.m1.replay import name, transfer
from research.cv14.m4 import replay as m4
from research.cv14.m4.bank import message
from research.cv17.block_replay import FullReplayBank
from research.cv17.epoch_bank import BEGIN, FEE, INCINERATOR, NEVER, OTHERS, SOL, STAKE, TOWER_ENDS, VOTE, EpochBank, Stake, Vote, rent
from research.cv17.epoch_clock import SECOND, Schedule
from research.cv17.whole_bank import Row

SCHEMA = "crust/cv17-epoch-boundary/receipt/v1"
FIRST_BANK = Path(__file__).with_name("epoch-boundary-first-bank.json")
BORN, CONFIG = 1_800_000_000, Config(FEE, 6960)
RICH, PAYER, FRIEND = (name(f"cv17 boundary {n}") for n in ("rich", "payer", "friend"))
#: The consensus key of every validator here: the generator of the curve, a public constant. Nothing signs with it, and nothing checks with it.
KEY = bytes.fromhex("97f1d3a73197d7942695638c4fa9ac0fc3688c4f9774b905a14e3a3f171bac586c55e83ff97a1aeffb3af00adb22c6bb")
#: The chains: how long an epoch is, how many epochs, the milliseconds of a slot in the first epoch, and how many more stake accounts and validators.
CHAINS = {"epochs of 32": (Schedule(32, 32), 9, 400, 0, 0), "epochs of 45": (Schedule(45, 45), 6, 300, 0, 0),
          "epochs that grow": (Schedule(256, 256, True), 5, 400, 0, 0), "many stake accounts": (Schedule(32, 32), 4, 300, 5000, 0),
          "many validators": (Schedule(32, 32), 3, 400, 0, 2005)}
#: The validators. Their part of the rewards and of the fees in 1/10,000, who receives each, the lamports in the vote account, and the stake in SOL.
#: "own" is the vote account itself, "node" the wallet of the validator, "new" a wallet that does not exist yet.
VALIDATORS = {
    "five percent": (500, 10_000, "own", "node", 40 * SOL, 900_000), "nothing": (0, 0, "own", "node", 40 * SOL, 700_000),
    "everything": (10_000, 5_000, "own", "own", 40 * SOL, 500_000), "more than everything": (12_000, 20_000, "own", "node", 40 * SOL, 200_000),
    "to a wallet": (1_234, 3_333, "friend", "friend", 40 * SOL, 300_000), "to nobody": (700, 1, "incinerator", "incinerator", 40 * SOL, 250_000),
    "to a new wallet": (1, 9_999, "new", "new", 40 * SOL, 1_000), "to another validator": (800, 2_500, "nothing", "nothing", 40 * SOL, 400_000),
    "runs out": (900, 1_000, "own", "node", rent(3762) + BEGIN[400].fee, 100_000), "no key": (100, 100, "own", "node", 40 * SOL, 50_000),
    "no stake": (100, 100, "own", "node", 40 * SOL, 0), "stake leaves": (600, 400, "own", "node", 40 * SOL, 20_000),
    "stake comes": (300, 300, "own", "node", 40 * SOL, 0), "earns nothing": (200, 2_000, "own", "node", 40 * SOL, 30_000),
    "owes its delegators": (0, 10_000, "own", "node", rent(3762) + 2 * OTHERS.fee, 10_000), "short of rent": (0, 10_000, "own", "node", 3 * OTHERS.fee + rent(3762) // 2, 10_000)}


def who(validator, what="vote"):
    return name(f"cv17 boundary {what} {validator}")


def vote_account(validator):
    rewards, fees, rewards_to, fees_to, lamports, _ = VALIDATORS.get(validator, (400, 600, "own", "own", 40 * SOL, 0))
    places = {"own": who(validator), "node": who(validator, "node"), "friend": FRIEND, "incinerator": INCINERATOR, "new": who(validator, "new"), "nothing": who("nothing")}
    node = address_bytes(who(validator, "node"))
    data = struct.pack("<I32s32s32s32sHHQ", 3, node, node, address_bytes(places[rewards_to]), address_bytes(places[fees_to]), rewards, fees, 0)
    data += bytes(1) if validator == "no key" else b"\1" + KEY
    data += struct.pack("<QBQQ32s", 0, 0, 1, 0, node) + struct.pack("<QQq", 0, 0, 0)            # no votes, no root, who may vote, no credits, no time
    return Row(lamports, data.ljust(3762, b"\0"), VOTE, False)


def stake_account(validator, lamports, amount=None, start=NEVER, stop=NEVER, seen=0):
    """A stake account. Without an epoch in which it starts it has always worked. Without a validator it is not used yet."""
    owner = address_bytes(FRIEND)
    data = struct.pack("<IQ32s32sqQ32s", 1 if validator is None else 2, rent(200), owner, owner, 0, 0, bytes(32)).ljust(200, b"\0")
    if validator:
        data = Stake(who(validator), lamports - rent(200) if amount is None else amount, start, stop, seen).write(data)
    return Row(lamports, data, STAKE, False)


def genesis(title):
    """The accounts that Agave's first bank is given, besides its own."""
    rng, more = random.Random(f"crust cv17 boundary {title}"), CHAINS[title]
    out = {RICH: Row(400_000_000 * SOL, b"", SYSTEM_PROGRAM, False), PAYER: Row(1000 * SOL, b"", SYSTEM_PROGRAM, False), FRIEND: Row(SOL, b"", SYSTEM_PROGRAM, False)}
    for validator, (*_, stake) in VALIDATORS.items():
        out[who(validator, "node")] = Row(SOL, b"", SYSTEM_PROGRAM, False)
        out[who(validator)] = vote_account(validator)
        if stake:
            out[who(validator, "stake")] = stake_account(validator, stake * SOL)
        for n in range(2 if stake else 0):                                          # these start in the first epoch, and some need more than one
            out[who(validator, f"stake {n}")] = stake_account(validator, rng.randrange(10, 60_000) * SOL + rng.randrange(SOL), start=0)
    for n in range(4):
        out[who(n, "unused stake")] = stake_account(None, rng.randrange(10, 90_000) * SOL)
    # Accounts that hold less than their stake needs, as after a rise of the rent. Agave then lowers the stake.
    out[who("short", "stake")] = stake_account("five percent", 50 * SOL, amount=50 * SOL)
    out[who("short, no reward", "stake")] = stake_account("no key", 50 * SOL, amount=50 * SOL)
    out[who("short, earns nothing", "stake")] = stake_account("earns nothing", 50 * SOL, amount=50 * SOL)
    out[who("one lamport", "stake")] = stake_account("nothing", SOL, amount=1, start=0)
    out[who("empty", "stake")] = stake_account("no key", rent(200), amount=5)
    out[who("started and stopped", "stake")] = stake_account("five percent", 7 * SOL, start=0, stop=0)
    out[who("paid too far", "stake")] = stake_account("nothing", 8_000 * SOL, seen=NEVER // 2)      # its vote account was made anew since
    for n in range(more[4]):                                 # more than may take part, and some have the same stake
        out[who(n)], out[who(n, "small stake")] = vote_account(n), stake_account(n, rent(200) + (5 + n // 4) * SOL)
    for n in range(more[3]):
        out[who(n, "small stake")] = stake_account(rng.choice(list(VALIDATORS)[:8]), rng.randrange(2, 900) * SOL + rng.randrange(SOL))
    return out


def blockhash(title, slot):
    return sha256(f"crust cv17 boundary {title} {slot}".encode()).digest()


def slots(title):
    """The slots of a chain. Now and then some are left out, and by name the first and the last one of an epoch, and eight around an end."""
    schedule, epochs, *_ = CHAINS[title]
    rng, first, gone = random.Random(f"crust cv17 boundary slots {title}"), [], set()
    slot = 0
    while len(first) < epochs:
        slot += 1
        if schedule.epoch(slot) != schedule.epoch(slot - 1):
            first.append(slot)
        if rng.random() < .05:
            gone.add(slot)
    if epochs > 4:
        gone |= {first[1], first[2] - 1, *range(first[3] - 4, first[3] + 4)}
    return [s for s in range(1, slot) if s not in gone]


# ---- what a block holds

def transactions(rng, bank, n):
    """Transfers: between wallets, to accounts of validators and of stake, to a wallet that does not exist, and some that fail."""
    # The last two validators and one stake account get nothing, so that they stay short of lamports.
    places = [FRIEND, RICH, name(f"cv17 boundary new {n}"), *(who(v, w) for v in rng.sample(list(VALIDATORS)[:-2], 2) for w in ("vote", "node")),
              rng.choice([k for k, _, _ in bank.stakes() if k != who("empty", "stake")])]
    for i in range(rng.choice((0, 0, 1, 2, 5))):
        lamports = rng.choice((rng.randrange(1, SOL), SOL, 500_000_000 * SOL // 1000, 2000 * SOL))
        steps = [transfer(PAYER, rng.choice(places), lamports + i)]
        if rng.random() < .3:
            steps.append(transfer(RICH, rng.choice(places), rng.randrange(1, SOL)))      # a second signature
        yield Transaction(PAYER, tuple(steps))


def given(rng, bank, slot, schedule):
    """What votes and the stake program would have written in this block: credits, and stake that starts or stops."""
    epoch, out = schedule.epoch(slot), {}
    if bank.due is not None:
        return out                                          # while stake accounts are paid, the stake program refuses
    if rng.random() < .15:
        stake, budget = {key: lot for key, (_, lot) in bank.chosen[epoch].items()}, bank.budget(epoch) or SOL // 1000
        for key in sorted(stake):
            # At most a sixth of the epoch's budget in one block, and never more than all of it in an epoch.
            part = budget // 6 * stake[key] // sum(stake.values()) * rng.randrange(2, 7) // 6
            if part and key != who("earns nothing") and rng.random() < .8:
                data, entries = bank.accounts[key].data, list(Vote.read(bank.accounts[key].data).credits)
                if not entries:
                    entries = [TOWER_ENDS] if epoch == 0 else []
                last = entries[-1] if entries else (None, 0, 0)
                if last == TOWER_ENDS or last[0] != epoch:
                    before = 0 if last == TOWER_ENDS else last[1]
                    entries.append((epoch, before, before))
                    last = entries[-1]
                if last[1] + part - last[2] <= budget * stake[key] // sum(stake.values()):
                    entries[-1] = epoch, last[1] + part, last[2]
                    out[key] = Vote.with_entries(data, entries[-64:])
    if out and epoch > 1:                                    # as after a merge with stake that has been paid up to a later credit
        key, entries = who("everything", "stake 0"), Vote.read(out.get(who("everything"), bank.accounts[who("everything")].data)).credits
        stake = Stake.read(bank.accounts[key].data)
        if entries and entries[-1][0] == epoch and stake.seen <= entries[-1][2]:
            out[key] = stake._replace(seen=(entries[-1][1] + entries[-1][2]) // 2).write(bank.accounts[key].data)
    if epoch and rng.random() < .15:
        key, account = rng.choice([(k, a) for k, a in bank.accounts.items() if a.owner == STAKE])
        stake = Stake.read(account.data)
        if stake is None or stake.stop < epoch and account.lamports > rent(200) + SOL:       # not used, or stopped before: it starts
            to = rng.choice(sorted(bank.chosen[epoch]))
            credits = Vote.read(out.get(to, bank.accounts[to].data)).credits
            data = b"\2" + account.data[1:]
            out[key] = Stake(to, account.lamports - rent(200), epoch, NEVER, credits[-1][1] if credits else 0).write(data)
        elif stake.stop == NEVER and stake.start != epoch:
            out[key] = stake._replace(stop=epoch).write(account.data)
    if epoch and rng.random() < .05:                         # a validator asks for another part of the rewards and of the fees
        key = rng.choice(sorted(bank.chosen[epoch]))
        data = out.get(key, bank.accounts[key].data)
        out[key] = data[:132] + struct.pack("<HH", rng.randrange(10_001), rng.randrange(10_001)) + data[136:]
    if epoch == 1 and not Vote.read(bank.accounts[who("stake comes")].data).pending:
        data = bank.accounts[who("stake comes")].data        # somebody gives lamports for its delegators before it has any that work
        out[who("stake comes")] = data[:136] + struct.pack("<Q", SOL) + data[144:]
        data = out.get(who("owes its delegators"), bank.accounts[who("owes its delegators")].data)
        out[who("owes its delegators")] = data[:136] + struct.pack("<Q", SOL // 2) + data[144:]
        key = who(0, "unused stake")
        account = bank.accounts[key]
        if Stake.read(account.data) is None:
            out[key] = Stake(who("stake comes"), account.lamports - rent(200), 1, NEVER, 0).write(b"\2" + account.data[1:])
    if epoch == 2 and who("stake leaves", "stake") not in out and bank.schedule.epoch(bank.slot) == 2:
        for what in ("stake", "stake 0", "stake 1"):
            key = who("stake leaves", what)
            stake = Stake.read(bank.accounts[key].data)
            if stake.stop == NEVER:
                out[key] = stake._replace(stop=2).write(bank.accounts[key].data)
    return out


# ---- Crust's side

def execute(bank, tx):
    """Runs a transaction on the accounts that it names."""
    keys = {tx.payer, *(a.address for i in tx.instructions for a in i.accounts)}
    runner = FullReplayBank({k: Account(a.lamports, a.data, a.owner, a.executable) for k in keys if (a := bank.accounts.get(k))}, CONFIG, {})
    outcome = runner.execute(tx)
    for key in keys:
        after = runner.get(key)
        new = Row(after.lamports, bytes(after.data), after.owner, after.executable) if after.lamports else None
        if new != bank.accounts.get(key):
            bank.change(key, new)
    return outcome, runner


def run(title, accounts, kind=EpochBank):
    """Yields for each block what it holds, and what Crust has after it."""
    schedule, _, begin, *_ = CHAINS[title]
    bank, rng, time = kind(accounts, blockhash(title, 0), schedule, begin), random.Random(f"crust cv17 boundary blocks {title}"), BORN * SECOND
    for n, slot in enumerate(slots(title), 1):
        bank.open(slot)
        leader, signatures, raw, said = rng.choice(sorted(bank.chosen[schedule.epoch(slot)])), 0, [], []
        for tx in transactions(rng, bank, n):
            outcome, runner = execute(bank, tx)
            signers = outcome.fee // FEE
            signatures += signers
            raw.append(m4.b64(m4.unsigned(message(runner, tx, bank.blockhash))))
            said.append(describe(outcome))
        changes = given(rng, bank, slot, schedule)
        for key, data in changes.items():
            bank.data(key, data)
        time += rng.randrange(150, 900) * 1_000_000 + rng.randrange(1_000_000)
        node, newest = Vote.read(bank.accounts[leader].data).node, blockhash(title, slot)
        bank.finish(leader, newest, signatures, time)
        yield {"slot": slot, "leader": [node, leader], "time": time, "blockhash": address(newest), "transactions": raw,
               "given": {k: m4.b64(d) for k, d in changes.items()}}, said, bank


# ---- Agave's side

def agave(runner, title, blocks):
    (schedule, _, begin, *_), leader = CHAINS[title], "five percent"
    asked = {"schedule": [schedule.slots, schedule.offset, schedule.warmup], "creation_time": BORN, "milliseconds_per_slot": begin, "lamports_per_signature": FEE,
             "blockhash": address(blockhash(title, 0)), "leader": [who(leader, "node"), who(leader)],
             "accounts": {k: [a.lamports, m4.b64(a.data), a.owner] for k, a in genesis(title).items()}, "blocks": blocks}
    return m4.agave(runner, asked)


def rows(raw):
    return {k: Row(a[0], b64decode(a[1]), a[2], a[3]) if a[0] else None for k, a in raw.items()}


def first_bank(title):
    """The accounts of Agave's first bank: those that the chain gives it, and from the file about 320 of its own."""
    saved = json.loads(FIRST_BANK.read_text())
    unpack = lambda a: Row(a[0], b64decode(a[1]).ljust(a[2], b"\0"), a[3], a[4])
    return genesis(title) | {k: unpack(a) for k, a in (saved["every chain"] | saved[title]).items()}


def save_first_banks(runner):
    """Agave's own accounts in its first bank. Zeros at the end of an account are left out."""
    own = {}
    for title in CHAINS:
        given_to_it = genesis(title)
        pack = lambda a: [a.lamports, m4.b64(a.data.rstrip(b"\0")), len(a.data), a.owner, a.executable]
        own[title] = {k: pack(a) for k, a in sorted(rows(agave(runner, title, [])[0]["accounts"]).items()) if k not in given_to_it}
    same = {k: a for k, a in next(iter(own.values())).items() if all(o.get(k) == a for o in own.values())}
    FIRST_BANK.write_text(json.dumps({"every chain": same} | {t: {k: a for k, a in o.items() if k not in same} for t, o in own.items()}, indent=0) + "\n")


# ---- both

def compare(title, runner=None):
    """Runs one chain in Crust and says what it found. With Agave it also runs there, and stops at the first difference."""
    accounts, schedule = first_bank(title), CHAINS[title][0]
    bank = EpochBank(accounts, blockhash(title, 0), schedule, CHAINS[title][2])
    first, hashes, errors, count, ends, asked, ours = address(bank.hash), sha256(bank.hash), Counter(), Counter(), [], [], []
    for block, said, bank in run(title, accounts):
        asked.append(block)
        hashes.update(bank.hash)
        errors.update(mine["error"] or "none" for mine in said)
        changed = bank.changed()
        count += {"blocks": 1, "transactions": len(said), "changed_accounts": len(changed)}
        epoch, slot = schedule.epoch(block["slot"]), block["slot"]
        if bank.starts == bank.height + 1:
            ends.append({"epoch": epoch, "slot": slot, "validators": len(bank.chosen[epoch + 1]), "stake_accounts_to_pay": len(bank.due), "blocks_to_pay_them": bank.parts,
                         "lamports_paid_or_burned": bank.spent + sum(d.reward for d in bank.due.values()), "lamports_allowed": bank.budgeted, "bank_hash": address(bank.hash)})
        if runner:
            ours.append((said, address(bank.hash), bank.capital, changed))
    if runner:
        start, *theirs = agave(runner, title, asked)
        if rows(start["accounts"]) != accounts or (start["bank_hash"], start["capitalization"]) != (first, sum(a.lamports for a in accounts.values())):
            raise AssertionError(f"{title}: another first bank")
        for block, (said, mine, capital, changed), got in zip(asked, ours, theirs, strict=True):
            at, written = f"{title}, slot {block['slot']}", rows(got["changed"])
            for key in {*changed, *written}:
                if key not in written or key in changed and changed[key] != written[key]:
                    raise AssertionError(f"{at}, {key}: Crust {changed[key]}, Agave {written.get(key, 'did not change it')}")
            if said != [m4.outcome(raw) for raw in got["results"]]:
                raise AssertionError(f"{at}: other results")
            if (mine, capital) != (got["bank_hash"], got["capitalization"]):
                raise AssertionError(f"{at}: Crust {mine} {capital}, Agave {got['bank_hash']} {got['capitalization']}")
    last = asked[-1]["slot"]
    return {"slots_in_an_epoch": schedule.slots, "epochs_that_grow": schedule.warmup, "last_slot": last, "slots_left_out": last - len(asked), "accounts_at_the_end": len(bank.accounts),
            **count, "errors": dict(sorted(errors.items())), "given_sha256": sha256(json.dumps(asked, sort_keys=True).encode()).hexdigest(),
            "first_bank_hash": first, "last_bank_hash": address(bank.hash), "all_bank_hashes_sha256": hashes.hexdigest(), "ends_of_epochs": ends}


def receipt(runner):
    chains = {title: compare(title, runner) for title in CHAINS}
    return {"schema": SCHEMA, "reference": "Agave 4.5.2, its bank in memory with every feature on, Alpenglow too",
            "reference_executable_sha256": sha256(Path(runner).read_bytes()).hexdigest(), "chains": chains,
            "together": {**{k: sum(c[k] for c in chains.values()) for k in ("blocks", "transactions", "changed_accounts")}, "ends_of_epochs": sum(len(c["ends_of_epochs"]) for c in chains.values())},
            "different": 0,
            "claims": {"whole_bank_hash_over_an_epoch": True, "stake_rewards_and_fee_of_validators": True, "credits_computed_from_votes": False, "vote_and_stake_programs_run": False,
                       "tower_rewards": False, "features_that_start_at_an_epoch": False, "public_snapshot_or_network_used": False, "signatures_checked": False, "consensus": False,
                       "voting": False, "reviewed_by_someone_else": False}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agave", required=True)
    parser.add_argument("--first-banks", action="store_true", help="write the accounts of Agave's first banks anew instead")
    chosen = parser.parse_args()
    if chosen.first_banks:
        save_first_banks(chosen.agave)
    else:
        print(json.dumps(receipt(chosen.agave), indent=1))
