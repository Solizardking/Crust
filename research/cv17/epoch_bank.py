"""The whole bank over the end of an epoch: stake, rewards, the fee that each validator pays, and the bank hash. For a chain that runs Alpenglow.

``whole_bank`` has the blocks inside one epoch. In the first block of the next one the bank also does this, in this order:

1. It closes the old epoch: how much stake worked, was starting and was stopping. Stake starts and stops by at most 9% of all stake per epoch.
2. It picks the validators for the epoch after the next: a consensus key, stake, and enough lamports for the fee. Each pays the fee, and it is burned.
3. It works out the reward of every stake account, and pays the validators their part.
4. It writes down how many lamports the new epoch may pay out.

The stake accounts get theirs in the blocks after that. The rules come from Agave 4.5.2, ``solana-runtime``, ``solana-stake-interface`` 5.1.1
and ``agave-math-utils`` 4.5.1. This file copies no code from them.

It takes as given what votes write into a vote account: how much a validator has earned. What it does not know, it refuses.
"""
from collections import namedtuple
import struct

from crust_sdk.app import SYSTEM_PROGRAM, address, address_bytes
from research.cv17 import epoch_clock
from research.cv17.whole_bank import BLOCKHASHES, CLOCK, FEE, NANOSECONDS, SLOT_HASHES, SLOT_HISTORY, VOTE, Row, WholeBank, bank_hash, blockhashes, slot_hashes, words

STAKE, SYSVAR, INCINERATOR = "Stake11111111111111111111111111111111111111", "Sysvar1111111111111111111111111111111111111", "1nc1nerator11111111111111111111111111111111"
STAKE_HISTORY, EPOCH_REWARDS = "SysvarStakeHistory1111111111111111111111111", "SysvarEpochRewards1111111111111111111111111"
#: Two accounts that Agave derives from the address of the Alpenglow feature: the stake of each validator, and what an epoch may pay out.
SHARES, INFLATION = "CHfmHwNcskfxg1ZnLatbHbmVvYbA6rLDz3Xok5a3Ku8i", "3vJzniWALu2qGFJ1ZY6JD3Y2ZmA5zWqmVdDX7yBXHgu7"
SOL, NEVER, TOP = 10**9, (1 << 64) - 1, (1 << 128) - 1
TOWER_ENDS = NEVER, NEVER, NEVER                            # stands in a list of credits where Alpenglow began
MOST_VALIDATORS, LATER = 2000, struct.Struct("<QQ32s16sQQ?")
#: Nanoseconds of a slot, the fee of a validator, and how many stake accounts one block pays. With every feature on since the first slot,
#: the first epoch still has the slots that the chain began with, and all others have 200 ms.
Slots = namedtuple("Slots", "nanoseconds fee stakes")
BEGIN = {400: Slots(400_000_000, 1_600_000_000, 4096), 300: Slots(300_000_000, 1_200_000_000, 3072)}
OTHERS = Slots(200_000_000, 800_000_000, 2048)
Refused = epoch_clock.Refused


def rent(size):
    return (128 + size) * 6960


# ---- accounts

class Stake(namedtuple("Stake", "voter amount start stop seen")):
    """What a stake account says: for whom, how much, from and to which epoch, and up to which credit it has been paid."""
    AT = struct.Struct("<32sQQQ8sQ")

    @classmethod
    def read(cls, data):
        if len(data) != 200 or data[:4] != b"\2\0\0\0":
            return None
        voter, amount, start, stop, _, seen = cls.AT.unpack_from(data, 124)
        return cls(address(voter), amount, start, stop, seen)

    def write(self, data):
        return data[:124] + self.AT.pack(address_bytes(self.voter), self.amount, self.start, self.stop, data[180:188], self.seen) + data[196:]


