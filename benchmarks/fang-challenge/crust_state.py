"""What a block changes besides its transactions, and the hash of the bank after it, for the epoch of the Fang window.

Ported by hand from the rules of Agave 4.5.1 (solana-runtime: ``bank.rs``, ``block_component_processor/vote_reward.rs``,
``bank/fee_distribution.rs``, ``epoch_stakes.rs``, ``serde_snapshot.rs``). It covers blocks inside one epoch with the
features of that epoch, and stops at anything else.
"""
from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import io
import struct
import tarfile

import blake3
import zstandard

from crust_corpus import Refused, sha
from crust_sdk.app import address, address_bytes
from research.cv14.m1.bank import Account
from research.cv16.invoke import derive

SYSTEM = "11111111111111111111111111111111"
VOTE = "Vote111111111111111111111111111111111111111"
FEATURE = "Feature111111111111111111111111111111111111"
CLOCK = "SysvarC1ock11111111111111111111111111111111"
SLOT_HASHES = "SysvarS1otHashes111111111111111111111111111"
SLOT_HISTORY = "SysvarS1otHistory11111111111111111111111111"
RECENT = "SysvarRecentB1ockHashes11111111111111111111"
NANOSECONDS = "GaGQ2vyb3xuUwjKiq9tQQWoqhzWYh7LbiLXvqG2sUzzG"
ALPENGLOW = "A1pengvuM6JEcyNuTnMqepBKhwHE3N6PmUrdATGawhJS"
COLLECTOR = "3HcSrCTGXTUnrTueHi4DAwNuMxZSsm5xui2Ax3mgxHqf"         #: custom_commission_collector
SHARING = "BSJU9mabq6RAZb9cYsunqts1LfZ4Fp9GDAZxFWwevumX"            #: block_revenue_sharing
SLOT_TIMES = {"iBRL5Ru": 350, "iBRLL3k": 300, "iBRLMc8": 250, "iBRLjhJ": 200}
REWARD_DISTANCE, FEE = 8, 5000
LANES = 1024
EVEN = int.from_bytes(b"\xff\xff\0\0" * (LANES // 2), "little")


class Bytes:
    """A place in a file that is read from front to back."""

    def __init__(self, raw, at=0):
        self.raw, self.at = raw, at

    def take(self, size):
        if size > len(self.raw) - self.at:
            raise Refused("a value that ends too early")
        self.at += size
        return self.raw[self.at - size:self.at]

    def read(self, form):
        found = struct.unpack("<" + form, self.take(struct.calcsize("<" + form)))
        return found[0] if len(found) == 1 else found

    def option(self, read):
        tag = self.read("B")
        if tag > 1:
            raise Refused("an option that is neither there nor not")
        return read() if tag else None

    def key(self):
        return self.take(32)

    def end(self):
        if self.at != len(self.raw):
            raise Refused("bytes after the last value")


# ---- the bank in the snapshot

@dataclass(frozen=True)
class Parent:
    """The bank before the first block."""
    slot: int
    hash: bytes
    parent_hash: bytes
    signatures: int
    blockhashes: tuple                  #: the newest first
    lattice: bytes
    epoch: int
    stakes: dict                        #: vote account -> (stake, Account), at the start of the epoch
    epoch_slots: int
    epoch_offset: int
    price: int                          #: of a signature, as the list of recent blockhashes shows it
    target_price: int
    target_signatures: int


def _account(r):
    lamports, size = r.read("QQ")
    data, owner, executable, _ = r.take(size), r.key(), r.read("B"), r.read("Q")
    return Account(lamports, data, address(owner), bool(executable))


def bank_file(archive):
    """The one file of a snapshot that describes the bank."""
    with open(archive, "rb") as f:
        raw = zstandard.ZstdDecompressor().stream_reader(f).read()
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar:
            folder, *rest = member.name.strip("./").split("/")
            if folder == "snapshots" and len(rest) == 2 and rest[0] == rest[1] and rest[0].isdigit():
                return tar.extractfile(member).read()
    raise Refused("a snapshot without a bank")


def parent(raw, checksum):
    """The bank in ``raw``. ``checksum`` is that of the lattice hash, which the name of a snapshot has to state."""
    r = Bytes(raw)
    last, newest = r.read("Q"), r.option(r.key)
    hashes, prices = {}, {}
    for _ in range(r.read("Q")):
        value = r.key()
        fee, index, _ = r.read("QQQ")
        hashes[index] = value
        prices[index] = fee
    r.read("Q")
    r.take(16 * r.read("Q"))                                # ancestors
    own, before, _ = r.key(), r.key(), r.read("Q")
    forks = [r.read("QQ") for _ in range(r.read("Q"))]
    _, _, signatures, _, _ = r.read("QQQQQ")
    r.option(lambda: r.read("Q"))
    r.read("Q"), r.take(16), r.read("q"), r.read("d"), r.read("Q")
    slot, _, _ = r.read("QQQ")
    r.key()
    r.read("QQ")
    target_price, target_signatures, *_ = r.read("QQQQB")
    r.read("Q")
    schedule = "QQBQQ"
    r.read("Q" + schedule + "d" + "QdB")                    # the old collector of rent
    epoch_slots, offset, warmup, normal_epoch, normal_slot = r.read(schedule)
    r.read("6d")
    for _ in range(r.read("Q")):                            # the stakes of this moment, which snapshots leave empty now
        r.key(), r.read("Q"), _account(r)
    r.take(64 * r.read("Q"))
    r.read("QQ")
    r.take(32 * r.read("Q"))
    for size in (32, 32, 40):                               # the unused accounts
        r.take(size * r.read("Q"))
    r.take(8 * r.read("Q"))
    r.read("B")
    for _ in range(r.read("Q")):                            # where the accounts lie
        r.read("Q")
        r.take(16 * r.read("Q"))
    r.read("QQ"), r.take(64 + 40), r.take(8 * r.read("Q")), r.take(40 * r.read("Q"))
    price = r.read("Q")
    r.option(lambda: r.take(8 + 32 + 8 + 32 + 8))
    r.option(r.key)
    epoch = normal_epoch + (slot - normal_slot) // epoch_slots
    found = None
    for _ in range(r.read("Q")):
        number, kind = r.read("QI")
        if kind:
            raise Refused("stakes of another version")
        voters = {}
        for _ in range(r.read("Q")):
            key, stake = address(r.key()), r.read("Q")
            voters[key] = stake, _account(r)
        if r.read("Q"):
            raise Refused("stakes with delegations")
        r.read("QQ")
        r.take(32 * r.read("Q"))
        total = r.read("Q")
        for _ in range(r.read("Q")):
            r.key(), r.take(32 * r.read("Q")), r.read("Q")
        r.take(64 * r.read("Q"))
        if total != sum(stake for stake, _ in voters.values()):
            raise Refused("stakes with another sum")
        if number == epoch:
            found = voters
    lattice = r.option(lambda: r.take(2 * LANES))
    r.option(r.key)
    r.end()
    if found is None or lattice is None or hashes.get(last) != newest or warmup or prices[last] != price:
        raise Refused("a bank without its stakes, its lattice hash or its last blockhash")
    if any(at == slot for at, _ in forks):
        raise Refused("a hard fork")
    if address(blake3.blake3(lattice).digest()) != checksum:
        raise Refused("a lattice hash with another checksum")
    if bank_hash(before, signatures, newest, lattice) != own:
        raise Refused("a bank that does not have its own hash")
    order = tuple(hashes[n] for n in sorted(hashes, reverse=True))
    return Parent(slot, own, before, signatures, order, lattice, epoch, found, epoch_slots, normal_slot + (epoch - normal_epoch) * epoch_slots,
                  price, target_price, target_signatures)


def next_price(price, target, target_signatures, signatures):
    """What the list of recent blockhashes says that a signature costs, after a block with so many. The fee itself has long been fixed at 5000."""
    if not target_signatures:
        return target
    least, most = max(1, target // 2), 10 * target
    wanted = min(most, max(least, target * min(signatures, 2**32 - 1) // target_signatures))
    if wanted == price:
        return price
    step = max(1, target // 20)
    return min(most, max(least, price + (step if wanted > price else -step)))


# ---- hashes

def bank_hash(before, signatures, blockhash, lattice):
    return sha(sha(before, struct.pack("<Q", signatures), blockhash), lattice)


def reward_account():
    for bump in range(255, 0, -1):
        found = derive((b"vote_reward_account", bytes([bump])), address_bytes(ALPENGLOW))
        if found:
            return address(found)


class Lattice:
    """A sum of account hashes: 1024 numbers of 16 bits, each with its own overflow."""

    def __init__(self):
        self.sums, self.count = [0, 0, 0, 0], 0             # new and old, each with its even and its odd numbers in lanes of 32 bits

    def _add(self, key, account, at):
        if account is None or not account.lamports:
            return
        value = int.from_bytes(blake3.blake3(b"".join((
            struct.pack("<Q", account.lamports), account.data, bytes([account.executable]), address_bytes(account.owner),
            address_bytes(key)))).digest(length=2 * LANES), "little")
        self.sums[at] += value & EVEN
        self.sums[at + 1] += value >> 16 & EVEN

    def change(self, key, old, new):
        if old != new:
            self.count += 1
            if self.count > 0xffff:
                raise Refused("more accounts than a lane can count")
            self._add(key, new, 0)
            self._add(key, old, 2)

    def packed(self):
        new, odd_new, old, odd_old = (struct.unpack(f"<{LANES // 2}I", s.to_bytes(2 * LANES, "little")) for s in self.sums)
        return struct.pack(f"<{LANES}H", *(x & 0xffff for a, b, c, d in zip(new, odd_new, old, odd_old) for x in (a - c, b - d)))


def add(*sums):
    lanes = [struct.unpack(f"<{LANES}H", s) for s in sums]
    return struct.pack(f"<{LANES}H", *(sum(x) & 0xffff for x in zip(*lanes)))


# ---- the header and the footer

def _marker(raw, kind):
    r = Bytes(raw)
    zero, version, found, size, inner = r.read("QHBHB")
    if (zero, version, found, inner) != (0, 1, kind, 1) or size != len(raw) - 13:
        raise Refused("a marker of another kind")
    return r


def header(raw):
    r = _marker(raw, 1)
    found = r.read("Q"), r.key()
    r.end()
    return found


def _short(r):
    value = r.read("B")
    if value & 128:
        more = r.read("B")
        value = value & 127 | more << 7
        if more & 128 or not more:
            raise Refused("a length of more than two bytes")
    return value


def signers(raw, count):
    """The ranks in a bitmap of version 0, one bit for each validator."""
    if len(raw) < 3 or raw[0]:
        raise Refused("a bitmap of another version")
    bits = struct.unpack_from("<H", raw, 1)[0]
    field = int.from_bytes(raw[3:], "little")
    if bits > count or len(raw) != 3 + -(-bits // 8) or field >> bits:
        raise Refused("a bitmap of another length")
    return [n for n in range(bits) if field >> n & 1]


@dataclass(frozen=True)
class Footer:
    bank_hash: bytes
    time: int
    final: tuple | None                 #: slot, block, (signature, bitmap) of finalization and, unless it was fast, of notarization
    skip: tuple | None                  #: slot, signature, bitmap
    notar: tuple | None                 #: slot, block, signature, bitmap


def footer(raw):
    r = _marker(raw, 0)
    own, time = r.key(), r.read("Q")
    r.take(r.read("B"))
    def aggregate():
        return r.take(96), r.take(r.read("H"))
    def final():
        return r.read("Q"), r.key(), aggregate(), r.option(aggregate)
    def skip():
        return r.read("Q"), r.take(96), r.take(_short(r))
    def notar():
        return r.read("Q"), r.key(), r.take(96), r.take(_short(r))
    found = Footer(own, time, r.option(final), r.option(skip), r.option(notar))
    r.end()
    return found


def signed(foot, order, shreds):
    """What the certificates of a footer say, as (keys, message, signature). ``shreds`` is the version of the cluster, which every vote names."""
    def block(slot, key):
        return struct.pack("<BQ", 1, slot) + key + struct.pack("<H", shreds)
    def of(slot, kind):
        return struct.pack("<BQH", kind, slot, shreds)
    found = []
    if foot.final:
        slot, key, first, second = foot.final
        found += [(of(slot, 2), *first), (block(slot, key), *second)] if second else [(block(slot, key), *first)]
    if foot.skip:
        found.append((of(foot.skip[0], 3), *foot.skip[1:]))
    if foot.notar:
        found.append((block(*foot.notar[:2]), *foot.notar[2:]))
    return [(tuple(order[n][2] for n in signers(bits, len(order))), message, signature) for message, signature, bits in found]


# ---- vote accounts

@dataclass
class Vote:
    """A vote account of version 4."""
    fixed: bytes                        #: node, withdrawer, the two collectors, commissions and what waits for the delegators
    bls: bytes | None
    votes: list
    root: int | None
    voters: bytes
    credits: list
    last: tuple
    size: int

    node = property(lambda v: v.fixed[:32])
    collector = property(lambda v: v.fixed[96:128])


def vote(data):
    """The state in ``data``, or nothing if it is not one of version 4."""
    if data[:4] != b"\3\0\0\0":
        return None
    r = Bytes(data, 4)
    fixed, bls = r.take(140), r.option(lambda: r.take(48))
    votes = [r.read("BQI") for _ in range(r.read("Q"))]
    root = r.option(lambda: r.read("Q"))
    count = r.read("Q")
    voters = r.take(40 * count)
    credits = [r.read("QQQ") for _ in range(r.read("Q"))]
    return Vote(fixed, bls, votes, root, voters, credits, r.read("Qq"), len(data))


def vote_data(v):
    raw = b"".join((
        b"\3\0\0\0", v.fixed, b"\1" + v.bls if v.bls else b"\0", struct.pack("<Q", len(v.votes)), *(struct.pack("<BQI", *x) for x in v.votes),
        b"\0" if v.root is None else b"\1" + struct.pack("<Q", v.root), struct.pack("<Q", len(v.voters) // 40), v.voters,
        struct.pack("<Q", len(v.credits)), *(struct.pack("<QQQ", *x) for x in v.credits), struct.pack("<Qq", *v.last)))
    if len(raw) > v.size:
        raise Refused("a vote account without room")
    return raw + bytes(v.size - len(raw))


def ranks(stakes):
    """The voters of an epoch in the order in which the certificates count them: (vote account, stake, BLS key)."""
    found = [(key, stake, state) for key, (stake, account) in stakes.items()
             if stake and (state := vote(account.data)) and state.bls]
    keys, nodes = Counter(s.bls for _, _, s in found), Counter(s.node for _, _, s in found)
    found = [x for x in found if keys[x[2].bls] == 1 and nodes[x[2].node] == 1]
    return [(key, stake, s.bls) for key, stake, s in sorted(found, key=lambda x: (-x[1], x[2].bls))]


def voted(v, slot, seconds):
    newest = max(slot, v.votes[-1][1] if v.votes else 0, v.root or 0)
    v.votes = [(0, newest, 1)]
    if seconds > v.last[1]:
        v.last = slot, seconds


def credit(v, epoch, amount):
    if not amount:
        return
    if v.credits and v.credits[-1][0] == epoch:
        _, final, first = v.credits[-1]
        v.credits[-1] = epoch, min(final + amount, 2**64 - 1), first
    elif not v.credits:
        v.credits.append((epoch, amount, 0))
    else:                               # reached only in the first block of an epoch, or by a voter that was away
        last, final, first = v.credits[-1]
        if last == 2**64 - 1:
            first = final = v.credits[-2][1] if len(v.credits) > 1 else 0
            v.credits.append((epoch, final + amount, first))
        elif final == first:
            v.credits[-1] = epoch, final + amount, first
        else:
            v.credits.append((epoch, final + amount, final))
        del v.credits[:-64]


# ---- a block

class Chain:
    """Everything of the bank that is not a trade. ``state`` holds the accounts, and ``start`` and ``finish`` change them."""

    def __init__(self, state, before):
        self.state, self.epoch, self.stakes = state, before.epoch, before.stakes
        self.slot, self.hash, self.lattice, self.blockhash = before.slot, before.hash, before.lattice, before.blockhashes[0]
        self.last_slot = before.epoch_offset + before.epoch_slots
        self.ranks = ranks(before.stakes)
        self.total = sum(stake for stake, _ in before.stakes.values())
        self.price, self.signatures, self.targets = before.price, before.signatures, (before.target_price, before.target_signatures)
        self.written = None
        active = {k: struct.unpack_from("<Q", a.data, 1)[0] for k, a in state.items() if a.owner == FEATURE and a.data[:1] == b"\1"}
        for key, wanted in ((ALPENGLOW, True), (COLLECTOR, True), (SHARING, False)):
            if (key in active) != wanted:
                raise Refused(f"the feature {key} is not as this replay knows it")
        first = before.epoch_offset
        times = [ms for name, ms in SLOT_TIMES.items() for k, at in active.items() if k.startswith(name) and at < first]
        self.slot_time = min(times, default=400) * 1_000_000
        self.reward, self.reward_slots = self._reward(state)
        recent = state[RECENT].data
        count = struct.unpack_from("<Q", recent)[0]
        if tuple(recent[8 + 40 * n:40 + 40 * n] for n in range(count)) != before.blockhashes[:count]:
            raise Refused("another list of recent blockhashes")

    def _reward(self, state):
        account = state.get(reward_account())
        if account is None:
            raise Refused("no account with the reward of this epoch")
        reward, slots, epoch = struct.unpack_from("<QQQ", account.data)
        if epoch != self.epoch:
            raise Refused("the reward of another epoch")
        return reward, slots

    def _write(self, key, new):
        self.written.setdefault(key, self.state.get(key))
        self.state[key] = new

    def _data(self, key, data):
        self._write(key, replace(self.state[key], data=bytes(data)))

    def finish(self, slot, tick, foot, leader, signatures, changes):
        """The hash of the bank after ``slot``. ``changes`` is the sum over the accounts that the trades changed."""
        if not self.slot < slot < self.last_slot:
            raise Refused("a slot of another epoch, or one out of order")
        self.written = {}
        data = bytearray(self.state[SLOT_HASHES].data)      # the parent, the newest first
        count = struct.unpack_from("<Q", data)[0]
        if count != 512:
            raise Refused("a shorter list of slots")
        data[8:] = struct.pack("<Q", self.slot) + self.hash + data[8:-40]
        self._data(SLOT_HASHES, data)

        recent = self.state[RECENT].data
        if struct.unpack_from("<Q", recent)[0] != 150:
            raise Refused("a shorter list of blockhashes")
        self.price, self.signatures = next_price(self.price, *self.targets, self.signatures), signatures
        self._data(RECENT, recent[:8] + tick + struct.pack("<Q", self.price) + recent[8:-40])

        before = struct.unpack("<q", self.state[NANOSECONDS].data)[0]
        if not before < foot.time <= before + 2 * self.slot_time * (slot - self.slot):
            raise Refused("a time of the block that is not possible")
        clock = self.state[CLOCK].data
        self._data(CLOCK, struct.pack("<Q", slot) + clock[8:32] + struct.pack("<q", foot.time // 10**9))
        self._data(NANOSECONDS, struct.pack("<q", foot.time))

        self._votes(slot, foot, leader)
        self._fees(leader, signatures)
        self._history(slot)

        total = Lattice()
        for key, old in self.written.items():
            total.change(key, old, self.state[key])
        self.lattice = add(self.lattice, changes, total.packed())
        self.hash = bank_hash(self.hash, signatures, tick, self.lattice)
        self.slot, self.blockhash = slot, tick
        return self.hash

    def _of(self, raw):
        return {self.ranks[n][0] for n in signers(raw, len(self.ranks))}

    def _votes(self, slot, foot, leader):
        stake = {key: s for key, s, _ in self.ranks}
        total = sum(stake.values())
        final, final_slot = set(), None
        if foot.final:
            final_slot, _, (_, first), second = foot.final
            final = self._of(first)
            sets = [final]
            if second:
                sets.append(self._of(second[1]))
            for s in sets:
                if 100 * sum(stake[k] for k in s) < (60 if second else 80) * total:
                    raise Refused("a certificate with too few votes")
            final = set().union(*sets)
            if not final_slot < slot:
                raise Refused("a certificate for a later slot")
        rewarded = set()
        for cert in (foot.skip, foot.notar):
            if cert:
                if cert[0] != slot - REWARD_DISTANCE:
                    raise Refused("a reward for another slot")
                rewarded |= self._of(cert[-1])
        def second(at):                                     # the slots after ``at``, up to this one and with it
            return (foot.time - (slot - at) * self.slot_time) // 10**9
        changed, for_leader = {}, 0
        for key in rewarded | final:
            v = self._vote(key)
            if v is None:
                continue
            if key in rewarded:
                voted(v, slot - REWARD_DISTANCE, second(slot - REWARD_DISTANCE))
                whole = self.reward * self.stakes[key][0] // (self.reward_slots * self.total)
                credit(v, self.epoch, whole // 2)
                for_leader += whole - whole // 2
            if key in final:
                v.root = max(final_slot, v.root or 0)
                voted(v, final_slot, second(final_slot))
            changed[key] = v
        if for_leader and (v := changed.get(leader) or self._vote(leader)):
            credit(v, self.epoch, for_leader)
            changed[leader] = v
        for key, v in changed.items():
            self._data(key, vote_data(v))

    def _vote(self, key):
        account = self.state.get(key)
        return vote(account.data) if account and account.owner == VOTE else None

    def _fees(self, leader, signatures):
        """Half of the fees is gone, the other half goes to the account that the leader named before this epoch:
        a wallet, or its own vote account."""
        key = address(vote(self.stakes[leader][1].data).collector)
        account = self.state.get(key)
        if account is None or key != leader and (account.owner != SYSTEM or account.data):
            raise Refused("fees for an account that cannot take them")
        self._write(key, replace(account, lamports=account.lamports + signatures * FEE // 2))

    def _history(self, slot):
        data = bytearray(self.state[SLOT_HISTORY].data)
        tag, blocks = struct.unpack_from("<BQ", data)
        bits, following = struct.unpack_from("<QQ", data, 9 + 8 * blocks)
        if (tag, blocks, bits) != (1, 1 << 14, 1 << 20) or slot < following or slot - following >= bits:
            raise Refused("another history of slots")
        for n in range(following, slot + 1):
            at, bit = 9 + (n % bits >> 3), 1 << (n & 7)
            data[at] = data[at] | bit if n == slot else data[at] & ~bit
        struct.pack_into("<Q", data, 17 + 8 * blocks, slot + 1)
        self._data(SLOT_HISTORY, data)
