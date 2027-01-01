"""What one price account says, as a typed record, or the reason why it is not accepted.

The record comes only from bytes that the chain gave out and from the Clock it gave with them. It has no field for a caller's own time, name or verdict.
A layout that is not in `LAYOUTS` is unsupported. Nothing here averages prices, fills a gap or contacts a server.
"""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m30" / "gate"))
from sources_model import CHAINLINK_FIELDS, DISCRIMINATORS, FEED, PYTH_FIELDS, read, size  # noqa: E402

MOST_AGE = 30
MAINNET, DEVNET = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d", "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
PYTH_STORE, CHAINLINK_STORE = "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ", "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny"
# (genesis, account): (source, program that must own it, layout). Any other account is unknown.
ACCOUNTS = {
    (MAINNET, "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE"): ("pyth", PYTH_STORE, "PriceUpdateV2"),
    (MAINNET, "CH31Xns5z3M1cTAbKW34jcxPPciazARpijcHj9rxtemt"): ("chainlink", CHAINLINK_STORE, "Transmissions v2"),
    (DEVNET, "99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR"): ("chainlink", CHAINLINK_STORE, "Transmissions v2"),
}


class Refused(ValueError):
    pass


@dataclass(frozen=True)
class Evidence:
    genesis: str
    account: str
    owner: str
    source: str
    layout: str
    account_sha256: str
    read_slot: int
    clock: int              # the Clock account of the chain, read together with the price
    published: int
    price: int              # in units of 10 ** -decimals
    decimals: int
    confidence: int | None  # None: the source states none. It is never 0 for that reason.

    @property
    def age(self):
        return self.clock - self.published

    @property
    def fresh(self):
        """Never true for a time in the future."""
        return 0 <= self.age <= MOST_AGE

    def record(self):
        return {**self.__dict__, "schema": "crust/price-evidence/v1", "market": "SOL/USD", "age": self.age, "fresh": self.fresh,
                "signatures_checked": False, "proven_to_be_in_a_block": False}


def _need(good, why):
    if not good:
        raise Refused(why)


def typed(genesis, account, owner, data, slot, clock):
    _need(type(data) is bytes and all(type(n) is int and 0 < n < 2**63 for n in (slot, clock)), "the reading itself is not complete")
    _need((genesis, account) in ACCOUNTS, "unknown account on this network")
    source, store, layout = ACCOUNTS[genesis, account]
    _need(owner == store, "owned by another program")
    fields = PYTH_FIELDS if source == "pyth" else CHAINLINK_FIELDS
    _need(len(data) == size(fields), "another length than the layout")
    got = read(fields, data)
    if source == "pyth":
        _need(got["discriminator"] == DISCRIMINATORS[0], "another kind of account")
        _need(got["variant"] == 1, "not fully verified by the program that wrote it")
        _need(got["feed_id"].hex() == FEED, "another price feed")
        _need(got["exponent"] == -8 and not got["unused"], "another form of the layout")
        price, published, confidence = got["price"], got["publish_time"], got["conf"]
    else:
        _need(got["discriminator"] == DISCRIMINATORS[1], "another kind of account")
        _need((got["version"], got["state"], got["decimals"], got["live_length"]) == (2, 1, 8, 1), "another form of the layout")
        _need(got["description"].rstrip(b"\0") == b"SOL / USD", "another price feed")
        price, published, confidence = int.from_bytes(got["answer"], "little", signed=True), got["timestamp"], None
    _need(0 < price < 2**63, "a price that is not positive, or too large")
    _need(published > 0, "no time of its own")
    return Evidence(genesis, account, owner, source, layout, hashlib.sha256(data).hexdigest(), slot, clock, published, price, 8, confidence)
