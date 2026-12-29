import unittest
from dataclasses import replace
from compact_token import Account, LIMIT, RULES, V1, transfer_fixture, transfer_intent
from compiler.interp import call
from pq_shield import Enrollment, HYBRID, signing_bytes

try:
    from cryptography.hazmat.primitives.asymmetric import ed25519,mldsa
except ImportError:
    mldsa = None


class Codec(unittest.TestCase):
    def test_exact_width_and_canonical_header(self):
        source=Account(b"M"*32,b"S"*32,LIMIT,0)
        self.assertEqual(V1.size,88)
        self.assertEqual(Account.decode(source.encode()),source)
        raw=source.encode()
        for bad in [raw[:-1],raw+b"\0",raw[:5]+b"\1"+raw[6:],raw[:4]+b"\2"+raw[5:]]:
            with self.assertRaises(ValueError):
                Account.decode(bad)

    def test_checked_transfer_boundaries(self):
        fixtures=[((True,True,True,10,2,1),True),
                  ((True,False,True,10,2,1),False),
                  ((True,True,False,10,2,1),False),
                  ((True,True,True,0,2,1),False),
                  ((True,True,True,10,LIMIT,1),False),
                  ((True,True,True,10,2,0),False)]
        for args,want in fixtures:
            self.assertIs(call(RULES,"permits",*args),want)

    @unittest.skipUnless(mldsa,"install optional PQ requirements")
    def test_real_hybrid_transfer_and_replay(self):
        source=Account(b"M"*32,b"S"*32,100,0)
        dest=Account(source.mint,b"D"*32,50,0)
        src,dst=b"1"*32,b"2"*32
        pq=mldsa.MLDSA44PrivateKey.generate()
        ed=ed25519.Ed25519PrivateKey.generate()
        trusted=Enrollment("solana.edgenet","fixture:solana.edgenet","spending",
                           source.owner.hex(),1,HYBRID,pq.public_key().public_bytes_raw(),
                           ed.public_key().public_bytes_raw())
        msg=signing_bytes(transfer_intent(src,dst,source,dest,30,1))
        p,e=pq.sign(msg),ed.sign(msg)
        result=transfer_fixture(src,dst,source,dest,30,trusted,p,e)
        self.assertEqual(result,(replace(source,balance=70,nonce=1),replace(dest,balance=80)))
        self.assertEqual(sum(x.balance for x in result),150)
        self.assertIsNone(transfer_fixture(src,dst,*result,30,trusted,p,e))
        self.assertIsNone(transfer_fixture(src,dst,source,dest,31,trusted,p,e))
        self.assertIsNone(transfer_fixture(src,b"3"*32,source,dest,30,trusted,p,e))
        self.assertIsNone(transfer_fixture(src,dst,source,dest,30,trusted,p,None))
        self.assertIsNone(transfer_fixture(src,dst,source,dest,30,replace(trusted,epoch=2),p,e))
