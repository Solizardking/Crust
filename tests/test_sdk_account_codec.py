"""Local account-layout API parity with the SDK's existing IDL."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'sdk/python/crust_sdk/app.py'
import sys
spec = importlib.util.spec_from_file_location('crust_account_codec_app', APP)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

class Codec(unittest.TestCase):
    def test_roundtrip(self):
        tag = [1,2,3,4,5,6,7,8]
        idl = {'instructions':[], 'errors':[], 'accounts':[{'name':'Book','discriminator':tag}],
               'types':[{'name':'Book','type':{'fields':[{'name':'amount','type':'u64'},{'name':'holder','type':'pubkey'}]}}]}
        owner = mod.address(bytes([7])*32)
        holder = mod.address(bytes([8])*32)
        app = mod.App(idl,owner)
        values = {'amount':12345,'holder':holder}
        expected = bytes(tag)+int(12345).to_bytes(8,'little')+bytes([8])*32
        self.assertEqual(app.encode_account('Book',values),expected)
        self.assertEqual(app.decode_owned('Book',owner,expected),values)
        self.assertEqual(app.decode('Book',expected),values)
        for changed in ({'amount':12345}, {'amount':12345,'holder':holder,'extra':1}):
            with self.assertRaises(ValueError): app.encode_account('Book',changed)
        with self.assertRaises(ValueError): app.decode_owned('Book',holder,expected)
        with self.assertRaises(ValueError): app.decode_owned('Book',owner,expected[:-1])
