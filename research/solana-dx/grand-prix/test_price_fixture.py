import unittest
from price_fixture import Quote,normalize
class Test(unittest.TestCase):
    def test_positive(self):
        for e in range(-18,1):
            o=normalize(Quote('FICT:ABC',123,4,e,100),'FICT:ABC',now=110)
            self.assertEqual(o['denominator'],10**-e);self.assertEqual(o['price_numerator'],123);self.assertEqual(o['confidence_numerator'],4);self.assertFalse(o['verified'])
    def test_age(self):
        self.assertEqual(normalize(Quote('FICT:ABC',123,4,-2,100),'FICT:ABC',now=160)['status'],'fictional')
    def test_units_preserved(self):
        o=normalize(Quote('FICT:ABC',100,0,-2,100),'FICT:ABC',now=100)
        self.assertEqual((o['price_numerator'],o['confidence_numerator'],o['denominator']),(100,0,100))
if __name__=='__main__':unittest.main()
