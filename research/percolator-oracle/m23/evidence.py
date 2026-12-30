"""Checks a capture offline: who signed the stored SOL/USD price, and which keys Pyth Pro's program trusts.

    PYTHONPATH=.:sdk/python python research/percolator-oracle/m23/evidence.py research/percolator-oracle/m23/capture.json

The signatures are checked by Solana's own secp256k1 program inside LiteSVM, and Keccak comes from pycryptodome.
Everything that does not fit exactly is refused.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

from Crypto.Hash import keccak
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from solders.transaction_metadata import FailedTransactionMetadata

from crust_sdk.app import address

PRICE, RECEIVER = "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
VERIFIER, PRO = "HDwcJBJXjL9FpJ7UBsYBtaDjsBUhuLCUYoz3zr8SWWaQ", "pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt"
CLOCK, SYSVAR = "SysvarC1ock11111111111111111111111111111111", "Sysvar1111111111111111111111111111111111111"
ACCOUNTS = {"price": PRICE, "config": "DaWUKXCyXsnzcvLUyeJRWou8KTn7XtadgTsdhJ6RHS7b", "signers": "8d9szTd157GKCLcxBqiLUgB7mek3v65rbsy2ErRyjwQ5",
            "pro": "3rdJbqfnagQ4yx9HXJViD4zc4xpiSqmFsKpPuSCQVyQL", "clock": CLOCK}
OWNERS = {"price": RECEIVER, "config": RECEIVER, "signers": VERIFIER, "pro": PRO, "clock": SYSVAR}
FEED = bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
SOURCE = (26, b"PythnetPythnetPythnetPythnetPyth")          # the only sender that this check accepts: Pythnet's chain number and address
SIGNERS, NEEDED = 5, 3                                      # what the capture shows. Any other numbers need a new look
MAX_AGE = 30
SECP256K1 = Pubkey.from_string("KeccakSecp256k11111111111111111111111111111")

# https://dev-forum.pyth.network/t/pyth-pro-price-update-signing-key-rotation-jan-7-2027/964, read on Dec 30, 2026
ROTATION = 1_799_334_000                                    # Jan 7, 2027 15:00 UTC
PRO_KEYS = {"current": {"ed25519": "9gKEEcFzSd1PDYBKWAKZi4Sq4ZCUaVX5oTr8kEjdwsfR", "ecdsa": "0x26fb61a864c758ae9fba027a96010480658385b9"},
            "new": {"ed25519": "8W7MwR5vzbNqPzZ3ez41XXJ9ShUskRpTfZQkbXNBvPc6", "ecdsa": "0x35b21bbbeadd1dff080eda65335abe20e35d343b"}}


class Refused(ValueError):
    pass


def need(true, why):
    if not true:
        raise Refused(why)


def base58(text):
    n = 0
    for c in text:
        n = 58 * n + "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".index(c)
    return bytes(len(text) - len(text.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")


def hashed(data):
    return keccak.new(digest_bits=256, data=data).digest()


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, form):
        size = struct.calcsize(form)
        need(self.at + size <= len(self.data), "data that ends too early")
        found = struct.unpack_from(form, self.data, self.at)
        self.at += size
        return found[0] if len(found) == 1 else found

    def rest(self):
        return self.data[self.at:]


def discriminator(kind, name):
    return hashlib.sha256(f"{kind}:{name}".encode()).digest()[:8]


def signer_set(data):
    """The keys that may sign for Core, from the verifier's account."""
    r = Reader(data)
    need(r.take("8s") == discriminator("account", "GuardianSet"), "not a signer set")
    index, count = r.take("<II")
    need(count == SIGNERS, "another number of signers")
    keys = [r.take("20s") for _ in range(count)]
    _, expires = r.take("<II")
    need(not r.rest(), "bytes after the signer set")
    need(len(set(keys)) == count and bytes(20) not in keys, "an unusable signer key")
    return index, keys, expires