class Vote(namedtuple("Vote", "node rewards_to fees_to rewards_part fees_part pending key credits")):
    """What a vote account says, as far as an epoch needs it. ``credits`` has the last two entries."""

    @classmethod
    def read(cls, data):
        if len(data) != 3762 or data[:4] != b"\3\0\0\0":
            raise Refused("a vote account of another version")
        node, _, rewards, fees, rewards_part, fees_part, pending, key = struct.unpack_from("<32s32s32s32sHHQB", data, 4)
        count, entries = cls.entries(data)
        return cls(address(node), address(rewards), address(fees), rewards_part, fees_part, pending, bool(key), entries)

    @staticmethod
    def entries(data):
        """Where the list of credits begins, and the list: epoch, credits at its end, credits at its start."""
        at = 145 + 48 * data[144]
        at += 8 + 13 * struct.unpack_from("<Q", data, at)[0]
        at += 1 + 8 * data[at]
        at += 8 + 40 * struct.unpack_from("<Q", data, at)[0]
        return at, tuple(struct.iter_unpack("<QQQ", data[at + 8:at + 8 + 24 * struct.unpack_from("<Q", data, at)[0]]))

    @classmethod
    def with_entries(cls, data, entries):
        at, old = cls.entries(data)
        out = data[:at] + struct.pack("<Q", len(entries)) + b"".join(struct.pack("<QQQ", *e) for e in entries) + data[at + 8 + 24 * len(old):]
        if any(out[len(data):]):
            raise Refused("more credits than the account holds")
        return out[:len(data)].ljust(len(data), b"\0")


# ---- arithmetic

