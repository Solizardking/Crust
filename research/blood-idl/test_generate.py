import copy, hashlib, unittest
from generate import generate

def sample():
    return {'metadata':{'spec':'0.1.0'},'instructions':[{'name':'open','discriminator':list(hashlib.sha256(b'global:open').digest()[:8]),'accounts':[{'name':'a'}],'args':[{'name':'amount','type':'u64'}]}]}

class Generator(unittest.TestCase):
    def test_deterministic(self): self.assertEqual(generate(sample()),generate(sample()))
    def test_spec(self):
        x=sample();x['metadata']['spec']='2';self.assertRaises(ValueError,generate,x)
    def test_type(self):
        x=sample();x['instructions'][0]['args'][0]['type']='string';self.assertRaises(ValueError,generate,x)
    def test_duplicate(self):
        x=sample();x['instructions'].append(copy.deepcopy(x['instructions'][0]));self.assertRaises(ValueError,generate,x)
    def test_discriminator(self):
        x=sample();x['instructions'][0]['discriminator'][0]^=1;self.assertRaises(ValueError,generate,x)
    def test_invalid_name(self):
        x=sample();x['instructions'][0]['name']='bad-name';self.assertRaises(ValueError,generate,x)
    def test_duplicate_argument(self):
        x=sample();x['instructions'][0]['args']*=2;self.assertRaises(ValueError,generate,x)
    def test_duplicate_account(self):
        x=sample();x['instructions'][0]['accounts']*=2;self.assertRaises(ValueError,generate,x)
if __name__=='__main__':unittest.main()