def receiver_config(data):
    r = Reader(data)
    need(r.take("8s") == discriminator("account", "Config"), "not the receiver's settings")
    authority = address(r.take("32s"))
    need(r.take("B") == 0, "a change of the authority is under way")
    verifier, sources = address(r.take("32s")), [r.take("<H32s") for _ in range(r.take("<I"))]
    return {"authority": authority, "verifier": verifier, "sources": sources, "fee": r.take("<Q"), "minimum_signatures": r.take("B")}


def recovers(key, signature, message):
    """Solana's own check that ``key`` signed the Keccak hash of ``message``."""
    start = 12
    data = struct.pack("<BHBHBHHB", 1, start + 20, 0, start, 0, start + 85, len(message), 0) + key + signature + message
    svm, payer = LiteSVM(), Keypair.from_seed(bytes(32))
    svm.airdrop(payer.pubkey(), 10**9)
    message = Message.new_with_blockhash([Instruction(SECP256K1, data, [])], payer.pubkey(), svm.latest_blockhash())
    return not isinstance(svm.send_transaction(Transaction([payer], message, svm.latest_blockhash())), FailedTransactionMetadata)


def signed(write, index, keys):
    """The payload of the signed message, and who signed it."""
    r = Reader(write)
    need(r.take("8s") == discriminator("global", "write_encoded_vaa") and r.take("<I") == 0, "not one whole signed message")
    need(r.take("<I") == len(r.rest()), "a wrong length")
    need(r.take("B") == 1, "another message version")
    need(r.take(">I") == index, "another signer set")
    signatures = [r.take("B65s") for _ in range(r.take("B"))]
    who, body = [n for n, _ in signatures], r.rest()
    need(who == sorted(set(who)) and all(n < len(keys) for n in who), "signers out of order, twice or unknown")
    need(len(who) >= NEEDED, "too few signatures")
    for n, signature in signatures:
        need(recovers(keys[n], signature, hashed(body)), f"a wrong signature of signer {n}")
    sent, _, chain, sender, _, _ = r.take(">IIH32sQB")
    need((chain, sender) == SOURCE, "another sender")
    return sent, r.rest(), who


def priced(post, payload):
    """The price message, after its path to the signed root is checked."""
    r = Reader(payload)
    need(r.take("4s") == b"AUWV" and r.take("B") == 0, "another kind of signed message")
    r.take(">QI")
    root = r.take("20s")
    need(not r.rest(), "bytes after the root")
    r = Reader(post)
    need(r.take("8s") == discriminator("global", "post_update"), "not a price update")
    message = r.take(f"{r.take('<I')}s")
    node = hashed(b"\0" + message)[:20]
    for _ in range(r.take("<I")):
        node = hashed(b"\1" + b"".join(sorted((node, r.take("20s")))))[:20]
    need(node == root, "a price that is not under the signed root")
    r.take("B")
    need(not r.rest() and len(message) == 85 and message[0] == 0, "not one price message")
    names = ("feed", "price", "confidence", "exponent", "publish_time", "previous_publish_time", "average_price", "average_confidence")
    return dict(zip(names, struct.unpack(">32sqQiqqqQ", message[1:]), strict=True))


def stored(data):
    need(len(data) == 134 and data[:8] == discriminator("account", "PriceUpdateV2"), "not a price account")
    need(data[40] == 1 and data[133] == 0, "a price that is not marked Full")
    names = ("feed", "price", "confidence", "exponent", "publish_time", "previous_publish_time", "average_price", "average_confidence")
    *fields, slot = struct.unpack_from("<32sqQiqqqQQ", data, 41)
    return dict(zip(names, fields, strict=True)), slot


