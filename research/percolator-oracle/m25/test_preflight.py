import base64
import json
import hashlib
from pathlib import Path
import struct
import unittest
from preflight import evaluate, GENESIS, LOADER, SYSVAR, RECEIVER
from reference import encode

def account(owner, data, executable=False):
    return {"owner": owner, "data":[base64.b64encode(data).decode(),"base64"],"executable":executable}

def fixture(age=10):
    now=1_800_000_000
    slot=100
    programs=[account(LOADER,bytes(36),True) for _ in range(3)]
    source=account(RECEIVER,encode(publish_time=now-age))
    clock=account(SYSVAR,struct.pack("<QqQQq",slot,0,0,0,now))
    return {"context":{"slot":slot},"value":[*programs,source,clock]}

class TestPreflight(unittest.TestCase):
    def test_real_devnet_receipt(self):
        r=json.loads((Path(__file__).parent / "devnet-receipt.json").read_text())
        self.assertEqual(hashlib.sha256(json.dumps(r["snapshot"],sort_keys=True,separators=(",",":")).encode()).hexdigest(),r["report"]["account_snapshot_sha256"])
        for key,value in evaluate(r["report"]["genesis_hash"],r["snapshot"]).items():
            self.assertEqual(r["report"][key],value,key)
    def test_fresh_only_candidate(self):
        out=evaluate(GENESIS,fixture())
        self.assertTrue(out["candidate_gate_accepted"])
        self.assertEqual(out["status"],"NO-GO")
        self.assertFalse(out["authentication_independently_verified"])
        self.assertFalse(out["signing_or_submission"])
    def test_age_boundary(self):
        for age,code in ((-1,6003),(0,0),(30,0),(31,6004),(2152,6004)):
            with self.subTest(age=age):
                self.assertEqual(evaluate(GENESIS,fixture(age))["candidate_gate_code"],code)
    def test_wrong_cluster(self):
        self.assertEqual(evaluate("wrong",fixture())["reason"],"wrong cluster")
    def test_missing_receiver(self):
        s=fixture();s["value"][0]=None
        self.assertEqual(evaluate(GENESIS,s)["reason"],"missing official program account")
    def test_wrong_clock(self):
        s=fixture();s["context"]["slot"]+=1
        self.assertEqual(evaluate(GENESIS,s)["reason"],"Clock/context slot mismatch")
    def test_wrong_owner(self):
        s=fixture();s["value"][3]["owner"]=SYSVAR
        self.assertEqual(evaluate(GENESIS,s)["candidate_gate_code"],1)
    def test_missing_source(self):
        s=fixture();s["value"][3]=None
        self.assertEqual(evaluate(GENESIS,s)["status"],"NO-GO")
    def test_partial(self):
        s=fixture();s["value"][3]=account(RECEIVER,encode(variant=0))
        self.assertIn("layout",evaluate(GENESIS,s)["reason"])
if __name__=="__main__":
    unittest.main()
