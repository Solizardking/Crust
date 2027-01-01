"""Two lookups against a receipt that was committed before: one asset, and the transaction that made it.

    python lookup.py record lookup.json     reads Devnet, no key
    python lookup.py check lookup.json      no network: the answer, row by row

The receipt is research/passport-nft/evidence/devnet-mint.json: our first Proof Passport card, December 31, 2026.
"""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time

from solders.signature import Signature

import look
from look import DEVNET, GENESIS, HERE, ROOT, ask, observer

KNOWN = ROOT / "research/passport-nft/evidence/devnet-mint.json"


def record(known):
    look.on(DEVNET)
    final = {"encoding": "base64", "commitment": "finalized"}
    got, old = ask(DEVNET, "getAccountInfo", known["asset"], final), ask(DEVNET, "getTransaction", known["signature"], {**final, "maxSupportedTransactionVersion": 1})
    return {"schema": "crust/client-lookup-recording/v1", "genesis": GENESIS[DEVNET], "server": DEVNET, "taken_unix": int(time.time()),
            "asset": {"slot": got["context"]["slot"], "account": got["value"] and {"owner": got["value"]["owner"], "data": got["value"]["data"][0]}},
            "transaction": old and {"slot": old["slot"], "bytes": old["transaction"][0], "error": old["meta"]["err"]}}


def check(raw, known_raw):
    taken, known = json.loads(raw), json.loads(known_raw)
    if taken["genesis"] != GENESIS[DEVNET]:
        raise SystemExit("another network")
    account, old, rows = taken["asset"]["account"], taken["transaction"], []

    def row(what, status, says):
        rows.append({"what": what, "status": status, "says": says})
    if account is None:
        row("The asset today", "unsupported", "the server has no such account. Gone, or never there: this answer does not say which")
    else:
        same = account["owner"] == known["read"]["owner"] and hashlib.sha256(base64.b64decode(account["data"])).hexdigest() == known["read"]["sha256"]
        row("The asset today", "recomputed" if same else "refused", "the same bytes and the same program as in the receipt" if same else "not what the receipt says")
    if old is None:
        row("The transaction", "unsupported", "the server does not keep it, or it never was. This answer does not say which")
    else:
        data = base64.b64decode(old["bytes"])
        tx = observer.parse(data)
        valid = [observer.ed25519(key, tx.message, signature) for key, signature in zip(tx.signers, tx.signatures, strict=True)]
        good = data == base64.b64decode(known["transaction"]) and str(Signature.from_bytes(tx.signatures[0])) == known["signature"] and all(valid)
        row("The transaction", "recomputed" if good else "refused", f"the same bytes as in the receipt, and {len(valid)} valid signatures" if good else "not what the receipt says, or a wrong signature")
        row("Its slot and result", "observed", f"slot {old['slot']}, {'no error' if old['error'] is None else 'an error'}. Only the server says it" + ("" if str(old["slot"]) == str(known["slot"]) else ", and the receipt says another slot"))
    row("Finality", "unsupported", look.NEVER)
    return {"schema": "crust/client-lookup/v1", "recording_sha256": hashlib.sha256(raw).hexdigest(), "receipt_sha256": hashlib.sha256(known_raw).hexdigest(), "taken_unix": taken["taken_unix"], "final": False, "rows": rows}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("record", "check"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "record":
        Path(sys.argv[2]).write_text(json.dumps(record(json.loads(KNOWN.read_text())), indent=1) + "\n")
    else:
        print(json.dumps(check(Path(sys.argv[2]).read_bytes(), KNOWN.read_bytes()), indent=1))
