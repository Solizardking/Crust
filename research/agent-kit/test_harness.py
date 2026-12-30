import copy
import json
import unittest
from unittest.mock import patch
from harness import Harness, TOOLS, digest, address, U64


class HarnessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = Harness()

    def test_sequence_and_receipt(self):
        h = self.h
        for tool, nonce, amount, admitted in [("fixture_quote",0,60,True),("fixture_risk",0,1,False),("fixture_risk",1,50,False),("fixture_risk",1,0,False),("fixture_risk",1,40,True),("fixture_quote",2,1,False)]:
            before = h.vm.data(h.gate)
            r = h.propose(dict(tool=tool,nonce=nonce,amount=amount))
            self.assertEqual(r['admitted'],admitted)
            self.assertEqual(r['intent_sha256'],digest(r['intent']))
            self.assertEqual(r['tool_manifest_sha256'],digest(TOOLS))
            saved = r.pop('receipt_sha256')
            self.assertEqual(saved,digest(r))
            if not admitted:
                self.assertEqual(before,h.vm.data(h.gate))
                self.assertIsNone(r['result'])
        self.assertEqual((h.state()['spent'],h.state()['next_nonce']),(100,2))
        self.assertTrue(all(r['previous_receipt_sha256']==prev['receipt_sha256'] for prev,r in zip(h.receipts,h.receipts[1:])))

    def test_mcp_discovery_and_malformed(self):
        h = self.h
        found = h.mcp({'jsonrpc':'2.0','id':1,'method':'tools/list'})
        self.assertEqual([x['name'] for x in found['result']['tools']],list(TOOLS))
        for proposal in [dict(tool='pay',nonce=0,amount=1),dict(tool='fixture_quote',nonce=True,amount=1),dict(tool='fixture_quote',nonce=0,amount=1,agent='fake'),dict(tool='fixture_quote',nonce=0,amount=1,clock=1),dict(tool='fixture_quote',nonce=-1,amount=1),dict(tool='fixture_quote',nonce=0,amount=U64+1)]:
            before=h.vm.data(h.gate)
            with self.assertRaises(ValueError): h.propose(proposal)
            self.assertEqual(before,h.vm.data(h.gate))
        with self.assertRaises(ValueError): h.mcp({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'fixture_quote','arguments':{'tool':'pay','nonce':0,'amount':1}}})

    def test_direct_compiled_gate_rejects_bad_signer_and_tool(self):
        h = self.h
        attacker=h.vm.wallet('untrusted-fixture')
        for signer,tool in [(attacker,1),(h.agent,3)]:
            before=h.vm.data(h.gate)
            r=h.vm.send(h.vm.app.instruction('admit',{'gate':h.gate,'agent':signer},{'tool':tool,'nonce':h.state()['next_nonce'],'amount':1,'intent':address(bytes(32))}))
            self.assertFalse(r.ok)
            self.assertEqual(before,h.vm.data(h.gate))

    def test_mcp_calls_and_offline(self):
        h=Harness(2)
        with patch('socket.socket',side_effect=AssertionError('network forbidden')):
            replay=h.mcp({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'fixture_quote','arguments':{'nonce':0,'amount':1}}})
        receipt=json.loads(replay['result']['content'][0]['text'])
        self.assertTrue(receipt['admitted']); self.assertEqual(receipt['result'],{'fictional_units':2})
        receipt['result']['fictional_units']=999
        self.assertEqual(h.receipts[0]['result']['fictional_units'],2)


class PrepareTest(unittest.TestCase):
    def test_prepare_is_deterministic_elf_and_unsigned(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import hashlib
        from prepare import prepare
        with TemporaryDirectory() as temp:
            out=Path(temp)/'preview'
            with patch('socket.socket',side_effect=AssertionError('network forbidden')):
                r=prepare(Path(__file__).parent/'constitution.crust',out)
            self.assertFalse(r['signed']); self.assertFalse(r['broadcast']); self.assertFalse(r['deployed'])
            self.assertTrue(r['owner_approval_required'])
            for name,sha in r['artifacts'].items():
                self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(),sha)
            with self.assertRaises(ValueError): prepare(Path(__file__).parent/'constitution.crust',out)

if __name__ == "__main__": unittest.main()