def pro_keys(data, now):
    """Which of the announced keys Pyth Pro's program trusts at this time."""
    r = Reader(data)
    need(r.take("8s") == discriminator("account", "Storage") and len(data) == 381, "not Pyth Pro's settings")
    r.take("<32s32sQ")
    found = {}
    for kind, form, places in (("ed25519", "<32sq", 5), ("ecdsa", "<20sq", 2)):
        count = r.take("B")
        need(count <= places, "more keys than places")
        rows = [r.take(form) for _ in range(places)][:count]
        found[kind] = {address(key) if kind == "ed25519" else "0x" + key.hex(): until for key, until in rows if until > now}
    known = {k for keys in PRO_KEYS.values() for k in keys.values()}
    need(all(k in known for keys in found.values() for k in keys), "a trusted key that Pyth has not announced")
    return {f"{when}_{kind}": PRO_KEYS[when][kind] in found[kind] for when in PRO_KEYS for kind in ("ed25519", "ecdsa")}


def program(row):
    head = Reader(bytes.fromhex(row["head"]))
    need(head.take("<I") == 3, "not the data of a program")
    slot, authority = head.take("<QB32s")[0:2], None
    if slot[1]:
        authority = address(bytes.fromhex(row["head"])[13:45])
    return {"deployed_in_slot": slot[0], "can_be_changed_by": authority, "bytes": row["bytes"], "sha256": row["sha256"]}


def check(capture, now=None):
    """The facts of a capture. With ``now``, the price must also be fresh at that time."""
    need(capture["schema"] == "crust/percolator-m23-capture/v1" and capture["commitment"] == "finalized", "not a finalized capture")
    need(set(capture["accounts"]) == set(OWNERS), "other accounts")
    for name, owner in OWNERS.items():
        need(capture["accounts"][name]["owner"] == owner, f"another owner of {name}")
    data = {name: bytes.fromhex(a["data"]) for name, a in capture["accounts"].items()}
    clock_slot, *_, clock = struct.unpack("<QqQQq", data["clock"])
    index, keys, expires = signer_set(data["signers"])
    need(Pubkey.find_program_address([b"GuardianSet", struct.pack(">I", index)], Pubkey.from_string(VERIFIER))[0] == Pubkey.from_string(ACCOUNTS["signers"]), "another signer set")
    need(expires == 0 or expires > clock, "a signer set that has ended")
    config = receiver_config(data["config"])
    need(config["verifier"] == VERIFIER and config["sources"] == [SOURCE], "other settings of the receiver")
    need(config["minimum_signatures"] >= NEEDED, "the receiver accepts fewer signatures")
    write = capture["write"]
    sent, payload, who = signed(bytes.fromhex(write["write_encoded_vaa"]), index, keys)
    message = priced(bytes.fromhex(write["post_update"]), payload)
    need(message["feed"] == FEED, "another feed")
    account, slot = stored(data["price"])
    need(account == message, "the account holds another price than the signed one")
    need(slot == write["slot"] and slot <= clock_slot <= capture["slot"], "slots that do not fit")
    age = clock - message["publish_time"]
    need(0 <= age and sent >= message["publish_time"], "a price from the future")
    if now is not None:
        need(0 <= now - message["publish_time"] <= MAX_AGE, "a price that is not fresh")
    del message["feed"]
    return {"schema": "crust/percolator-m23-evidence/v1", "price": message,
            "core": {"signers": len(keys), "signed_by": who, "standard_quorum": len(keys) * 2 // 3 + 1, "signer_set": index, "receiver_authority": config["authority"],
                     "minimum_signatures_for_partial": config["minimum_signatures"]},
            "transaction": {"signature": write["signature"], "slot": slot}, "age_when_captured": age, "captured_in_slot": capture["slot"],
            "programs": {name: program(row) for name, row in capture["programs"].items()},
            "pro": {"rotation": ROTATION, "clock": clock, "trusted": pro_keys(data["pro"], clock), "signed_message_checked": False},
            "checked_offline": ["signatures", "path to the signed root", "the account equals the signed message"],
            "trusted_from_the_server": ["account contents and owners", "signer set", "finalized slot", "transaction place", "clock", "program bytes"],
            "independent_server": False, "program_built_from_source": False, "live_authority": False}


if __name__ == "__main__":
    print(json.dumps(check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=2))
