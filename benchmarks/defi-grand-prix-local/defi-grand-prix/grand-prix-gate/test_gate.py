import copy, hashlib, json, tempfile, unittest
from pathlib import Path
from trackg_gate import compare, read_receipt

H='0'*64;I='1'*64

def fixture(path,cu=1181):
    elf=b'\x7fELFtest fixture only'; (path/'program.so').write_bytes(elf)
    obj={'schema':'crust/track-g/v1','offline':True,'lane':'spl-cpi','compiler_revision':'local-sample','runtime':'synthetic test only','workload_sha256':H,'oracle_sha256':H,'runtime_features_sha256':H,'abi_sha256':H,'logging_policy':'matched','validation_policy':'matched','elf_file':'program.so','elf_sha256':hashlib.sha256(elf).hexdigest(),'elf_bytes':len(elf),'cases':[{'id':'success','accepted':True,'expected_accepted':True,'state_before_sha256':H,'state_after_sha256':I,'expected_state_after_sha256':I,'error_code':0,'expected_error_code':0,'total_cu':cu,'observed_token_cpi':True},{'id':'refusal','accepted':False,'expected_accepted':False,'state_before_sha256':H,'state_after_sha256':H,'expected_state_after_sha256':H,'error_code':1,'expected_error_code':1,'total_cu':10}]}
    return obj

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.obj=fixture(self.p)
    def tearDown(self):self.tmp.cleanup()
    def read(self,obj):
        p=self.p/'receipt.json';p.write_text(json.dumps(obj));return read_receipt(p)
    def test_matched(self):
        a=self.read(self.obj); b=copy.deepcopy(a);b['cases'][0]['total_cu']=1178
        self.assertEqual(compare(a,self.read(b))['metrics']['accepted']['delta_total_cu'],-3)
    def test_hash(self):
        self.obj['elf_sha256']=H
        with self.assertRaisesRegex(ValueError,'hash mismatch'):self.read(self.obj)
    def test_refusal(self):
        self.obj['cases'][1]['state_after_sha256']=I;self.obj['cases'][1]['expected_state_after_sha256']=I
        with self.assertRaisesRegex(ValueError,'refusal changed state'):self.read(self.obj)
    def test_incorrect(self):
        self.obj['cases'][0]['state_after_sha256']=H
        with self.assertRaisesRegex(ValueError,'wrong output'):self.read(self.obj)
    def test_error_code(self):
        self.obj['cases'][1]['error_code']=2
        with self.assertRaisesRegex(ValueError,'error code'):self.read(self.obj)
    def test_real_cpi(self):
        self.obj['cases'][0]['observed_token_cpi']=False
        with self.assertRaisesRegex(ValueError,'genuine token CPI'):self.read(self.obj)
    def test_unmatched_runtime(self):
        a=self.read(self.obj); b=copy.deepcopy(a);b['runtime']='different'
        with self.assertRaisesRegex(ValueError,'unmatched runtime'):compare(a,self.read(b))
    def test_unmatched_fixtures(self):
        a=self.read(self.obj);b=copy.deepcopy(a);b['cases'][0]['id']='new'
        with self.assertRaisesRegex(ValueError,'case set'):compare(a,self.read(b))

if __name__=='__main__':unittest.main()