def _step(waiting, all_waiting, working):
    """How much of one account's stake may start or stop in an epoch: its part of 9% of all working stake."""
    if not (waiting and all_waiting and working):
        return 0
    return min(waiting, min(min(waiting * working, TOP) * 900, TOP) // (all_waiting * 10_000))


def activation(stake, epoch, history):
    """How much of a stake works, is starting and is stopping in ``epoch``. ``history`` has the same three for all stake, by epoch."""
    if stake.start != stake.stop and (epoch < stake.start != NEVER or any(at < epoch and at not in history for at in (stake.start, stake.stop))):
        raise Refused("stake that starts later, or from an epoch that the history does not have")
    if stake.start == NEVER:
        working, starting = stake.amount, 0
    elif stake.start == stake.stop:
        working, starting = 0, 0
    elif epoch == stake.start:
        working, starting = 0, stake.amount
    else:
        working, at = 0, stake.start
        while at in history and history[at][1]:
            working = min(stake.amount, working + max(1, _step(stake.amount - working, history[at][1], history[at][0])))
            at += 1
            if working == stake.amount or at >= min(epoch, stake.stop):
                break
        starting = stake.amount - working
    if epoch < stake.stop:
        return working, starting, 0
    if epoch == stake.stop:
        return working, 0, working
    at = stake.stop
    while at in history and history[at][2]:
        working = max(0, working - max(1, _step(working, history[at][2], history[at][0])))
        at += 1
        if not working or at >= epoch:
            break
    return working, 0, working


YEAR, ONE, RATE = 31_556_925_993_600_000, 1 << 64, 10**15


def _slot_decay(nanoseconds):
    """What is left of the rate after one slot, if 30% go in a year. In units of 2^-64, every step rounded down."""
    term, total = ONE * 30 // 170, 0                       # ln(100/70) = 2 artanh(30/170)
    for i in range(32):
        total += term // (2 * i + 1)
        term = term * 900 // 28_900
    x = 2 * total * nanoseconds // YEAR
    second = x * x // (2 * ONE)
    return ONE - (x - second + second * x // (3 * ONE))


def _decayed(rate, nanoseconds, slots):
    left, base = ONE, _slot_decay(nanoseconds)
    while slots:
        if slots & 1:
            left = left * base >> 64
        slots >>= 1
        base = base * base >> 64
    return rate * left >> 64


def siphash13(data):
    """SipHash-1-3 with a key of zeros."""
    mask = NEVER
    v0, v1, v2, v3 = 0x736F6D6570736575, 0x646F72616E646F6D, 0x6C7967656E657261, 0x7465646279746573

    def mix(v0, v1, v2, v3):
        turn = lambda x, n: (x << n | x >> 64 - n) & mask
        v0 = v0 + v1 & mask
        v1, v0, v2 = turn(v1, 13) ^ v0, turn(v0, 32), v2 + v3 & mask
        v3 = turn(v3, 16) ^ v2
        v0, v2 = v0 + v3 & mask, v2 + v1 & mask
        return v0, turn(v1, 17) ^ v2, turn(v2, 32), turn(v3, 21) ^ v0
    whole = len(data) & ~7
    for at in range(0, whole + 1, 8):
        word = int.from_bytes(data[at:at + 8], "little") | (len(data) & 255) << 56 if at == whole else int.from_bytes(data[at:at + 8], "little")
        v0, v1, v2, v3 = mix(v0, v1, v2, v3 ^ word)
        v0 ^= word
    v2 ^= 255
    for _ in range(3):
        v0, v1, v2, v3 = mix(v0, v1, v2, v3)
    return v0 ^ v1 ^ v2 ^ v3


def part(seed, key, parts):
    """In which of ``parts`` blocks a stake account is paid."""
    return siphash13(seed + address_bytes(key)) * parts >> 64


# ---- the bank

Due = namedtuple("Due", "amount seen reward fees")          # what a stake account gets: its stake with the reward, its credit, and lamports


class EpochBank(WholeBank):
    """All accounts of a chain with any number of validators, from its first block on."""

    def __init__(self, accounts, first, schedule, begin):
        self.accounts, self.schedule, self.before = dict(accounts), schedule, {}
        self.slots = BEGIN[begin]
        self.total = tuple(sum(column) & 65535 for column in zip(*(words(k, a) for k, a in accounts.items())))
        self.capital, self.slot, self.height, self.price = sum(a.lamports for a in accounts.values()), 0, 0, FEE
        self.hash = bank_hash(bytes(32), 0, first, self.total)
        self.blockhash, self.history, self.due, self.starts = first, {}, None, 0
        chosen = self.choose(self.stake_of_votes(0), self.slots.fee)
        self.chosen = {epoch: chosen for epoch in range(schedule.leaders(0) + 1)}       # by epoch: each validator, its vote account and stake

    # -- small things

    def change(self, key, new):
        self.before.setdefault(key, self.accounts.get(key))
        super().change(key, new)

    def changed(self):
        """What the last block left in the accounts that it changed."""
        return {key: self.accounts.get(key) for key, old in self.before.items() if self.accounts.get(key) != old}

    def put(self, key, lamports, data, owner):
        self.change(key, Row(lamports, data, owner, False) if lamports else None)

    def more(self, key, lamports):
        old = self.accounts.get(key) or Row(0, b"", SYSTEM_PROGRAM, False)
        self.put(key, old.lamports + lamports, old.data, old.owner)

    def sysvar(self, key, data, lamports=None):
        """A sysvar keeps its lamports, but has at least what its size needs."""
        old = self.accounts.get(key)
        self.put(key, max(rent(len(data)), lamports if lamports is not None else old.lamports if old else 1), data, SYSVAR)

    def stakes(self):
        for key, account in self.accounts.items():
            if account.owner == STAKE and (stake := Stake.read(account.data)):
                yield key, account, stake

    def votes(self):
        return {k: a for k, a in self.accounts.items() if a.owner == VOTE}

    def stake_of_votes(self, epoch):
        out = {}
        for _, _, stake in self.stakes():
            if working := activation(stake, epoch, self.history)[0]:
                out[stake.voter] = out.get(stake.voter, 0) + working
        return out

    def choose(self, stake, fee):
        """The validators that may take part: a consensus key, stake, and lamports for the fee besides what is owed to delegators."""
        found = {}
        for key, account in self.votes().items():
            vote = Vote.read(account.data)
            if vote.key and stake.get(key) and account.lamports - vote.pending >= rent(3762) + fee:
                found[key] = vote, stake[key]
        if len(found) > MOST_VALIDATORS:
            last = sorted((s for _, s in found.values()), reverse=True)[MOST_VALIDATORS]
            found = {k: v for k, v in found.items() if v[1] > last}
        return found

    def may_receive(self, key, lamports):
        """Whether an account that is no vote account may be paid. If not, the lamports are burned."""
        account = self.accounts.get(key) or Row(0, b"", SYSTEM_PROGRAM, False)
        return account.owner == SYSTEM_PROGRAM and (key == INCINERATOR or account.lamports > 0 or account.lamports + lamports >= rent(len(account.data)))

    # -- inflation

    def first_slot(self, epoch):
        whole, slot = self.schedule.normal
        return slot + (epoch - whole) * self.schedule.slots if epoch >= whole else epoch_clock.FIRST * ((1 << epoch) - 1)

    def may_pay(self, capital, epoch):
        """How many lamports an epoch may pay out. The rate starts at 8% in a year and loses 30% of itself each year, down to 1.5%."""
        first, second = self.first_slot(epoch), self.first_slot(1)
        rate = _decayed(_decayed(80 * 10**12, self.slots.nanoseconds, min(first, second)), OTHERS.nanoseconds, max(0, first - second))
        slots = self.first_slot(epoch + 1) - first
        return capital * max(rate, 15 * 10**12) // RATE * slots * (OTHERS if epoch else self.slots).nanoseconds // YEAR

    # -- the first block of an epoch

    def begin(self, slot):
        old, new = self.schedule.epoch(self.slot), self.schedule.epoch(slot)
        if new != old + 1 or self.schedule.leaders(slot) != new + 1 or self.due is not None:
            raise Refused("an epoch without a block, leaders that are chosen late, or rewards that are not paid yet")
        capital, accounts = self.capital, list(self.stakes())
        # 1. The old epoch ends. From here on ``history`` has it.
        status = {key: activation(stake, old, self.history) for key, _, stake in accounts}
        working = {}
        for key, _, stake in accounts:
            working[stake.voter] = working.get(stake.voter, 0) + status[key][0]
        self.history[old] = tuple(map(sum, zip(*status.values()))) if status else (0, 0, 0)
        # 2. Who takes part, and with how much stake each did in the old epoch.
        chosen = self.choose(self.stake_of_votes(new), OTHERS.fee)
        share = {key: working.get(key, 0) for key in chosen}
        rows = b"".join(address_bytes(k) + struct.pack("<Q", share[k]) for k in sorted(share, key=address_bytes))
        self.put(SHARES, rent(16 + 40 * MOST_VALIDATORS), struct.pack("<QQ", old, len(share)) + rows, SYSTEM_PROGRAM)
        # 3. The rewards, from the accounts as they are now. In the first epoch there are none.
        if not old and any(vote.credits and vote.credits[0] != TOWER_ENDS for vote, _ in chosen.values()):
            raise Refused("credits from before Alpenglow")
        budget = self.budget(old)
        self.due, commissions = self.rewards(old, accounts, status, chosen, share, budget) if old else ({}, {})
        self.chosen = {e: c for e, c in self.chosen.items() if e > new - 4} | {new + 1: chosen}
        for key in chosen:
            self.more(key, -OTHERS.fee)
        self.more(INCINERATOR, OTHERS.fee * len(chosen))
        paid, burned, fees = self.pay_validators(commissions, share)
        if paid + burned + sum(d.reward for d in self.due.values()) > budget:
            raise Refused("more rewards than the epoch may pay out")
        # 4. The plan for the stake accounts, and what the new epoch may pay out.
        self.starts = self.height + 1
        most = 1 if new < self.schedule.normal[0] else max(1, self.schedule.slots // 10)
        self.parts = min(max(1, -(-len(self.due) // OTHERS.stakes)), most)
        self.spent, self.budgeted, self.seed = paid + burned, budget, self.blockhash
        self.rewards_account(True)
        self.more(EPOCH_REWARDS, fees)
        before = self.accounts[INFLATION].data[:24]
        kept = paid - self.to_incinerator + sum(d.reward for d in self.due.values())
        data = struct.pack("<QQQ", self.may_pay(capital + kept, new), self.schedule.slots, new) + b"\1" + before
        self.put(INFLATION, rent(len(data)), data, SYSTEM_PROGRAM)

    def budget(self, epoch):
        data = self.accounts[INFLATION].data
        for at in (0, 25) if data[24] else (0,):
            most, _, which = struct.unpack_from("<QQQ", data, at)
            if which == epoch:
                return most
        raise Refused("no budget for the epoch")

    def rewards(self, old, accounts, status, chosen, share, budget):
        """For each stake account what it gets, and for each account that takes a validator's part: lamports, lamports to burn, and whether it is a vote account."""
        due, commissions = {}, {}
        for key, account, stake in accounts:
            working, starting, _ = status[key]
            if not working and not starting:
                continue
            at = stake.voter
            fits = lambda reward: min(stake.amount + reward, max(0, account.lamports + reward - rent(200)))
            if at not in chosen:
                if fits(0) != stake.amount:
                    due[key] = Due(stake.amount, stake.seen, 0, 0)
                    self.add(commissions, at, 0, False)
                continue
            vote = chosen[at][0]
            fees = min(vote.pending, vote.pending * working // share[at]) if share[at] else 0
            found = self.earned(old, stake, vote, working, share[at], budget)
            if found is None and fits(0) != stake.amount:
                found = 0, stake.seen
            if found is None:
                if fees:
                    due[key] = Due(stake.amount, stake.seen, 0, fees)
                continue
            reward, seen = found
            # The validator's part is the one from an epoch earlier, so that it cannot be raised at the last moment.
            part = next((self.chosen[e][at][0] for e in (old, old + 1) if at in self.chosen.get(e, ())), vote).rewards_part
            own = reward * (10_000 - min(part, 10_000)) // 10_000
            due[key] = Due(stake.amount + own, seen, own, fees)
            self.add(commissions, vote.rewards_to, reward - own, vote.rewards_to == at)
        return due, commissions

    @staticmethod
    def add(commissions, to, lamports, is_vote):
        """If a vote account gets its own part, nobody else may send theirs there. That is burned."""
        have = commissions.setdefault(to, [0, 0, is_vote])
        if is_vote and not have[2]:
            have[:] = [0, have[0] + have[1], True]
        have[0 if have[2] == is_vote else 1] += lamports

    @staticmethod
    def earned(old, stake, vote, working, share, budget):
        """The reward of one stake account and the credit that it has then been paid up to. None if nothing changes."""
        credits = vote.credits[-1][1] if vote.credits else 0
        if credits < stake.seen:
            return 0, credits
        reward, seen = 0, stake.seen
        if credits > stake.seen and vote.credits[-1][0] == old:
            _, last, first = vote.credits[-1]
            seen = max(seen, last)
            count = last - first if stake.seen < first else last - stake.seen
            if count and working:                          # then ``share`` is at least as much
                reward = count * working // share
        if budget == 0 or stake.start == old:               # stake that started in this epoch did not work in it
            return 0, seen
        return (reward, seen) if reward or seen != stake.seen else None

    def pay_validators(self, commissions, share):
        """Lamports that were paid, that were burned, and that vote accounts held for their delegators."""
        paid, burned, fees, self.to_incinerator = 0, 0, 0, 0
        for to, (lamports, lost, is_vote) in commissions.items():
            burned += lost
            if not is_vote and not self.may_receive(to, lamports):
                burned += lamports
                continue
            self.more(to, lamports)
            paid += lamports
            self.to_incinerator += lamports if to == INCINERATOR and not is_vote else 0
        for key, account in self.votes().items():
            if pending := Vote.read(account.data).pending:
                # If the validator had no stake, its account keeps the lamports, but nobody is owed them any more.
                out = 0 if share.get(key) == 0 else pending
                self.put(key, account.lamports - out, account.data[:136] + bytes(8) + account.data[144:], account.owner)
                fees += out
        return paid, burned, fees

    def rewards_account(self, active):
        data = LATER.pack(self.starts, self.parts, self.seed, bytes(16), self.budgeted, self.spent, active)
        self.sysvar(EPOCH_REWARDS, data, None if active else 1)

    # -- the blocks after it

    def pay_stakes(self):
        """One part of the stake accounts in each block."""
        if self.due is None or self.height < self.starts:
            return
        now, old = self.height - self.starts, self.schedule.epoch(self.slot_now) - 1
        fees = 0
        for key, due in self.due.items():
            if part(self.seed, key, self.parts) != now:
                continue
            account = self.accounts[key]
            lamports, stake = account.lamports + due.reward + due.fees, Stake.read(account.data)
            amount = min(due.amount, max(0, lamports - rent(200)))
            stake = stake._replace(amount=amount, seen=due.seen, stop=old if not amount and due.amount else stake.stop)
            self.put(key, lamports, stake.write(account.data), STAKE)
            self.spent, fees = self.spent + due.reward, fees + due.fees
        self.rewards_account(True)
        self.more(EPOCH_REWARDS, -fees)
        if now + 1 == self.parts:
            self.rewards_account(False)
            self.due = None

    # -- a block

    def open(self, slot):
        """All that happens before the first transaction."""
        self.slot_now, self.height, self.before = slot, self.height + 1, {}
        first = self.schedule.epoch(slot) != self.schedule.epoch(self.slot)
        if first:
            self.begin(slot)
        self.pay_stakes()
        empty = Row(0, struct.pack("<Q", 0).ljust(20_488, b"\0"), SYSVAR, False)
        self.sysvar(SLOT_HASHES, slot_hashes((self.accounts.get(SLOT_HASHES) or empty).data, self.slot, self.hash))
        if first:
            rows = b"".join(struct.pack("<QQQQ", epoch, *self.history[epoch]) for epoch in sorted(self.history, reverse=True)[:512])
            self.sysvar(STAKE_HISTORY, (struct.pack("<Q", len(rows) // 32) + rows).ljust(16_392, b"\0"))

    def finish(self, leader, blockhash, signatures, time):
        """All that happens after the last transaction. ``leader`` is the vote account of the validator that made the block."""
        slot = self.slot_now
        self.sysvar(CLOCK, epoch_clock.closed(self.accounts[CLOCK].data, slot, time, self.schedule))
        self.put(NANOSECONDS, rent(8), struct.pack("<q", time), SYSTEM_PROGRAM)
        self.sysvar(BLOCKHASHES, blockhashes(self.accounts[BLOCKHASHES].data, blockhash, self.price))
        if signatures:
            self.pay_leader(leader, signatures * FEE - signatures * FEE // 2)
        self.sysvar(SLOT_HISTORY, slot_history(self.accounts[SLOT_HISTORY].data, slot))
        self.change(INCINERATOR, None)
        self.hash, self.slot, self.blockhash = bank_hash(self.hash, signatures, blockhash, self.total), slot, blockhash
        return self.hash

    def pay_leader(self, leader, fees):
        """The leader's part goes where its vote account said an epoch ago. The rest waits in the vote account for the delegators."""
        vote = self.chosen[self.schedule.epoch(self.slot_now)][leader][0]
        own = fees * min(vote.fees_part, 10_000) // 10_000
        if own and (vote.fees_to == leader or self.may_receive(vote.fees_to, own)):
            self.more(vote.fees_to, own)
        if fees - own:
            account = self.accounts[leader]
            pending = struct.pack("<Q", Vote.read(account.data).pending + fees - own)
            self.put(leader, account.lamports + fees - own, account.data[:136] + pending + account.data[144:], account.owner)


def slot_history(data, slot):
    """One bit for each slot, and the next slot. Slots that were left out have none."""
    tag, blocks = struct.unpack_from("<BQ", data)
    bits, following = struct.unpack_from("<QQ", data, 9 + 8 * blocks)
    if (tag, blocks, bits) != (1, 1 << 14, 1 << 20) or not following <= slot < bits:
        raise Refused("another history of slots, or one that starts over")
    out = bytearray(data)
    out[9 + (slot >> 3)] |= 1 << (slot & 7)
    struct.pack_into("<Q", out, 17 + 8 * blocks, slot + 1)
    return bytes(out)
