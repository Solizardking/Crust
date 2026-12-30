"""The newest signed SOL/USD price from Pyth's server, in the form that M26's relay hands to Pyth's programs.

The server wants a key. It is read from the variable PYTH_API_KEY and goes into one header of a request to one host, nowhere else.
If a proxy adds the header on its own, leave the variable empty. The server is not trusted: the signatures, the sender, the path to the
signed root, the feed and the age are checked here before anything is paid for, and Pyth's programs check them again. Nothing here signs or sends.
"""
import json
import os
from pathlib import Path
import struct
import sys
import time
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "m23"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
import evidence                                                                                                     # noqa: E402  (M23)
from evidence import FEED, Reader, Refused, need                                                                    # noqa: E402

URL = f"https://hermes.pyth.network/v2/updates/price/latest?ids[]={FEED.hex()}&encoding=hex&parsed=false"
MAX_AGE, MAX_BYTES = 10, 64_000                                         # younger than M27's 30 seconds, because handing it on takes time
AHEAD = 5                                                               # seconds that the server's clock may be ahead of ours


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect could carry the key to another host."""

    def redirect_request(self, *_):
        return None


def fetch(open_=None):
    headers = {"accept": "application/json", "user-agent": "python"}
    if key := os.environ.get("PYTH_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    open_ = open_ or urllib.request.build_opener(NoRedirect).open
    with open_(urllib.request.Request(URL, headers=headers), timeout=10) as answer:
        body = answer.read(MAX_BYTES + 1)
    need(len(body) <= MAX_BYTES, "an answer that is too long")
    return body


def unpack(body):
    """The two instructions' data from the server's answer. One message, one price, nothing after them."""
    try:
        binary = json.loads(body)["binary"]
        need(binary["encoding"] == "hex" and len(binary["data"]) == 1, "not one hexadecimal update")
        r = Reader(bytes.fromhex(binary["data"][0]))
    except (KeyError, TypeError, ValueError) as error:
        raise error if isinstance(error, Refused) else Refused("not an answer with an update") from None
    need(r.take("4s") == b"PNAU" and r.take("B") == 1, "another format")
    r.take("B")                                                        # a newer minor version only adds bytes to the header
    r.take(f"{r.take('B')}s")
    need(r.take("B") == 0, "another kind of proof")
    message = r.take(f"{r.take('>H')}s")
    need(r.take("B") == 1, "not one price")
    price = r.take(f"{r.take('>H')}s")
    steps = r.take("B")
    path = r.take(f"{20 * steps}s")
    need(not r.rest(), "bytes after the update")
    write = evidence.discriminator("global", "write_encoded_vaa") + struct.pack("<II", 0, len(message)) + message
    post = evidence.discriminator("global", "post_update") + struct.pack("<I", len(price)) + price + struct.pack("<I", steps) + path + b"\0"
    return {"write_encoded_vaa": write.hex(), "post_update": post.hex()}


def checked(parts, index, keys, now, after=0, max_age=MAX_AGE):
    """The same parts with their time, if the price is signed, ours, new and young."""
    _, payload, who = evidence.signed(bytes.fromhex(parts["write_encoded_vaa"]), index, keys)
    price = evidence.priced(bytes.fromhex(parts["post_update"]), payload)
    need(price["feed"] == FEED, "another feed")
    need(price["price"] > 0, "no price")
    need(price["publish_time"] > after, "not newer than the last one")
    need(-AHEAD <= now - price["publish_time"] <= max_age, "too old, or from the future")
    return {"publish_time": price["publish_time"], "price": price["price"], "confidence": price["confidence"], "signers": who, **parts}


def newest(index, keys, after=0, max_age=MAX_AGE, patience=30, pause=1, read=fetch, clock=time.time, sleep=time.sleep):
    """Asks until there is a price newer than ``after``. An answer that is refused is asked for again until ``patience`` seconds are over."""
    until, why = clock() + patience, "no answer"
    while clock() < until:
        try:
            return checked(unpack(read()), index, keys, clock(), after, max_age)
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise SystemExit(f"Pyth's server refused the key: {error.code}") from None
            why = f"the server answered {error.code}"
            sleep(10 if error.code == 429 else pause)
        except (Refused, OSError) as error:
            why = str(error) if isinstance(error, Refused) else "no connection"
            sleep(pause)
    raise Refused(f"no new price in {patience} seconds: {why}")


def known_signers():
    """M23's capture of the signer set. An operator reads the account again before a release."""
    return evidence.signer_set(bytes.fromhex(json.loads((HERE.parent / "m23" / "capture.json").read_text())["accounts"]["signers"]["data"]))[:2]


if __name__ == "__main__":
    try:
        print(json.dumps(newest(*known_signers()), indent=1))
    except Refused as refused:
        raise SystemExit(str(refused)) from None
