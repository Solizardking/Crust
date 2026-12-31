"""What the two-source gate should do, written from the declared account types and not from the gate (which this file never imports).

``expected`` is the answer for a whole call. All fixtures here are made up. ``mainnet.json`` holds the real accounts.
"""
from dataclasses import dataclass, replace
import hashlib
import struct

PYTH = ("7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ")               # account, program that owns it
CHAINLINK = ("CH31Xns5z3M1cTAbKW34jcxPPciazARpijcHj9rxtemt", "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny")
FEED = "ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d"
RECORD_TAG = b"CRUSTM30"
MAX_AGE, FLOOR, CEILING, CONFIDENCE_BPS, APART_BPS = 30, 100, 10**12, 50, 100
PYTH_KNOWS_CONFIDENCE = 1                                 # bit 0: Pyth, bit 1: Chainlink, which never states one

PYTH_FIELDS = (("discriminator", "8s"), ("write_authority", "32s"), ("variant", "B"), ("feed_id", "32s"), ("price", "q"), ("conf", "Q"), ("exponent", "i"),
               ("publish_time", "q"), ("prev_publish_time", "q"), ("ema_price", "q"), ("ema_conf", "Q"), ("posted_slot", "Q"), ("unused", "B"))
# Transmissions of the Chainlink store program: a header of 192 bytes after the discriminator, then one report of 48.
CHAINLINK_FIELDS = (("discriminator", "8s"), ("version", "B"), ("state", "B"), ("owner", "32s"), ("proposed_owner", "32s"), ("writer", "32s"), ("description", "32s"),
                    ("decimals", "B"), ("flagging_threshold", "I"), ("latest_round", "I"), ("granularity", "B"), ("live_length", "I"), ("live_cursor", "I"),
                    ("historical_cursor", "I"), ("header_rest", "40s"), ("slot", "Q"), ("timestamp", "I"), ("padding", "I"), ("answer", "16s"), ("report_rest", "16s"))
DISCRIMINATORS = hashlib.sha256(b"account:PriceUpdateV2").digest()[:8], hashlib.sha256(b"account:Transmissions").digest()[:8]


def layout(fields):
    """{field: (offset, width)}, packed one after another."""
    at, out = 0, {}
    for name, kind in fields:
        out[name] = (at, struct.calcsize("<" + kind))
        at += out[name][1]
    return out


def size(fields):
    return sum(width for _, width in layout(fields).values())


def write(fields, values):
    return b"".join(struct.pack("<" + kind, values[name]) for name, kind in fields)


def read(fields, data):
    return {name: struct.unpack_from("<" + dict(fields)[name], data, at)[0] for name, (at, _) in layout(fields).items()}


def pyth(**changes):
    return write(PYTH_FIELDS, {"discriminator": DISCRIMINATORS[0], "write_authority": bytes(range(32)), "variant": 1, "feed_id": bytes.fromhex(FEED), "price": 7_500_000_000,
                               "conf": 3_000_000, "exponent": -8, "publish_time": 1_800_000_000, "prev_publish_time": 1_799_999_999, "ema_price": 7_400_000_000,
                               "ema_conf": 4_000_000, "posted_slot": 400_000_000, "unused": 0, **changes})


def chainlink(answer=7_510_000_000, **changes):
    return write(CHAINLINK_FIELDS, {"discriminator": DISCRIMINATORS[1], "version": 2, "state": 1, "owner": bytes(range(32)), "proposed_owner": bytes(32), "writer": bytes(range(1, 33)),
                                    "description": b"SOL / USD".ljust(32, b"\0"), "decimals": 8, "flagging_threshold": 0, "latest_round": 29_000_000, "granularity": 1, "live_length": 1,
                                    "live_cursor": 0, "historical_cursor": 0, "header_rest": bytes(40), "slot": 400_000_000, "timestamp": 1_800_000_003, "padding": 0,
                                    "answer": answer.to_bytes(16, "little", signed=True), "report_rest": bytes(16), **changes})


