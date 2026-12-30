"""Read-only Devnet source preflight. No keypair, signing or transaction methods."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m22"))
from reference import ADDRESS, RECEIVER, FEED, Call, decode, expected

URL = "https://api.devnet.solana.com"
GENESIS = "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
CLOCK = "SysvarC1ock11111111111111111111111111111111"
VERIFIER = "HDwcJBJXjL9FpJ7UBsYBtaDjsBUhuLCUYoz3zr8SWWaQ"
PRO = "pytd2yyk641x7ak7mkaasSJVXh6YYZnC7wTmtgAyxPt"
LOADER = "BPFLoaderUpgradeab1e11111111111111111111111"
SYSVAR = "Sysvar1111111111111111111111111111111111111"
METHODS = frozenset(("getGenesisHash", "getVersion", "getMultipleAccounts", "getMinimumBalanceForRentExemption"))
KEYS = (RECEIVER, VERIFIER, PRO, ADDRESS, CLOCK)

def rpc(method, params=()):
    if method not in METHODS:
        raise ValueError("read only")
    req = urllib.request.Request(URL, json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":list(params)}).encode(),
                                {"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as reply:
        result = json.load(reply)
    if "error" in result:
        raise RuntimeError(str(result["error"]))
    return result["result"]

def raw(account):
    if not account or not isinstance(account.get("data"), list) or account["data"][1] != "base64":
        raise ValueError("missing or malformed account bytes")
    return base64.b64decode(account["data"][0], validate=True)

def evaluate(genesis, snapshot):
    out = {"schema":"crust/percolator-oracle-m25-devnet-preflight/v1",
           "cluster":"devnet", "genesis_hash":genesis, "status":"NO-GO", "network":"read-only",
           "authentication_independently_verified":False, "runtime_deployment_verified":False,
           "market_initialized":False, "signing_or_submission":False}
    if genesis != GENESIS:
        return {**out,"reason":"wrong cluster"}
    try:
        receiver, verifier, pro, source, clock = snapshot["value"]
        out["context_slot"] = snapshot["context"]["slot"]
        for account in (receiver, verifier, pro):
            if not account or account["owner"] != LOADER or account["executable"] is not True:
                return {**out,"reason":"missing official program account"}
        if not clock or clock["owner"] != SYSVAR or clock["executable"] is not False or len(raw(clock)) != 40:
            return {**out,"reason":"invalid Clock sysvar"}
        slot, _, _, _, now = struct.unpack("<QqQQq", raw(clock))
        if slot != out["context_slot"]:
            return {**out,"reason":"Clock/context slot mismatch"}
        data = raw(source)
        update = decode(data)
        if update is None:
            return {**out,"reason":"receiver layout or full verification marker refused"}
        out.update({"clock_slot":slot,"clock_unix_time":now,
                    "source_owner":source["owner"],"source_sha256":hashlib.sha256(data).hexdigest(),
                    "feed_id":update["feed_id"].hex(),"publish_time":update["publish_time"],
                    "age_seconds":now-update["publish_time"]})
        code, _ = expected(Call(data=data, now=now, last=0, key=ADDRESS, owner=source["owner"],
                                executable=source["executable"]))
        out["candidate_gate_code"] = code
        out["candidate_gate_accepted"] = code == 0
        # Never call a candidate observation authenticated solely from RPC metadata.
        out["reason"] = "candidate passes shape/freshness; independent signer and runtime evidence still pending" if code == 0 else "candidate refused by M22 policy"
    except (KeyError, ValueError, TypeError, struct.error) as exc:
        out["reason"] = "malformed RPC account response: " + type(exc).__name__
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    genesis=rpc("getGenesisHash")
    if genesis != GENESIS:
        raise SystemExit("wrong cluster; refusing")
    version=rpc("getVersion")
    snapshot=rpc("getMultipleAccounts",[list(KEYS),{"encoding":"base64","commitment":"finalized"}])
    report=evaluate(genesis,snapshot)
    report["version"]=version
    report["account_snapshot_sha256"]=hashlib.sha256(json.dumps(snapshot,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    report["minimum_elf_storage_lamports"]=rpc("getMinimumBalanceForRentExemption",[1456680+45,{"commitment":"finalized"}])
    report["rent_excludes_buffer_and_fees"]=True
    with args.output.open("x") as f:
        json.dump({"report":report,"snapshot":snapshot},f,indent=2);f.write("\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
