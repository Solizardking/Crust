import copy,json,unittest
from pathlib import Path
from check_core import qualify,run

ROOT=Path(__file__).parent
def load(name):return json.loads((ROOT/name).read_text())

class TestCore(unittest.TestCase):
    def setUp(self):
        self.a=load("core-account.json")["result"]
        self.t=load("core-block-time.json")["result"]
        self.c=load("capture.json")
    def test_real_capture(self):
        r=run(ROOT)
        self.assertEqual(r["age_seconds"],24)
        self.assertEqual(r["price_e6"],59493092)
        for k in ("receiver_write_replayed","cryptographic_source_independently_verified","proof_checked","settlement_eligible","deployment_authorized"):
            self.assertIs(r[k],False)
    def test_wrong_target(self):
        self.c["address"]="incorrect"
        with self.assertRaisesRegex(ValueError,"capture target"):qualify(self.a,self.t,self.c)
    def test_wrong_context(self):
        self.c["time_slot"]+=1
        with self.assertRaisesRegex(ValueError,"clock slot binding"):qualify(self.a,self.t,self.c)
    def test_wrong_owner(self):
        self.a["value"]["owner"]="incorrect"
        with self.assertRaisesRegex(ValueError,"receiver identity"):qualify(self.a,self.t,self.c)
    def test_old_capture(self):
        with self.assertRaisesRegex(ValueError,"capture freshness"):qualify(self.a,self.t+31,self.c)
    def test_unusable_time(self):
        with self.assertRaisesRegex(ValueError,"block time"):qualify(self.a,None,self.c)

if __name__=="__main__":unittest.main()
