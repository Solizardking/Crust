"""Negative controls for M25's checker, made from its stored Devnet snapshot by changing one thing at a time.

Nothing is fetched. The changed copies are test input, not observations. Every answer must stay NO-GO. Except for the stored snapshot
itself, each control starts from the same bytes with the price published "now", so that age is never the hidden reason for a refusal.
The expected codes are those of M22's rules: 1 for a wrong account or shape, 6002 no publish time, 6003 from the future, 6004 too old.
"""
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

SOURCE, CLOCK = 3, 4                                                                    # places in the snapshot
PUBLISHED, FEED = 93, 41                                                                # places in the price account
ACCEPTED = "candidate passes shape/freshness; independent signer and runtime evidence still pending"
REFUSED, LAYOUT = "candidate refused by M22 policy", "receiver layout or full verification marker refused"
EXPECTED = {
    "as stored, 2203 seconds old": (6004, REFUSED), "30 seconds old": (0, ACCEPTED), "31 seconds old": (6004, REFUSED), "published now": (0, ACCEPTED),
    "published one second in the future": (6003, REFUSED), "other owner of the price": (1, REFUSED), "other feed": (1, REFUSED), "no publish time": (6002, REFUSED),
    "partly verified": (None, LAYOUT), "one byte missing": (None, LAYOUT), "price account missing": (None, "malformed RPC account response: ValueError"),
    "clock of another slot": (None, "Clock/context slot mismatch"), "clock with another owner": (None, "invalid Clock sysvar"),
    "clock too short": (None, "invalid Clock sysvar"), "receiver program not executable": (None, "missing official program account"), "other cluster": (None, "wrong cluster")}


def load(m25):
    folder = Path(m25) / "research/percolator-oracle/m25"
    spec = importlib.util.spec_from_file_location("m25_preflight", folder / "preflight.py")
    preflight = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preflight)
    return preflight, (folder / "devnet-receipt.json").read_bytes()


def cases(preflight, snapshot):
    def changed(**edits):
        """A copy with a fresh price, then with new bytes for an account, or with other fields."""
        new = copy.deepcopy(snapshot)
        poke(PUBLISHED, struct.pack("<q", now))(new["value"], SOURCE)
        for name, edit in edits.items():
            place = {"source": SOURCE, "clock": CLOCK, "receiver": 0}[name]
            edit(new["value"], place)
        return new

    def poke(at, value):
        def edit(accounts, place):
            data = bytearray(base64.b64decode(accounts[place]["data"][0]))
            data[at:at + len(value)] = value
            accounts[place]["data"][0] = base64.b64encode(data).decode()
        return edit

    def cut(accounts, place):
        accounts[place]["data"][0] = base64.b64encode(base64.b64decode(accounts[place]["data"][0])[:-1]).decode()

    field = lambda name, value: lambda accounts, place: accounts[place].__setitem__(name, value)
    gone = lambda accounts, place: accounts.__setitem__(place, None)
    slot, _, _, _, now = struct.unpack("<QqQQq", base64.b64decode(snapshot["value"][CLOCK]["data"][0]))
    age = lambda seconds: changed(source=poke(PUBLISHED, struct.pack("<q", now - seconds)))
    genesis = preflight.GENESIS
    yield from (("as stored, 2203 seconds old", genesis, snapshot), ("30 seconds old", genesis, age(30)), ("31 seconds old", genesis, age(31)), ("published now", genesis, age(0)),
                ("published one second in the future", genesis, age(-1)), ("other owner of the price", genesis, changed(source=field("owner", preflight.SYSVAR))),
                ("other feed", genesis, changed(source=poke(FEED, bytes(32)))), ("no publish time", genesis, changed(source=poke(PUBLISHED, bytes(8)))), ("partly verified", genesis, changed(source=poke(40, b"\0"))),
                ("one byte missing", genesis, changed(source=cut)), ("price account missing", genesis, changed(source=gone)),
                ("clock of another slot", genesis, changed(clock=poke(0, struct.pack("<Q", slot + 1)))), ("clock with another owner", genesis, changed(clock=field("owner", preflight.LOADER))),
                ("clock too short", genesis, changed(clock=cut)), ("receiver program not executable", genesis, changed(receiver=field("executable", False))),
                ("other cluster", "1" * 32, changed()))


def run(m25):
    preflight, raw = load(m25)
    rows = []
    for name, genesis, snapshot in cases(preflight, json.loads(raw)["snapshot"]):
        answer = preflight.evaluate(genesis, snapshot)
        rows.append({"name": name, "code": answer.get("candidate_gate_code"), "reason": answer["reason"], "status": answer["status"]})
        if (rows[-1]["code"], rows[-1]["reason"]) != EXPECTED[name] or answer["status"] != "NO-GO" or any(
                answer[key] for key in ("authentication_independently_verified", "runtime_deployment_verified", "market_initialized", "signing_or_submission")):
            raise SystemExit(f"{name}: unexpected answer {answer}")
    if [row["name"] for row in rows] != list(EXPECTED):
        raise SystemExit("a control is missing")
    return {"schema": "crust/po-m24-replay-01-m25-controls/v1", "stored_receipt_sha256": hashlib.sha256(raw).hexdigest(), "controls": rows}


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=1))