@dataclass(frozen=True)
class Call:
    """One call of the gate, as the runtime would describe it."""
    pyth: bytes = pyth()
    chainlink: bytes = chainlink()
    now: int = 1_800_000_010
    halted: int = 0
    last_pyth: int = 1_799_999_999
    last_chainlink: int = 1_799_999_990
    keys: tuple = (PYTH[0], CHAINLINK[0])
    owners: tuple = (PYTH[1], CHAINLINK[1])
    writable: tuple = (False, False, False)
    executable: tuple = (False, False)
    record: bytes | None = None                      # None: the usual record
    record_owned: bool = True
    accounts: str = "pyth, chainlink, record"
    instruction: bytes = b""

    def record_bytes(self):
        return RECORD_TAG + struct.pack("<QQQ", self.halted, self.last_pyth, self.last_chainlink) if self.record is None else self.record


def one_source(base, last, now, observed, price):
    """The rules that both sources share, as (code, refused). ``base`` is 7100 for Pyth and 7200 for Chainlink."""
    return ((base + 6, observed == 0), (base + 7, observed > now), (base + 8, now - observed > MAX_AGE), (base + 9, observed <= last),
            (base + 10, price < FLOOR), (base + 11, price > CEILING))


def expected(call):
    """(error code or 0, return data or None)."""
    record = call.record_bytes()
    if (call.accounts != "pyth, chainlink, record" or call.instruction or call.keys != (PYTH[0], CHAINLINK[0]) or call.owners != (PYTH[1], CHAINLINK[1]) or any(call.writable)
            or any(call.executable) or not call.record_owned or len(record) != 32 or record[:8] != RECORD_TAG or len(call.pyth) != size(PYTH_FIELDS) or len(call.chainlink) != size(CHAINLINK_FIELDS)):
        return 1, None
    a, b = read(PYTH_FIELDS, call.pyth), read(CHAINLINK_FIELDS, call.chainlink)
    answer = int.from_bytes(b["answer"], "little", signed=True)
    if ((a["discriminator"], b["discriminator"]) != DISCRIMINATORS or a["variant"] != 1 or a["feed_id"].hex() != FEED or a["exponent"] != -8 or a["unused"]
            or (b["version"], b["state"], b["decimals"], b["live_length"]) != (2, 1, 8, 1)
            or a["price"] < 0 or a["publish_time"] < 0 or call.now < 0 or not 0 <= answer < 2**63):
        return 1, None
    halted, last_a, last_b = struct.unpack("<QQQ", record[8:])
    low, high = sorted((a["price"], answer))
    for code, refused in ((7020, halted != 0), *one_source(7100, last_a, call.now, a["publish_time"], a["price"]),
                          (7112, a["conf"] > CEILING), (7113, a["conf"] * 10_000 > a["price"] * CONFIDENCE_BPS),
                          *one_source(7200, last_b, call.now, b["timestamp"], answer), (7023, (high - low) * 10_000 > low * APART_BPS)):
        if refused:
            return code, None
    return 0, struct.pack("<QQQQ", (a["price"] + answer) // 2 // 100, a["publish_time"], b["timestamp"], PYTH_KNOWS_CONFIDENCE)


def cases():
    """(name, call) for each rule, on both sides of every bound."""
    base, t = Call(), 1_800_000_000
    yield "accepted", base
    for name, make, field, last in (("pyth", pyth, "publish_time", "last_pyth"), ("chainlink", chainlink, "timestamp", "last_chainlink")):
        for age in (-1, 0, 1, 29, 30, 31):
            yield f"{name}: age {age}", replace(base, now=t, **{name: make(**{field: t - age}), "pyth" if name == "chainlink" else "chainlink": (chainlink(timestamp=t) if name == "pyth" else pyth(publish_time=t))})
        yield f"{name}: time 0", replace(base, **{name: make(**{field: 0})})
        for title, at in (("the same report again", 0), ("a report older than the last one", 1), ("the report after the last one", -1)):
            yield f"{name}: {title}", replace(base, **{last: (t if name == "pyth" else t + 3) + at})
        yield f"{name}: last time at its highest", replace(base, **{last: 2**64 - 1})
        yield f"{name}: another discriminator", replace(base, **{name: make(discriminator=bytes(8))})
        good, other = getattr(base, name), "4vJ9JU1bJJE96FWSJKvHsmmFADCg4gpZQff4P3bkLKi"
        for change in (-1, 1):
            yield f"{name}: {len(good) + change} bytes", replace(base, **{name: good.ljust(len(good) + change, b"\0")[:len(good) + change]})
        yield f"{name}: empty", replace(base, **{name: b""})
        spot = name == "chainlink"
        swap = lambda pair, value: tuple(value if i == spot else old for i, old in enumerate(pair))
        yield f"{name}: another address", replace(base, keys=swap(base.keys, other))
        yield f"{name}: another owner", replace(base, owners=swap(base.owners, other))
        yield f"{name}: owned by the other source's program", replace(base, owners=swap(base.owners, base.owners[not spot]))
        yield f"{name}: writable", replace(base, writable=(not spot, spot, False))
        yield f"{name}: executable", replace(base, executable=(not spot, spot))
    for title, price in (("0", 0), ("-1", -1), ("lowest", -2**63), ("99", 99), ("above the ceiling", CEILING + 1), ("highest", 2**63 - 1)):
        yield f"pyth: price {title}", replace(base, pyth=pyth(price=price, conf=0))
        yield f"chainlink: price {title}", replace(base, chainlink=chainlink(price))
    yield "chainlink: price above 64 bits", replace(base, chainlink=chainlink(2**64 + 7_510_000_000))
    yield "chainlink: price at 2^63", replace(base, chainlink=chainlink(2**63))
    yield "chainlink: price lowest of 128 bits", replace(base, chainlink=chainlink(-2**127))
    for title, value in (("-1", -1), ("lowest", -2**63), ("highest", 2**63 - 1)):
        yield f"pyth: time {title}", replace(base, pyth=pyth(publish_time=value))
    for title, change in (("exponent -7", {"exponent": -7}), ("exponent 8", {"exponent": 8}), ("another feed", {"feed_id": bytes.fromhex(FEED)[:-1] + b"\0"}),
                          ("Partial", {"variant": 0}), ("variant 2", {"variant": 2}), ("unused byte set", {"unused": 1}),
                          ("confidence at 50 bps", {"conf": 37_500_000}), ("confidence over 50 bps", {"conf": 37_500_001}), ("confidence above the ceiling", {"conf": CEILING + 1}),
                          ("confidence that wraps when multiplied", {"conf": 2**64 // 10_000 + 1}), ("confidence highest", {"conf": 2**64 - 1}),
                          ("other fields may hold anything", {"write_authority": bytes(32), "prev_publish_time": -5, "ema_price": -1, "ema_conf": 2**64 - 1, "posted_slot": 2**64 - 1})):
        yield f"pyth: {title}", replace(base, pyth=pyth(**change))
    for title, change in (("version 1", {"version": 1}), ("state 0", {"state": 0}), ("8 decimals only: 6", {"decimals": 6}), ("8 decimals only: 9", {"decimals": 9}),
                          ("no live report", {"live_length": 0}), ("several live reports", {"live_length": 2}), ("live length over 8 bits", {"live_length": 257}), ("time highest", {"timestamp": 2**32 - 1}),
                          ("other fields may hold anything", {"owner": bytes(32), "writer": bytes(32), "description": b"\xff" * 32, "latest_round": 2**32 - 1, "slot": 2**64 - 1, "padding": 2**32 - 1, "report_rest": b"\xff" * 16})):
        yield f"chainlink: {title}", replace(base, chainlink=chainlink(**change))
    for title, a, b in (("1.00% apart, Pyth lower", 10_000_000_000, 10_100_000_000), ("just over 1.00%, Pyth lower", 10_000_000_000, 10_100_000_001),
                        ("1.00% apart, Pyth higher", 10_100_000_000, 10_000_000_000), ("just over 1.00%, Pyth higher", 10_100_000_001, 10_000_000_000),
                        ("the same", 10**10, 10**10), ("both at the floor", 100, 100), ("101 and 100", 101, 100), ("102 and 100", 102, 100), ("both at the ceiling", CEILING, CEILING),
                        ("an odd sum", 10_000_000_100, 10_000_000_099)):
        yield f"prices: {title}", replace(base, pyth=pyth(price=a, conf=0), chainlink=chainlink(b))
    yield "halted by one", replace(base, halted=1)
    yield "halted by the highest value", replace(base, halted=2**64 - 1)
    yield "record writable", replace(base, writable=(False, False, True))
    yield "record not owned by the gate", replace(base, record_owned=False)
    for title, record in (("another tag", b"CRUSTM22" + bytes(24)), ("empty", b""), ("one byte short", RECORD_TAG + bytes(23)), ("one byte long", RECORD_TAG + bytes(25)), ("new and all zero", bytes(32))):
        yield f"record {title}", replace(base, record=record)
    yield "an empty history", replace(base, last_pyth=0, last_chainlink=0)
    for accounts in ("", "pyth", "pyth, chainlink", "chainlink, pyth, record", "pyth, pyth, record", "chainlink, chainlink, record", "pyth, chainlink, chainlink", "pyth, chainlink, record, record"):
        yield f"accounts: {accounts or 'none'}", replace(base, accounts=accounts)
    yield "instruction data that names a time", replace(base, instruction=struct.pack("<Q", 1_800_000_010))
    yield "clock before 1970", replace(base, now=-1)
    yield "clock at 0", replace(base, now=0)


def random_calls(rng, count):
    """Mostly acceptable calls with a few fields changed, so that every rule is reached often."""
    edge = lambda *near: rng.choice([n + d for n in near for d in (-1, 0, 1)])
    for _ in range(count):
        price = rng.choice([rng.randint(100, CEILING), rng.randint(100, 10_000), edge(100, CEILING), rng.randint(0, 2**63 - 1)])
        other = max(0, min(2**63 - 1, rng.choice([price, price + rng.randint(-price // 150, price // 150), price * 101 // 100 + rng.randint(-2, 2), price * 100 // 101 + rng.randint(-2, 2), edge(100, CEILING)])))
        now = rng.randint(100, 2**32 - 10**6)
        seen = [now - rng.choice([rng.randint(0, 30), rng.randint(0, 30), rng.randint(0, 30), edge(0, 30), rng.randint(0, 99)]) for _ in range(2)]
        last = [max(0, at - rng.choice([rng.randint(1, 10**6), rng.randint(1, 60), edge(0)])) for at in seen]
        a = bytearray(pyth(price=price, publish_time=seen[0], posted_slot=rng.getrandbits(56), write_authority=rng.randbytes(32),
                           conf=min(2**64 - 1, max(0, rng.choice([price * 50 // 10_000 + rng.randint(-2, 2), rng.randint(0, price // 200), rng.randint(0, price // 200)])))))
        b = bytearray(chainlink(other, timestamp=max(0, seen[1]), slot=rng.getrandbits(60), writer=rng.randbytes(32)))
        for data in (a, b):
            if rng.random() < .08:
                data[rng.randrange(len(data))] ^= 1 << rng.randrange(8)
        yield Call(bytes(a), bytes(b), now, halted=rng.random() < .03, last_pyth=last[0], last_chainlink=last[1])
