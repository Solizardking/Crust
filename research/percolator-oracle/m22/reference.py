"""What the gate should do, written from Pyth's declared types and not from the gate (which this file never imports).

``decode`` reads a price account, ``expected`` is the answer for a whole call. All fixtures here are made up.
"""
from dataclasses import dataclass, replace
import hashlib
import struct

ADDRESS = "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE"
RECEIVER = "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
FEED = "ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d"
ALLOCATED = 8 + 32 + 2 + 32 + 8 + 8 + 4 + 8 + 8 + 8 + 8 + 8        # PriceUpdateV2::LEN, sized for the longer Partial form
MESSAGE = (("feed_id", "32s"), ("price", "q"), ("conf", "Q"), ("exponent", "i"), ("publish_time", "q"),
           ("prev_publish_time", "q"), ("ema_price", "q"), ("ema_conf", "Q"), ("posted_slot", "Q"))
HEAD = (("discriminator", "8s"), ("write_authority", "32s"), ("variant", "B"))
PARTIAL, FULL = 0, 1
MAX_AGE, CEILING = 30, 10**12


def layout(variant):
    """{field: (offset, width)} in Borsh order. Partial carries one count byte, which moves every later field by one."""
    at, out = 0, {}
    for name, kind in (*HEAD, *((("num_signatures", "B"),) if variant == PARTIAL else ()), *MESSAGE):
        width = struct.calcsize("<" + kind)
        out[name] = (at, width)
        at += width
    return out


def encode(*, variant=FULL, signatures=5, fill=b"", size=ALLOCATED, **fields):
    values = {"discriminator": hashlib.sha256(b"account:PriceUpdateV2").digest()[:8], "write_authority": bytes(range(32)), "variant": variant,
              "num_signatures": signatures, "feed_id": bytes.fromhex(FEED), "price": 7_500_000_000, "conf": 3_000_000, "exponent": -8,
              "publish_time": 1_800_000_000, "prev_publish_time": 1_799_999_999, "ema_price": 7_400_000_000, "ema_conf": 4_000_000,
              "posted_slot": 400_000_000, **fields}
    kinds = dict((*HEAD, ("num_signatures", "B"), *MESSAGE))
    raw = b"".join(struct.pack("<" + kinds[name], values[name]) for name in layout(variant)) + fill
    return raw.ljust(size, b"\0")[:size]


def decode(data):
    """The fields of a Full account in its fixed allocation, or None. Partial is recognised and refused."""
    if len(data) != ALLOCATED or data[:8] != hashlib.sha256(b"account:PriceUpdateV2").digest()[:8] or data[40] != FULL:
        return None
    kinds, places = dict((*HEAD, *MESSAGE)), layout(FULL)
    end = max(at + width for at, width in places.values())
    if any(data[end:]):
        return None
    return {name: struct.unpack_from("<" + kinds[name], data, at)[0] for name, (at, _) in places.items()}


@dataclass(frozen=True)
class Call:
    """One call of the gate, as the runtime would describe it."""
    data: bytes = encode()
    now: int = 1_800_000_010
    last: int = 1_799_999_999
    key: str = ADDRESS
    owner: str = RECEIVER
    writable: bool = False
    executable: bool = False
    record: bytes | None = None                      # None: the usual record holding ``last``
    record_owned: bool = True
    record_writable: bool = False
    accounts: str = "source, record"
    instruction: bytes = b""

    def record_bytes(self):
        return b"CRUSTM22" + struct.pack("<Q", self.last) if self.record is None else self.record


