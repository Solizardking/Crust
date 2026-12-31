import random
import unittest
from model import Pool, preview, U64_MAX

class ModelTest(unittest.TestCase):
    def setUp(self):
        self.p = Pool(100_000, 200_000, "fixed-fee-v1", 30, 100)
    def test_fixed_fee(self):
        q = preview(self.p, 10_000, 1, "fixed-fee-v1", "isolated-model")
        self.assertTrue(q.accepted)
        self.assertEqual((q.fee,q.output),(30,18132))
        self.assertEqual(q.pool.reserve_in,110_000)
    def test_fail_closed(self):
        for amount,minimum,hook,context in [
            (0,0,"fixed-fee-v1","isolated-model"),
            (-1,0,"fixed-fee-v1","isolated-model"),
            (True,0,"fixed-fee-v1","isolated-model"),
            (1,100,"fixed-fee-v1","isolated-model"),
            (1,0,"unapproved","isolated-model"),
            (1,0,"fixed-fee-v1","caller"),
            (U64_MAX,0,"fixed-fee-v1","isolated-model")]:
            q=preview(self.p,amount,minimum,hook,context)
            self.assertFalse(q.accepted); self.assertEqual(q.pool,self.p)
            self.assertEqual((q.fee,q.output),(0,0))
    def test_policy_bounds(self):
        for fee,cap in [(101,100),(1,101),(-1,100),(100,20)]:
            p=Pool(1000,1000,"fixed-fee-v1",fee,cap)
            self.assertEqual(preview(p,100,0,"fixed-fee-v1","isolated-model").pool,p)
            self.assertFalse(preview(p,100,0,"fixed-fee-v1","isolated-model").accepted)
    def test_seeded_differential(self):
        from fractions import Fraction
        rng=random.Random(20261231)
        for i in range(10000):
            x,y,a=(rng.randint(1,10**12) for _ in range(3))
            f=rng.randint(0,100)
            p=Pool(x,y,"fixed-fee-v1",f,100)
            fee=int(Fraction(a*f,10000))
            out=int(Fraction((a-fee)*y,x+a-fee))
            m=out+1 if i%4==0 else 0
            q=preview(p,a,m,"fixed-fee-v1","isolated-model")
            expect=0<out<y and out>=m
            self.assertEqual(q.accepted,expect)
            if expect:
                self.assertEqual((q.fee,q.output),(fee,out))
                self.assertGreaterEqual(q.pool.reserve_in*q.pool.reserve_out,x*y)
                self.assertEqual((q.pool.reserve_in,q.pool.reserve_out),(x+a,y-out))
            else:
                self.assertEqual(q.pool,p)
if __name__=="__main__":
    unittest.main()
