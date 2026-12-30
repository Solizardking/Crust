"""Read-only evidence gate for the fixed Pyth Core SOL/USD account.

Checks a finalized RPC observation against the capture-time policy. This is
conditional on RPC integrity; the receiver write itself is NOT replayed.
No network, signatures, transactions, or settlement authorization.
"""
import base64
import hashlib
import json
import struct
from pathlib import Path

ADDRESS = "7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE"
OWNER = "rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
FEED = bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
DISCRIMINATOR = bytes.fromhex("22f123639d7ef4cd")

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def qualify(account_result, time_result, capture):
    require(capture.get("address") == ADDRESS and capture.get("commitment") == "finalized", "capture target")
    require(capture.get("time_slot") == account_result["context"]["slot"], "clock slot binding")
    require(type(time_result) is int and time_result > 0, "block time")
    v = account_result["value"]
    require(v["owner"] == OWNER and v["executable"] is False, "receiver identity")
    require(v["data"][1] == "base64", "encoding")
    data = base64.b64decode(v["data"][0], validate=True)
    require(len(data) == v["space"] == 134, "account length")
    require(data[:8] == DISCRIMINATOR and data[40] == 1, "format or verification tag")
    require(data[41:73] == FEED, "feed identity")
    price, confidence, exponent, published = struct.unpack_from("<qQiq", data, 73)
    require(exponent == -8 and price >= 100, "scale or price")
    require(0 < published <= time_result and time_result-published <= 30, "capture freshness")
    require(confidence * 10000 <= price * 50, "confidence")
    return {"schema":"crust/m18-core-observation/v1","source":"Pyth Core sponsored SOL/USD account",
            "account_address":ADDRESS,"receiver_owner":OWNER,"feed_id":FEED.hex(),
            "slot":capture["time_slot"],"block_time":time_result,"publish_time":published,
            "age_seconds":time_result-published,"price_mantissa":price,"confidence_mantissa":confidence,
            "exponent":exponent,"price_e6":price//100,"data_sha256":hashlib.sha256(data).hexdigest(),
            "capture_policy_pass":True,"assumption":"RPC integrity and truthful finalized account ownership",
            "receiver_write_replayed":False,"cryptographic_source_independently_verified":False,
            "proof_checked":False,"settlement_eligible":False,"deployment_authorized":False}

def run(root):
    def load(name): return json.loads((root/name).read_text())
    return qualify(load("core-account.json")["result"],load("core-block-time.json")["result"],load("capture.json"))

if __name__ == "__main__":
    print(json.dumps(run(Path(__file__).parent),indent=2))