def expected(call):
    """(error code or 0, return data or None)."""
    record, update = call.record_bytes(), decode(call.data)
    if (call.accounts != "source, record" or call.instruction or call.key != ADDRESS or call.owner != RECEIVER or call.writable or call.executable
            or not call.record_owned or call.record_writable or len(record) != 16 or record[:8] != b"CRUSTM22"
            or update is None or update["feed_id"].hex() != FEED or update["exponent"] != -8
            or update["price"] < 0 or update["publish_time"] < 0 or call.now < 0):
        return 1, None
    last, price, conf, observed = struct.unpack("<Q", record[8:])[0], update["price"], update["conf"], update["publish_time"]
    for code, refused in ((6002, observed == 0), (6003, observed > call.now), (6004, call.now - observed > MAX_AGE), (6005, price < 100),
                          (6006, price > CEILING), (6007, conf > CEILING), (6008, conf * 10_000 > price * 50), (6009, observed <= last)):
        if refused:
            return code, None
    return 0, struct.pack("<QQ", price // 100, observed)


def cases():
    """(name, call) for each rule, on both sides of every bound."""
    base, at = Call(), encode
    yield "accepted", base
    for age in (-1, 0, 1, 29, 30, 31):
        yield f"age {age}", replace(base, now=1_800_000_000 + age)
    for title, change in (("publish time 0", {"publish_time": 0}), ("publish time -1", {"publish_time": -1}), ("publish time lowest", {"publish_time": -2**63}),
                          ("price 0", {"price": 0, "conf": 0}), ("price -1", {"price": -1}), ("price lowest", {"price": -2**63}),
                          ("price 99", {"price": 99, "conf": 0}), ("price 100", {"price": 100, "conf": 0}), ("price 199 rounds down", {"price": 199, "conf": 0}),
                          ("price at the ceiling", {"price": CEILING}), ("price above the ceiling", {"price": CEILING + 1}), ("price highest", {"price": 2**63 - 1}),
                          ("confidence 0", {"conf": 0}), ("confidence at 50 bps", {"conf": 37_500_000}), ("confidence over 50 bps", {"conf": 37_500_001}),
                          ("confidence at the ceiling", {"conf": CEILING}), ("confidence above the ceiling", {"conf": CEILING + 1}),
                          ("confidence highest", {"conf": 2**64 - 1}), ("confidence that wraps when multiplied", {"conf": 2**64 // 10_000 + 1}),
                          ("exponent -7", {"exponent": -7}), ("exponent -9", {"exponent": -9}), ("exponent 8", {"exponent": 8}), ("exponent 0", {"exponent": 0}),
                          ("another feed", {"feed_id": bytes(32)}), ("another feed by its last byte", {"feed_id": bytes.fromhex(FEED)[:-1] + b"\0"}),
                          ("another discriminator", {"discriminator": hashlib.sha256(b"account:TwapUpdate").digest()[:8]}),
                          ("Partial with 5 signatures", {"variant": PARTIAL}), ("Partial with 1 signature", {"variant": PARTIAL, "signatures": 1}),
                          ("Partial with 255 signatures", {"variant": PARTIAL, "signatures": 255}),
                          ("other fields may hold anything", {"write_authority": bytes(32), "prev_publish_time": -5, "ema_price": -1, "ema_conf": 2**64 - 1, "posted_slot": 2**64 - 1})):
        yield title, replace(base, data=at(**change))
    good = at()
    for variant in (2, 255):
        yield f"variant {variant}", replace(base, data=good[:40] + bytes([variant]) + good[41:])
    yield "nonzero unused byte", replace(base, data=good[:133] + b"\1")
    for size in (0, 8, 40, 41, 132, 133, 135, 136, 200):
        yield f"{size} bytes", replace(base, data=good.ljust(size, b"\0")[:size])
    yield "another address", replace(base, key="4vJ9JU1bJJE96FWSJKvHsmmFADCg4gpZQff4P3bkLKi")
    yield "another owner", replace(base, owner="rec2HHDDnjLfj4kE7VyEtFA1HPGQLK33259532cRyHp")
    yield "price account writable", replace(base, writable=True)
    yield "price account executable", replace(base, executable=True)
    yield "record writable", replace(base, record_writable=True)
    yield "record not owned by the gate", replace(base, record_owned=False)
    for title, record in (("another tag", b"CRUSTM21" + bytes(8)), ("empty", b""), ("one byte short", b"CRUSTM22" + bytes(7)), ("one byte long", b"CRUSTM22" + bytes(9)),
                          ("new and all zero", bytes(16))):
        yield f"record {title}", replace(base, record=record)
    for title, last in (("the same update again", 1_800_000_000), ("an update older than the record", 1_800_000_001), ("the update after the record", 1_799_999_999),
                        ("an empty history", 0), ("a record at the highest time", 2**64 - 1)):
        yield title, replace(base, last=last)
    for accounts in ("", "source", "record, source", "source, source", "source, record, record"):
        yield f"accounts: {accounts or 'none'}", replace(base, accounts=accounts)
    yield "instruction data that names a time", replace(base, instruction=struct.pack("<Q", 1_800_000_010))
    yield "clock before 1970", replace(base, now=-1)
    yield "clock at 0", replace(base, now=0)


def random_calls(rng, count):
    """Mostly acceptable calls with a few fields changed, so that every rule is reached often."""
    edge = lambda *near: rng.choice([n + d for n in near for d in (-1, 0, 1)])
    for _ in range(count):
        price = rng.choice([rng.randint(100, CEILING), edge(100, CEILING), rng.randint(0, 2**63 - 1)])
        observed = rng.randint(1, 2**40)
        fields = {"price": price, "conf": min(2**64 - 1, max(0, rng.choice([price * 50 // 10_000 + rng.randint(-2, 2), rng.randint(0, price // 200), edge(CEILING)]))),
                  "publish_time": observed, "posted_slot": rng.getrandbits(56), "ema_price": rng.randint(-2**63, 2**63 - 1), "write_authority": rng.randbytes(32)}
        data = bytearray(encode(**fields))
        if rng.random() < .15:
            data[rng.randrange(len(data))] ^= 1 << rng.randrange(8)
        yield Call(data=bytes(data), now=observed + rng.choice([rng.randint(0, 30), edge(0, 30), rng.randint(-10**6, 10**6)]),
                   last=max(0, observed - rng.choice([rng.randint(1, 10**6), edge(0)])))
